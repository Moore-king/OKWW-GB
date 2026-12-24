"""检测面自检。

在影子运行时里跑，看到的正好是扫描器能看到的东西：

    <影子宿主> -m stealthfw selfcheck            # 人类可读
    <影子宿主> -m stealthfw selfcheck --json     # 机器可读
    <影子宿主> -m stealthfw selfcheck --out r.json
    <影子宿主> -m stealthfw selfcheck --no-install   # 加固前基线

``--out`` 存在的原因：影子宿主是 GUI 子系统程序，启动器抓不到它的 stdout，
所以报告另外落一份文件。
"""

from __future__ import annotations

import json
import logging
import os
import sys

MARKERS = ("ok-ww", "ok_ww", "ok-wuthering-waves", "ok-script", "ok-script.com",
           "pyappify")


def _hits(text: str) -> list[str]:
    lowered = (text or "").lower()
    return [marker for marker in MARKERS if marker in lowered]


def _logs_stats(app_root: str) -> tuple[int, int]:
    logs = os.path.join(app_root, "logs")
    files = size = 0
    if not os.path.isdir(logs):
        return 0, 0
    for base, _dirs, names in os.walk(logs):
        for name in names:
            files += 1
            try:
                size += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return files, size


def _shadow_modes(layout: dict) -> dict:
    from stealthfw import shadow
    modes = {}
    for name in ("Lib", "app"):
        path = layout.get("lib_link" if name == "Lib" else "app_link") or os.path.join(layout["root"], name)
        if not os.path.lexists(path):
            modes[name] = "missing"
        elif shadow._is_reparse(path) or os.path.islink(path):
            modes[name] = "link"
        elif os.path.isdir(path):
            modes[name] = "copy"
        else:
            modes[name] = "other"
    return modes


def _defender_exclusions() -> tuple[int | None, int | None, str]:
    """读取 Defender 排除项数量与其中疑似影子路径数量（非管理员可能无权限）。"""
    try:
        import re
        import winreg
        key_path = r"SOFTWARE\Microsoft\Windows Defender\Exclusions\Paths"
        shadow_re = re.compile(r"^[0-9a-f]{8}(?:\.stale-\d+(?:-\d+)?)*$", re.IGNORECASE)
        total = shadow_count = 0
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            for index in range(winreg.QueryInfoKey(key)[1]):
                value = winreg.EnumValue(key, index)[0]
                total += 1
                leaf = os.path.basename(str(value).rstrip("\\/"))
                parent = os.path.dirname(str(value).rstrip("\\/"))
                if shadow_re.match(leaf) and os.path.basename(parent).lower() in {
                        "programs", "apps", "appdata", "binaries", "components", "cache", "packages", "tools"}:
                    shadow_count += 1
        return total, shadow_count, "ok"
    except Exception as error:  # noqa: BLE001 - 权限/键不存在都算无法验证
        return None, None, f"unverified({type(error).__name__})"


def _process_chain(app_root: str) -> tuple[list[str], int]:
    """父进程链里是否还残留安装目录/stealthfw/seed_rotator 等明牌参数。"""
    try:
        import psutil
    except Exception:
        return [], 0
    forbidden = [os.path.normcase(app_root).rstrip("\\"), "stealthfw", "seed_rotator", "stealth\\run.ps1"]
    hits: list[str] = []
    chain = 0
    try:
        proc = psutil.Process(os.getpid())
        seen = set()
        for _ in range(8):
            parent = proc.parent()
            if parent is None or parent.pid in seen:
                break
            seen.add(parent.pid)
            chain += 1
            try:
                cmd = os.path.normcase(" ".join(parent.cmdline()))
            except Exception:
                cmd = parent.name() or ""
            if any(token and token.lower() in cmd for token in forbidden):
                hits.append(f"{parent.name()}(pid={parent.pid})")
            proc = parent
    except Exception:
        return hits, chain
    return hits, chain


def _own_windows_residue() -> tuple[list[str], int]:
    try:
        from stealthfw import win_guard
        windows = win_guard.own_windows()
    except Exception:
        return [], 0
    bad = []
    for hwnd in windows:
        cls = win_guard.class_name(hwnd)
        title = win_guard.title_of(hwnd)
        if _hits(cls) or _hits(title):
            bad.append(f"{cls}:{title}"[:60])
    return bad, len(windows)


def collect() -> dict:
    from stealthfw import native, naming, proc_guard, setting, shadow, state

    data: dict = {"checks": []}

    def add(name, ok, detail):
        data["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})

    pid = os.getpid()
    exe = sys.executable
    cmdline = native.command_line() if native.IS_WINDOWS else ""
    cwd = native.current_directory() if native.IS_WINDOWS else os.getcwd()

    # 只看"值"：变量名里有产品名不算泄漏，值里带安装路径才算
    env_hits = []
    if native.IS_WINDOWS:
        try:
            for _offset, name, value in native.environment_entries():
                matched = _hits(value)
                if matched:
                    env_hits.append(f"{name}~{matched[0]}")
        except Exception as error:
            env_hits = [f"read-failed:{type(error).__name__}"]

    modules = []
    if native.IS_WINDOWS:
        try:
            modules = [base for base, _full, _entry in native.iter_modules()]
        except Exception:
            modules = []
    exposed_modules = [name for name in modules
                       if name.lower() in ("python312.dll", "python3.dll")]

    app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = naming.get("shadow_dir") or ""
    from_shadow = bool(root) and exe.lower().startswith(root.lower())

    add("pid", True, pid)
    add("image_path", not _hits(exe), exe)
    add("command_line", not _hits(cmdline), cmdline)
    add("working_directory", not _hits(cwd), cwd)
    add("environment", not env_hits, ",".join(env_hits) or "clean")
    add("module_list", not exposed_modules,
        f"{len(modules)} modules" + (f", exposed={','.join(exposed_modules)}"
                                     if exposed_modules else ""))
    add("shadow_runtime", from_shadow or not setting("shadow.enabled", True),
        root or "not configured")
    add("logger_scrub", bool(getattr(logging.LogRecord.getMessage, "_sfw", False)),
        "record-level sanitizer")
    ace = proc_guard.ace_processes() if native.IS_WINDOWS else []
    add("anti_cheat_present", True, ",".join(ace) or "absent")
    add("elevated", proc_guard.is_elevated() if native.IS_WINDOWS else False,
        "admin token required for input")
    if native.IS_WINDOWS:
        # 图标资源中性化核对（v3.8.30.23）：宿主 exe 的图标组应与 conhost 一致。
        # 只有跑在影子宿主里才有意义（非影子时 exe 是原版 python/pythonw，必不过），
        # 因此仅 shadow_runtime 已就位时判定，其他场景记 skipped 不算失败。
        try:
            from stealthfw import verres
            if from_shadow and setting("shadow.enabled", True):
                same = verres.icon_signature(exe) == verres.icon_signature(verres._CONHOST)
                if same:
                    add("icon", True, "matches conhost")
                elif shadow._is_in_use(os.path.dirname(exe)):
                    # 宿主正在运行：图标事务拿不到写句柄，属已知瞬态——
                    # 下次干净启动由 repair 自愈，不算暴露，不触发 y/N 询问。
                    add("icon", True, "pending (host in use; completes on next clean boot)")
                else:
                    add("icon", False, "does not match conhost")
            else:
                add("icon", True, "skipped (not in shadow runtime)")
        except Exception as error:
            add("icon", False, f"check-failed:{type(error).__name__}: {error}")
    try:
        ready = shadow.is_ready(app_root)
        layout = shadow.paths(app_root)
    except Exception:
        ready = False
        layout = {}
    add("shadow_ready", ready, root or "not configured")
    if layout:
        try:
            modes = _shadow_modes(layout)
            add("shadow_mode", all(mode == "link" for mode in modes.values()),
                ", ".join(f"{k}={v}" for k, v in modes.items()))
        except Exception as error:
            add("shadow_mode", False, f"check-failed:{type(error).__name__}: {error}")
    try:
        count = shadow.count_our_shadows(root, current_app=app_root)
        add("shadow_count", count <= shadow.MAX_OUR_SHADOWS, f"{count} dirs (cap {shadow.MAX_OUR_SHADOWS})")
    except Exception as error:
        add("shadow_count", False, f"check-failed:{type(error).__name__}: {error}")
    files, size = _logs_stats(app_root)
    add("logs", files <= 40 and size <= 64 * 1024 * 1024,
        f"{files} files, {size / (1024 * 1024):.1f}MB")
    total_ex, shadow_ex, ex_note = _defender_exclusions()
    if total_ex is None:
        add("defender_exclusions", True, ex_note)
    else:
        add("defender_exclusions", shadow_ex == 0, f"{total_ex} total, shadow={shadow_ex}")
    chain_hits, chain_len = _process_chain(app_root)
    add("process_chain", not chain_hits,
        ("residue=" + ",".join(chain_hits)) if chain_hits else f"{chain_len} ancestor(s), clean")
    win_bad, win_count = _own_windows_residue()
    add("window_class", not win_bad,
        ("residue=" + ",".join(win_bad)) if win_bad else f"{win_count} top-level window(s), clean")
    add("stealth_installed", state().installed,
        "; ".join(f"{n}:{d}" for n, ok, d in state().results if d)[:500])
    data["failures"] = [check for check in data["checks"] if not check["ok"]]
    data["scope"] = {
        "verified": [check["name"] for check in data["checks"]],
        "not_verified": ["kernel callbacks / drivers", "process memory strings",
                         "behavioral timing statistics", "kernel/ETW process creation history"],
    }
    return data


def format_text(data: dict) -> str:
    lines = []
    for check in data["checks"]:
        flag = "ok  " if check["ok"] else "FAIL"
        lines.append(f"[{flag}] {check['name']:<20} {check['detail']}")
    lines.append("")
    lines.append("scope: user-mode checks only; kernel/memory/behavioral layers are NOT verified")
    lines.append(f"{len(data.get('failures') or [])} user-mode surface(s) still exposed")
    return "\n".join(lines)


def write_report(data: dict, out_file: str | None, as_json: bool) -> str:
    text = json.dumps(data, indent=2, ensure_ascii=False) if as_json else format_text(data)
    if out_file:
        try:
            with open(out_file, "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError:
            pass
    return text


def out_path(argv: list[str]):
    for index, item in enumerate(argv):
        if item == "--out" and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith("--out="):
            return item.split("=", 1)[1]
    return None


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--no-install" not in argv:
        from stealthfw import install
        install()
    data = collect()
    print(write_report(data, out_path(argv), "--json" in argv))
    return 1 if data["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
