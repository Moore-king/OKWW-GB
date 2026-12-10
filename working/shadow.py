"""Shadow runtime.

The process name and image path are the two cheapest things for a kernel
anti-cheat to check and the two most expensive for a user-mode tool to fake:
the kernel records the image path at creation time and nothing in user mode can
rewrite it afterwards.  So the runtime is *launched* from a neutral location
instead of being disguised after the fact:

    %LOCALAPPDATA%\\Programs\\<hex>\\<RandomName>.exe          <- pythonw.exe
    %LOCALAPPDATA%\\Programs\\<hex>\\python312.dll             <- hard link
    %LOCALAPPDATA%\\Programs\\<hex>\\Lib                       <- junction -> python\\Lib
    %LOCALAPPDATA%\\Programs\\<hex>\\app                       <- junction -> working dir
    %LOCALAPPDATA%\\Programs\\<hex>\\<boot>.py                 <- loader

Hard links and directory junctions cost no disk space, keep a single copy of the
runtime, and make ``sys.prefix``, ``sys.executable``, the PEB image path and the
working directory all resolve inside an unremarkable directory.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys

from stealthfw import naming

logger = logging.getLogger("stealthfw.shadow")

_RUNTIME_FILES = ("python312.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll")
_STATE_FILE = "stealth_shadow.txt"
_LAUNCH_FILE = "stealth_launch.cmd"


def paths(app_dir: str | None = None) -> dict:
    app_dir = os.path.abspath(app_dir or os.getcwd())
    root = naming.get("shadow_dir")
    if not root:
        naming.install()
        root = naming.get("shadow_dir")
    exe = os.path.join(root, naming.get("exe_name") or "RuntimeHost.exe")
    loader = os.path.join(root, naming.get("loader_name") or "boot.py")
    return {
        "app_dir": app_dir,
        "runtime_dir": _runtime_dir(),
        "root": root,
        "exe": exe,
        "loader": loader,
        "lib_link": os.path.join(root, "Lib"),
        "app_link": os.path.join(root, "app"),
        "state": os.path.join(app_dir, _STATE_FILE),
    }


def _runtime_dir() -> str:
    """The bundled interpreter directory (``...\\python``)."""
    candidate = os.path.join(os.path.dirname(sys.executable))
    if os.path.isfile(os.path.join(candidate, "python312.dll")):
        return candidate
    # Running from the shadow already: fall back to the recorded origin.
    origin = os.environ.get("STEALTH_ORIGIN_RUNTIME", "")
    if origin and os.path.isdir(origin):
        return origin
    return candidate


def _same_file(left: str, right: str) -> bool:
    try:
        a, b = os.stat(left), os.stat(right)
        return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)
    except OSError:
        return False


def _link_or_copy(source: str, target: str, force: bool = False) -> str:
    if os.path.exists(target):
        if _same_file(source, target):
            # Hard link already points at the runtime image.  It cannot be
            # replaced while that image is mapped (the build itself runs on it).
            return "exists"
        if not force:
            return "exists"
        try:
            os.unlink(target)
        except OSError:
            return "locked"
    try:
        os.link(source, target)
        return "hardlink"
    except OSError:
        try:
            shutil.copy2(source, target)
            return "copy"
        except OSError as error:
            raise OSError(f"cannot stage {os.path.basename(source)}: {error}") from error


def _junction(link: str, target: str, force: bool = False) -> str:
    """把 link 指向 target：junction → 符号链接 → 直接复制，逐级降级。

    以前这里 mklink 失败就抛异常，于是整条影子链断掉（启动器只打一句
    "构建失败"，原因被吞掉）。实际环境里 junction 会因为文件系统、安全软件、
    组策略、云同步目录等原因建不出来，所以必须有兜底；最后一级是真复制，
    占空间但一定能用。
    """
    if os.path.isdir(link):
        if not force:
            return "exists"
        try:
            # 只对目录条目本身调用 rmdir：junction/符号链接不会跟随到目标
            os.rmdir(link)
        except OSError:
            return "busy"
    os.makedirs(os.path.dirname(link), exist_ok=True)
    errors = []
    for mode, flag in (("junction", "/J"), ("symlink", "/D")):
        result = subprocess.run(
            ["cmd", "/c", "mklink", flag, link, target],
            capture_output=True, text=True, creationflags=0x08000000)
        if result.returncode == 0 and os.path.isdir(link):
            return mode
        errors.append(f"mklink {flag}: {(result.stderr or result.stdout or '').strip()}")
    try:
        shutil.copytree(target, link, dirs_exist_ok=True)
        return "copy"
    except OSError as error:
        errors.append(f"copytree: {error}")
    raise OSError("; ".join(errors) or "unknown error")


LOADER_TEMPLATE = '''"""Shadow runtime entry point (generated)."""

import os
import runpy
import sys

APP_DIR = {app_dir!r}


def main():
    os.makedirs(APP_DIR, exist_ok=True)
    sys.path.insert(0, APP_DIR)
    if os.path.normcase(os.getcwd()) != os.path.normcase(APP_DIR):
        try:
            os.chdir(APP_DIR)
        except OSError:
            pass
    # 入口是 stealthfw 自己的 stealth_main.py，不是应用的 main.py：
    # ok 框架保持原样，隐蔽化完全由本包提供。
    target = os.path.join(APP_DIR, "stealth_main.py")
    sys.argv[0] = target
    runpy.run_path(target, run_name="__main__")


if __name__ == "__main__":
    main()
'''


def build(app_dir: str | None = None, force: bool = False) -> dict:
    """Create or refresh the shadow runtime.  Returns the layout dict."""
    layout = paths(app_dir)
    runtime = layout["runtime_dir"]
    if not os.path.isdir(runtime):
        raise OSError(f"runtime directory not found: {runtime}")
    os.makedirs(layout["root"], exist_ok=True)

    report = {}
    # pythonw.exe keeps the app console-less, exactly like the shipped launcher.
    console_free = os.path.join(runtime, "pythonw.exe")
    console = os.path.join(runtime, "python.exe")
    source_exe = console_free if os.path.isfile(console_free) else console
    if not os.path.isfile(source_exe):
        raise OSError("no python executable in the runtime directory")
    report["exe"] = _link_or_copy(source_exe, layout["exe"], force)
    for name in _RUNTIME_FILES:
        source = os.path.join(runtime, name)
        if os.path.isfile(source):
            report[name] = _link_or_copy(source, os.path.join(layout["root"], name), force)
    report["Lib"] = _junction(layout["lib_link"], os.path.join(runtime, "Lib"), force)
    # Extension modules (_ctypes, _socket, ...) live in DLLs, and Python only
    # puts "<prefix>\\DLLs" on sys.path when it exists - so it has to exist in the
    # shadow too.  Scripts/tcl are linked for the same reason: a console script
    # or tkinter import must keep working.
    for extra in ("DLLs", "Scripts", "tcl"):
        source_dir = os.path.join(runtime, extra)
        if os.path.isdir(source_dir):
            report[extra] = _junction(os.path.join(layout["root"], extra), source_dir, force)
    report["app"] = _junction(layout["app_link"], layout["app_dir"], force)

    with open(layout["loader"], "w", encoding="utf-8") as handle:
        handle.write(LOADER_TEMPLATE.format(app_dir=layout["app_dir"]))
    report["loader"] = "written"
    report["app_json"] = _stage_app_json(layout)
    _write_state(layout)
    return report


def _stage_app_json(layout: dict) -> str:
    """Keep an innocuous stand-in for the launcher preferences in the shadow.

    ``PYAPPIFY_APP_JSON_PATH`` is rewritten in the PEB (not in ``os.environ``) by
    :mod:`stealthfw.identity`, so a scanner following the value finds a valid
    file that names nothing.
    """
    source = os.path.join(os.path.dirname(layout["app_dir"]), "app.json")
    if not os.path.isfile(source):
        return "missing"
    target = os.path.join(layout["root"], "app.json")
    try:
        import json
        with open(source, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        # Strip the product identity, keep the fields the app actually reads.
        safe = {
            "name": naming.get("exe_name", "runtime").rsplit(".", 1)[0],
            "current_version": document.get("current_version"),
            "app_starting_version": document.get("app_starting_version"),
            "current_profile": document.get("current_profile"),
            "update_method": document.get("update_method", "MANUAL_UPDATE"),
            "auto_start": bool(document.get("auto_start", False)),
            "installed": True,
            "running": False,
            "profiles": [],
            "available_versions": [],
            "update_note": [],
        }
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(safe, handle, indent=2)
        return "staged"
    except (OSError, ValueError) as error:
        return f"failed: {error}"


def _launcher_env(layout: dict) -> str:
    """把 pyappify 需要的变量写进生成的启动器。

    这些值原本由官方 ``ok-ww.cmd`` 设置。现在走影子启动，启动器自己带齐，
    这样 ``ok-ww.cmd`` 可以保持原样（随时能用来跑未改造版本）。
    """
    version, profile = "v3.8.20", "China"
    app_json = os.path.join(os.path.dirname(layout["app_dir"]), "app.json")
    try:
        import json
        with open(app_json, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        version = document.get("current_version") or version
        profile = document.get("current_profile") or profile
    except (OSError, ValueError):
        pass
    return (
        f'set "PYAPPIFY_APP_VERSION={version}"\r\n'
        f'set "PYAPPIFY_APP_STARTING_VERSION={version}"\r\n'
        f'set "PYAPPIFY_APP_PROFILE={profile}"\r\n'
        f'set "PYAPPIFY_APP_JSON_PATH={app_json}"\r\n'
        'set "PYAPPIFY_UPGRADEABLE=0"\r\n'
    )


def _write_state(layout: dict) -> None:
    """生成诊断用状态文件 + 可直接双击的启动器。

    ``stealth_shadow.txt``：三行明文（宿主 exe / 加载器 / 应用目录），供工具与自检读取。
    ``stealth_launch.cmd``：``run.ps1`` 和自己双击都用它启动——批处理里不出现安装路径。
    """
    try:
        with open(layout["state"], "w", encoding="utf-8", newline="\n") as handle:
            handle.write(layout["exe"] + "\n")
            handle.write(layout["loader"] + "\n")
            handle.write(layout["app_link"] + "\n")
    except OSError as error:
        logger.debug("cannot write %s: %s", layout["state"], error)

    launcher = os.path.join(layout["app_dir"], _LAUNCH_FILE)
    script = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        'set "PYTHONHOME="\r\n'
        'set "PYTHONPATH="\r\n'
        'set "PYTHONSTARTUP="\r\n'
        'set "PYTHONUSERBASE="\r\n'
        'set "PYTHONEXECUTABLE="\r\n'
        'set "VIRTUAL_ENV="\r\n'
        'set "CONDA_PREFIX="\r\n'
        'set "CONDA_DEFAULT_ENV="\r\n'
        'set "PYTHONIOENCODING=utf-8"\r\n'
        'set "PYTHONUNBUFFERED=1"\r\n'
        'set "PYTHONNOUSERSITE=1"\r\n'
        + _launcher_env(layout) +
        f'cd /d "{layout["app_link"]}"\r\n'
        f'start "" "{layout["exe"]}" "{layout["loader"]}" %*\r\n'
    )
    try:
        with open(launcher, "w", encoding="utf-8", newline="") as handle:
            handle.write(script)
    except OSError as error:
        logger.debug("cannot write %s: %s", launcher, error)


def is_ready(app_dir: str | None = None) -> bool:
    try:
        layout = paths(app_dir)
    except Exception:
        return False
    return (os.path.isfile(layout["exe"]) and os.path.isfile(layout["loader"])
            and os.path.isdir(layout["lib_link"]) and os.path.isdir(layout["app_link"])
            and os.path.isdir(os.path.join(layout["root"], "DLLs")))


def launch(app_dir: str | None = None, extra_args: list[str] | None = None) -> list[str]:
    layout = paths(app_dir)
    return [layout["exe"], layout["loader"], *(extra_args or [])]


def state_lines(app_dir: str | None = None) -> list[str]:
    layout = paths(app_dir)
    return [layout["exe"], layout["loader"], layout["app_link"]]
