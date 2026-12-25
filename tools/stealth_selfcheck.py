"""隐蔽层一键自检（P4：影子宿主启动 / 标题清扫 / seed 轮换的回归验证脚本化）。

**必须用仓库内置运行时跑**（E 组要 import psutil/PySide6 等内置运行时才有的库，
系统 python 会大面积假 FAIL——§10"构建运行时"同款坑）：

    ok-ww\\data\\apps\\ok-ww\\python\\python.exe tools\\stealth_selfcheck.py              # 全部（含影子宿主启动）
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe tools\\stealth_selfcheck.py --skip-host  # 只跑离线检查（不拉起宿主进程）

四组检查：
  A 配置    stealth.json 可解析、开关齐全、seed 就位（只显长度，不回显内容）；
  B 命名回归 naming.install 确定性 / seed 轮换互异 / 表值中性化 / 线程名与文本清扫；
  C 影子就绪 用部署 seed 复现名字表 → shadow.is_ready()（不启动任何进程）；
  E 层状态  adapters.apply 真实执行，逐层断言无 failed + 确定性层精确状态
            （v3.8.31.01 起，覆盖 window/input/capture/artifacts 各层生效面）；
  D 宿主自检 拉起影子宿主跑 `-m stealthfw selfcheck --out`（GUI 程序无 stdout，
            走报告文件；报告写临时目录，读完即删）。

退出码：0 = 全过；1 = 有 FAIL。SKIP 不影响退出码。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
STEALTH_JSON = APP / "stealth.json"
SHADOW_STATE = APP / "stealth_shadow.txt"

# 命名表里绝不允许出现的归属词（与 stealthfw.selfcheck._hits 同源口径）
PRODUCT_STRINGS = ("ok-ww", "okww", "okww-gb", "wuthering", "wuwa", "鸣潮", "coco-ww")

sys.path.insert(0, str(APP))

RESULTS: list[tuple[str, bool, str]] = []


def check(group: str, ok: bool, detail: str = "") -> bool:
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {group}{(' — ' + detail) if detail else ''}")
    RESULTS.append((group, bool(ok), detail))
    return ok


def skip(group: str, detail: str = "") -> None:
    print(f"  [SKIP] {group}{(' — ' + detail) if detail else ''}")
    RESULTS.append((group, True, f"skipped: {detail}"))


# ---------------------------------------------------------------- A 配置
def check_config() -> dict | None:
    print("[A] 配置静态检查")
    try:
        data = json.loads(STEALTH_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        check("config.parse", False, f"{e}")
        return None
    check("config.parse", True, str(STEALTH_JSON))

    seed = data.get("seed")
    check("config.seed",
          isinstance(seed, str) and bool(re.fullmatch(r"[0-9a-f]{32}", seed)),
          f"32 位 hex seed {'就位' if seed else '缺失'}（内容不回显）")
    check("config.enabled", data.get("enabled") is True,
          "enabled=true")
    identity = data.get("identity") or {}
    check("config.identity_keys",
          all(k in identity for k in ("unlink_modules", "scrub_command_line",
                                      "neutral_thread_names")),
          "identity 关键开关齐全")
    window = data.get("window") or {}
    check("config.window_sweep",
          "sweep_seconds" in window and "disguise_title" in window,
          f"标题清扫配置就位（sweep_seconds={window.get('sweep_seconds')}）")
    return data


# ---------------------------------------------------------------- B 命名回归
def check_naming() -> None:
    print("[B] 命名回归（内存态，不落盘）")
    from stealthfw import naming

    seed_a, seed_b = "a" * 32, "b" * 32
    table_a1 = naming.install(seed_a)
    table_a2 = naming.install(seed_a)
    check("naming.determinism", table_a1 == table_a2,
          "同 seed 两次 install 名字表逐键一致")

    table_b = naming.install(seed_b)
    # 2026-12-24 P0-2 起命名分两类：影子路径/宿主名/日志基名由安装路径派生（同一安装
    # 不随 seed 变）；窗口标题/互斥体/临时前缀才随 seed 轮换。旧断言"四项全变"已过时。
    stable_changed = [k for k in ("shadow_dir", "exe_name", "log_basename")
                      if table_a1.get(k) != table_b.get(k)]
    rotated_same = [k for k in ("gui_title", "mutex", "temp_prefix")
                    if table_a1.get(k) == table_b.get(k)]
    check("naming.rotation", not stable_changed and not rotated_same,
          f"换 seed：稳定字段不变（变了 {stable_changed}）/ 轮换字段全变（没变 {rotated_same}）")

    leaks = [(k, v) for k, v in table_b.items()
             if isinstance(v, str) and any(p in v.lower() for p in PRODUCT_STRINGS)]
    check("naming.neutral_values", not leaks,
          "名字表无任何归属词" if not leaks else f"泄漏: {leaks}")

    t1, t2 = naming.thread_name("ok-script"), naming.thread_name("ExitWatchdog")
    check("naming.thread_neutral",
          t1 != t2 and not any(p in t1.lower() for p in PRODUCT_STRINGS),
          f"ok-script→{t1}, ExitWatchdog→{t2}（中性且互异）")

    scrubbed = naming.sanitize_text("running ok-ww task", {"ok-ww": "app"})
    check("naming.sanitize_text", "ok-ww" not in scrubbed and "app" in scrubbed,
          f"清扫结果: {scrubbed!r}")
    naming.install(seed_a)  # 恢复到 seed_a 态，供后续 C/D 使用


# ---------------------------------------------------------------- C 影子就绪
def check_shadow_ready(config: dict | None) -> None:
    print("[C] 影子就绪检查（不启动进程）")
    if not config:
        skip("shadow.ready", "配置不可用")
        return
    from stealthfw import naming, shadow

    # 装载部署 seed，让名字表与真实影子一致（B 组结尾停在测试 seed 上）
    naming.install(config.get("seed"))
    layout = shadow.paths(str(APP))  # paths 内部会按部署 seed 取名字表
    ready = shadow.is_ready(str(APP))
    check("shadow.ready", ready,
          f"宿主={Path(layout['exe']).name}，loader={Path(layout['loader']).name}"
          f"（junction 指向当前安装: {'是' if ready else '否'}）")


# ---------------------------------------------------------------- D 宿主自检
def check_host() -> None:
    print("[D] 影子宿主启动自检（拉起宿主跑 -m stealthfw selfcheck）")
    if not SHADOW_STATE.is_file():
        skip("host.selfcheck", f"没有 {SHADOW_STATE.name}（影子未构建过）")
        return
    lines = SHADOW_STATE.read_text(encoding="utf-8").splitlines()
    if len(lines) < 3:
        skip("host.selfcheck", "状态文件不完整")
        return
    exe, _loader, app_link = lines[0], lines[1], lines[2]
    if not Path(exe).is_file():
        skip("host.selfcheck", "宿主 exe 不存在（可能已被清理）")
        return

    # 复刻 stealth_launch.cmd 的环境口径（PYTHON* 清场 + PYAPPIFY_*）
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTHON", "VIRTUAL_ENV", "CONDA"))}
    env["PYTHONNOUSERSITE"] = "1"
    try:
        app_json = json.loads((APP.parent / "app.json").read_text(encoding="utf-8"))
        env["PYAPPIFY_APP_VERSION"] = app_json.get("current_version") or ""
        env["PYAPPIFY_APP_PROFILE"] = app_json.get("current_profile") or "China"
        env["PYAPPIFY_APP_JSON_PATH"] = str(APP.parent / "app.json")
        env["PYAPPIFY_UPGRADEABLE"] = "0"
    except (OSError, ValueError):
        pass

    tmp = Path(tempfile.gettempdir()) / f"stealth_check_{os.getpid()}.json"
    if tmp.exists():
        try:
            os.remove(tmp)
        except OSError:
            pass
    try:
        proc = subprocess.run(
            [exe, "-m", "stealthfw", "selfcheck", "--json", "--out", str(tmp)],
            cwd=app_link, env=env, timeout=90,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if proc.returncode not in (0, 1):
            check("host.selfcheck", False, f"宿主退出码 {proc.returncode}")
            return
        if not tmp.is_file():
            check("host.selfcheck", False, "宿主没写出报告（--out 落空）")
            return
        report = json.loads(tmp.read_text(encoding="utf-8"))
        failures, warns = [], []
        for c in report.get("checks", []):
            if c["ok"]:
                continue
            if c["name"] == "elevated":
                # 反映的是调用方权限（正常使用由启动器 UAC 提供），不是隐蔽层缺陷
                warns.append("elevated:" + c["detail"][:40])
            else:
                failures.append(f"{c['name']}:{c['detail'][:40]}")
        for w in warns:
            print(f"  [WARN] host.elevated — {w.split(':', 1)[1]}"
                  f"（调用方未提权；正常使用时启动器会弹 UAC，不算隐蔽层问题）")
        check("host.selfcheck", not failures,
              "; ".join(failures) or f"宿主内 {len(report.get('checks', []))} 项全过")
    except subprocess.TimeoutExpired:
        check("host.selfcheck", False, "宿主 90 秒未退出（卡死？用 dump_hang 抓）")
    except Exception as e:
        check("host.selfcheck", False, f"{type(e).__name__}: {e}")
    finally:
        try:
            if tmp.exists():
                os.remove(tmp)
        except OSError:
            pass


# ---------------------------------------------------------------- E 补丁层生效状态
# 关键层必须无 failed；确定性层断言精确状态。window_title 在无 Qt 环境返回
# no-qt 属正常（宿主内才有 Qt），只查 failed。v3.8.31.01 新增（薄弱点盘点：
# 原来自检只覆盖 naming/影子/宿主，window/input/capture/artifacts 各层的
# 实际生效状态没纳入检查面——adapters.apply 的返回值本身就是各层状态）。
LAYER_EXPECT = {
    # name -> 接受的 detail 前缀集合（None = 只要求非 failed）
    "input": None,
    "logger": None,
    "mutex_owner": None,
    "settings_cleanup": None,
    "analytics": None,
    "capture_jitter": {"wrapped", "already"},
    "task_wait_jitter": {"wrapped", "already"},
    "dc_cleanup": None,
    "window_sweep": None,
}


def check_layers() -> None:
    print("[E] 补丁层生效状态（adapters.apply 真实执行，宿主环境）")
    try:
        from stealthfw import _state, adapters
        from stealthfw import load_settings
    except Exception as e:
        check("layers.import", False, f"{type(e).__name__}: {e}")
        return
    try:
        _state.settings = load_settings(str(APP))
        _state.enabled = True
    except Exception as e:
        check("layers.settings", False, f"{type(e).__name__}: {e}")
        return
    try:
        adapters.apply()
    except Exception as e:
        check("layers.apply", False, f"{type(e).__name__}: {e}")
        return
    steps = {}
    for name, detail in adapters.applied():
        steps[name] = detail  # 后次覆盖前次（幂等重跑取最终态）
    failed = [n for n, d in steps.items() if d.startswith("failed(")]
    check("layers.no_failures", not failed,
          "全部层无 failed" if not failed else f"failed 层: {failed}")

    for name, accepted in LAYER_EXPECT.items():
        detail = steps.get(name)
        if detail is None:
            check(f"layer.{name}", False, "apply 输出里没有这一层（登记表遗漏？）")
        elif accepted is not None:
            check(f"layer.{name}", detail.split(",")[0] in accepted
                  or any(detail.startswith(a) for a in accepted),
                  f"detail={detail}")
        else:
            check(f"layer.{name}", not detail.startswith("failed("), f"detail={detail}")

    # 确定性层：settings_cleanup 必须是 launcher-options-off（死设置清理生效）
    check("layer.settings_cleanup_value",
          steps.get("settings_cleanup") == "launcher-options-off",
          f"detail={steps.get('settings_cleanup')}")


def main() -> int:
    config = check_config()
    check_naming()
    check_shadow_ready(config)
    check_layers()
    check_host() if "--skip-host" not in sys.argv else skip("host.selfcheck", "--skip-host")

    fails = [r for r in RESULTS if not r[1]]
    print(f"\n合计 {len(RESULTS)} 项：PASS {len(RESULTS) - len(fails)} / FAIL {len(fails)}"
          f"（SKIP 不计入失败）")
    if fails:
        for name, _ok, detail in fails:
            print(f"  失败项: {name} — {detail}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
