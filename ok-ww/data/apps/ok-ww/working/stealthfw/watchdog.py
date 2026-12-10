"""卡死取证与工坊护栏。

两件事，都只在用户态、只在运行时，不碰 ok-ww 的文件：

1. **卡死取证**：后台线程每秒用 ``IsHungAppWindow`` 检查自己的主窗口（就是
   Windows 任务管理器里“未响应”用的那个判断）。持续无响应超过阈值就把
   *所有*线程的 Python 堆栈写进 ``logs/hang-<时间>.log``。实测窗口卡死时
   日志线程也会停，所以很难靠日志定位，必须靠这个现场快照。

2. **工坊护栏**：工坊删除/保存队伍时会在 GUI 线程里调用
   ``_reload_live_team_code``，把正在战斗的任务里已经实例化的角色对象换成
   新类。战斗线程仍在用这些对象，轻则界面卡住几秒，重则直接死锁。这里在
   任务运行中跳过替换（下次开始任务自然会用新代码），并把跳过写进日志。
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import faulthandler
import logging
import os
import sys
import shutil
import threading
import time

logger = logging.getLogger("stealthfw.watchdog")

_u32 = ctypes.WinDLL("user32", use_last_error=True) if sys.platform == "win32" else None
_started = False


def _own_windows() -> list[int]:
    pid = os.getpid()
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def callback(hwnd, _lparam):
        process = wt.DWORD()
        _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(process))
        if (process.value == pid and _u32.IsWindowVisible(hwnd)
                and _u32.GetWindowTextLengthW(hwnd) > 0):
            found.append(hwnd)
        return True

    _u32.EnumWindows(callback, 0)
    return found


_hwnd_cache = 0


def _watch_windows() -> list[int]:
    """缓存自己的主窗口句柄：枚举全部顶层窗口只在第一次/句柄失效时做。"""
    global _hwnd_cache
    if _hwnd_cache and _u32.IsWindow(_hwnd_cache):
        return [_hwnd_cache]
    windows = _own_windows()
    _hwnd_cache = windows[0] if windows else 0
    return windows


def _title(hwnd: int) -> str:
    length = _u32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    _u32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _dump(reason: str, hwnd: int | None) -> str | None:
    folder = os.path.join(os.getcwd(), "logs")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("hang-%Y%m%d-%H%M%S.log"))
    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(f"reason: {reason}\n")
            handle.write(f"pid: {os.getpid()} hwnd: {hwnd}\n")
            handle.write(f"title: {_title(hwnd) if hwnd else ''}\n")
            handle.write("threads: " + ", ".join(
                f"{t.name}(daemon={t.daemon})" for t in threading.enumerate()) + "\n\n")
            faulthandler.dump_traceback(file=handle, all_threads=True)
    except Exception:  # noqa: BLE001 - 取证失败不能影响程序
        logger.debug("hang dump failed", exc_info=True)
        return None
    logger.warning(f"GUI unresponsive for {reason}, stacks written to {path}")
    return path


# --------------------------------------------------------------------------
# 工坊护栏
# --------------------------------------------------------------------------
def _patch_reload(cls) -> None:
    current = getattr(cls, "_reload_live_team_code", None)
    if current is None or getattr(current, "_sfw", False):
        return

    def _reload_live_team_code(self, team, _original=current):
        executor = getattr(self, "executor", None)
        if executor is not None and getattr(executor, "current_task", None) is not None:
            logger.info("workshop reload skipped: a task is running, "
                        "imported code takes effect on the next start")
            return 0
        return _original(self, team)

    _reload_live_team_code._sfw = True
    _reload_live_team_code._sfw_original = current
    cls._reload_live_team_code = _reload_live_team_code
    logger.info("workshop reload guard installed")


def _patch_delete(module) -> None:
    """把“删队伍”从 GUI 线程里挪开。

    插件原来的做法是在按钮回调里直接 ``shutil.rmtree``，目录带异常 ACL、被占用
    或指向慢设备时整个界面就一起卡死。这里改成同盘 ``os.replace`` 秒移到
    ``configs/custom_teams/.trash``（只改父目录项，不碰子项 ACL），真正删除丢给
    后台线程；移不动就退化成后台删除，界面立刻返回。
    """
    current = getattr(module, "delete_custom_team", None)
    if current is None or getattr(current, "_sfw", False):
        return

    def delete_custom_team(team, _original=current):
        loader = sys.modules.get("src.char.CustomCharLoader")
        if loader is None:
            try:
                from src.char import CustomCharLoader as loader
            except Exception:  # noqa: BLE001
                return _original(team)

        folder = None
        try:
            folder = loader.get_custom_team_folder(team)
            trash = loader.get_custom_team_root() / ".trash"
            trash.mkdir(parents=True, exist_ok=True)
            target = trash / f"{folder.name}-{int(time.time())}"
            os.replace(str(folder), str(target))
            threading.Thread(target=shutil.rmtree, args=(str(target),),
                             kwargs={"ignore_errors": True}, name="team-trash", daemon=True).start()
            logger.info(f"custom team moved to trash: {target.name}")
        except Exception as error:  # noqa: BLE001
            logger.warning(f"safe team delete fell back to background remove: {error}")
            if folder is not None:
                threading.Thread(target=shutil.rmtree, args=(str(folder),),
                                 kwargs={"ignore_errors": True}, name="team-trash", daemon=True).start()
        try:
            loader.clear_team_char_cache(loader.normalize_team(team))
        except Exception:  # noqa: BLE001
            logger.debug("clear team cache failed", exc_info=True)
        return folder

    delete_custom_team._sfw = True
    delete_custom_team._sfw_original = current
    module.delete_custom_team = delete_custom_team
    logger.info("workshop safe delete installed")


def _instrument(cls) -> None:
    """给工坊的切换动作加计时：超过 80ms 才写日志，用来定位“切换卡顿”。"""
    try:
        from ok.util.logger import Logger
    except Exception:  # noqa: BLE001
        return
    log = Logger.get_logger("workshop-timing")
    for name in ("_team_selected", "_member_selected", "_load_editor_code", "_refresh_team_list"):
        current = getattr(cls, name, None)
        if current is None or getattr(current, "_sfw_timed", False):
            continue

        def wrapper(self, *args, _name=name, _original=current, **kwargs):
            start = time.perf_counter()
            try:
                return _original(self, *args, **kwargs)
            finally:
                cost = (time.perf_counter() - start) * 1000
                if cost >= 40:
                    log.info(f"workshop {_name} took {cost:.0f} ms")

        wrapper._sfw_timed = True
        wrapper._sfw_timed_original = current
        setattr(cls, name, wrapper)


def patch_workshop() -> bool:
    """给已加载的工坊模块挂上护栏（可重复调用，直到插件加载出来为止）。"""
    from stealthfw import enabled

    found = False
    for module in list(sys.modules.values()):
        cls = getattr(module, "WorkshopTab", None)
        if not isinstance(cls, type):
            continue
        found = True
        if enabled("integrate.guard_workshop_reload", True):
            _patch_reload(cls)
        if enabled("integrate.safe_team_delete", True):
            _patch_delete(module)
        if enabled("diagnostics.slow_ui_log", True):
            _instrument(cls)
    return found


# --------------------------------------------------------------------------
# 界面事件循环延迟
# --------------------------------------------------------------------------
def start_ui_lag_timer(interval_ms: int = 100, threshold_ms: int = 120) -> str:
    """真正创建 QTimer —— 必须在 QApplication 之后调用。"""
    from PySide6.QtCore import QTimer
    from ok.util.logger import Logger

    if globals().get("_ui_timer") is not None:
        return "already"
    log = Logger.get_logger("ui-lag")
    state = {"last": time.perf_counter()}

    def tick():
        now = time.perf_counter()
        drift = (now - state["last"]) * 1000 - interval_ms
        state["last"] = now
        if drift > threshold_ms:
            log.info(f"ui event loop lag {drift:.0f} ms")

    timer = QTimer()
    timer.setInterval(interval_ms)
    timer.timeout.connect(tick)
    timer.start()
    globals()["_ui_timer"] = timer
    return f"{interval_ms}ms / >{threshold_ms}ms"


def install_ui_lag_monitor(interval_ms: int = 100, threshold_ms: int = 120) -> str:
    """挂到 MainWindow 构造完成后启动（configure 阶段 QApplication 还没建）。"""
    try:
        from ok.ui.qt.MainWindow import MainWindow
    except Exception as error:  # noqa: BLE001
        return f"missing({type(error).__name__})"
    if getattr(MainWindow, "_sfw_lag", False):
        return "already"
    current = MainWindow.__init__

    def __init__(self, *args, **kwargs):
        current(self, *args, **kwargs)
        try:
            start_ui_lag_timer(interval_ms, threshold_ms)
        except Exception:  # noqa: BLE001
            logger.debug("ui lag timer failed", exc_info=True)

    __init__._sfw_lag = True
    MainWindow.__init__ = __init__
    MainWindow._sfw_lag = True
    return f"armed {interval_ms}ms / >{threshold_ms}ms"


# --------------------------------------------------------------------------
def _loop(interval: float, threshold: float) -> None:
    guard_ready = False
    hung_since = None
    last_dump = 0.0
    while True:
        time.sleep(interval)
        if not guard_ready:
            try:
                guard_ready = patch_workshop()
            except Exception:  # noqa: BLE001
                logger.debug("workshop guard failed", exc_info=True)
        try:
            windows = _watch_windows()
            hung = bool(windows) and any(_u32.IsHungAppWindow(h) for h in windows)
        except Exception:  # noqa: BLE001
            continue
        if not hung:
            hung_since = None
            continue
        hung_since = hung_since or time.time()
        if time.time() - hung_since < threshold or time.time() - last_dump < 60:
            continue
        _dump(f"{threshold:.0f}s", windows[0] if windows else None)
        last_dump = time.time()
        hung_since = None


def start(interval: float = 2.0, threshold: float = 8.0) -> str:
    global _started
    if _started:
        return "already"
    if sys.platform != "win32":
        return "skipped"
    from stealthfw import enabled

    if not enabled("diagnostics.hang_dump", True):
        return "off"
    _started = True
    try:
        folder = os.path.join(os.getcwd(), "logs")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "watchdog.log"), "a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} watchdog started "
                         f"interval={interval}s threshold={threshold}s\n")
    except Exception:  # noqa: BLE001
        pass
    thread = threading.Thread(target=_loop, args=(interval, threshold),
                              name="hang-watchdog", daemon=True)
    thread.start()
    return f"every {interval}s / >{threshold:.0f}s"
