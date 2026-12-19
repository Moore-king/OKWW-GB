"""Moonlight 串流模式的输入链路加固（仅在串流模式激活时生效）。

【状态：未完善，默认停用（维护者 2026-12-19 决定）】
VM 合并成果，Moonlight 适配未跑通（能截图但问题多）；本模块补丁已从
adapters.apply() 注释停用，代码保留等人开发。重新启用见 adapters.py
apply() 列表内的注释说明。方向已转向浏览器串流（browser_stream.py）。

背景（OKWW-DualPC interaction.py 的双机经验）：
- 真实输入要跨过至少一帧渲染才被游戏收到——串流链路上是"编码→网络→解码→
  主机游戏"，上游 Pynput 点击的 down_time 默认 10ms 是窗口消息语义，串流下
  会丢点击/粘键。这里把鼠标/键盘按下时长放宽到 >=40ms，移动后额外沉降，
  保证按键事件完整越过一帧串流。
- 任务暂停/截图断线/退出时，按住的键必须在主机上释放，否则角色会一直跑
  （串流下用户按 Ctrl+Alt+Q 之前键一直按着）。释放看护线程周期巡检，异常时
  释放全部被按住的键。

激活条件：运行时选中的设备是 moonlight 窗口(下拉点选即生效, 无需开关/重启)。
保留"启用 Moonlight 串流模式"开关只为旧的 auto-launch 语义, 不再作为输入加固
的门槛——维护者明确: 不开关不重启, 点下拉就切。
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path

logger = logging.getLogger("stealthfw.moonlight_stream")

# DualPC 经验值: UI 按压 >= 40ms, 移动沉降 >= 60ms(框架自带 20ms + 这里 30ms)
MIN_PRESS_SECONDS = 0.04
MOVE_SETTLE_SECONDS = 0.03
WATCH_INTERVAL = 0.5

_MARK = "_sfw_moonlight_wrapped"

# 与 config.py 的 MOONLIGHT_EXES 保持一致（安装版/便携版）。窗口匹配绝不依赖
# "DESKTOP-xxx - Moonlight" 这种标题——维护者明确：别人机器上的标题不一定带 host 名。
MOONLIGHT_EXE_NAMES = ('moonlight-qt.exe', 'moonlight.exe')

# 串流画面由 SDL 渲染窗显示(类名 SDL_app, 标题 "<主机名> - Moonlight"); 社区版 V+ 的
# Qt 外壳/设置窗虽然也叫 Moonlight, 但截它拿不到游戏画面。
_STREAM_WINDOW_CLASS = 'SDL_app'

# Moonlight 默认串流分辨率; 屏幕放得下时优先把串流窗调成这个尺寸(1:1 像素, 不缩放)
_STREAM_NATIVE_SIZE = (1920, 1080)

# 下拉里固定的 moonlight 项——和上游"游戏窗口"一样始终可见, 不依赖 Moonlight 是否已启动
MOONLIGHT_DEVICE_ID = 'pc_moonlight'

_held_lock = threading.Lock()
_held_keys: list = []    # (keyboard.Controller, parsed_key)
_held_mouse: list = []   # (mouse.Controller, button)
_watcher_started = False

# ---- 前台守护 ---------------------------------------------------------------
# Moonlight 只在自己是前台窗口时读键鼠。VM 实测(2026-12-19 日志): 任务运行中人在
# 虚拟机里点 okwwgb/别的窗口, 前台每 ~0.4s 在"串流窗 <-> 其它窗口"之间来回抢,
# `window in background, not clickable` 刷了 50+ 条, 起手到一半断招 14 秒,
# 刷本一路丢点击到 10s 超时。与其默默丢输入, 不如: 记下是谁抢的、抢得凶就暂停。
FOCUS_LOSS_LIMIT = 3            # 统计窗口内丢失前台达到这次数 -> 暂停
FOCUS_LOSS_WINDOW = 10.0        # 统计窗口(秒)
FOCUS_LOST_PAUSE_SECONDS = 15.0  # 持续不在前台这么久 -> 暂停
KEY_TRACE_MIN_INTERVAL = 0.5    # 发按键存帧的最小间隔(秒), 战斗连按时不刷屏
KEY_TRACE_KEEP = 300            # keytrace 目录最多留这么多张

_focus_lock = threading.Lock()
_focus_losses: list = []        # 最近一次丢失前台的时刻(monotonic)
_lost_since = None              # 最近一次 前台->后台 的时刻; None = 当前在前台
_run_since = None               # 执行器最近一次离开暂停态的时刻; None = 未运行
_focus_monitor = None
_gui_bridge = None
_gui_minimized_by_us = False
_task_done_connected = False
_task_done_slot = None
_key_trace_last = -KEY_TRACE_MIN_INTERVAL
_key_trace_queue = None


def _ml_setting(key, default):
    try:
        from stealthfw import setting
        return setting(f'moonlight.{key}', default)
    except Exception:  # noqa: BLE001
        return default


def _ml_enabled(key, default=True) -> bool:
    try:
        from stealthfw import enabled
        return bool(enabled(f'moonlight.{key}', default))
    except Exception:  # noqa: BLE001
        return bool(default)


# ---- 日志降噪 ---------------------------------------------------------------
# 上游 framework 把这三类日志刷到 INFO/WARNING, 每次输入/每次窗口抖动各一条,
# 一次运行刷几百条, 真正的原因("谁抢了前台")反而被埋掉。串流运行时才压:
#   - window in background, not clickable -> 同一类每 2 秒最多记一条
#   - do_update_window_size changed      -> 每 2 秒最多记一条
#   - find_one ... too many 2            -> 每 10 秒最多一条(代码本来就取最高置信度那个)
_LOG_RATE_SECONDS = 2.0
_LOG_TOO_MANY_SECONDS = 10.0
_log_last: dict = {}
_log_filter = None


class _StreamLogFilter(logging.Filter):
    def filter(self, record):
        if (not _streaming_active()
                or not _ml_enabled('log_noise_reduction', True)):
            return True
        msg = record.getMessage()
        key = None
        interval = _LOG_RATE_SECONDS
        if 'find_one:found' in msg and ' too many ' in msg:
            # 文件 handler 是 DEBUG 级别, 改成 DEBUG 仍会写进日志, 所以必须限流。
            key, interval = 'too-many', _LOG_TOO_MANY_SECONDS
        elif 'window in background, not clickable' in msg:
            key = 'not-clickable'
        elif 'do_update_window_size changed,visible:' in msg:
            key = 'geometry'
        if key is None:
            return True
        now = time.monotonic()
        last = _log_last.get(key, -interval)
        if now - last < interval:
            return False
        _log_last[key] = now
        return True


def patch_log_noise() -> str:
    global _log_filter
    from ok.util.logger import Logger
    ok_logger = Logger.get_logger('ok').logger
    if _log_filter is not None and _log_filter in ok_logger.filters:
        return 'already'
    if _log_filter is None:
        _log_filter = _StreamLogFilter('sfw-moonlight-log-noise')
    ok_logger.addFilter(_log_filter)
    return 'installed'


def unpatch_log_noise() -> None:
    global _log_filter
    if _log_filter is None:
        return
    try:
        from ok.util.logger import Logger
        Logger.get_logger('ok').logger.removeFilter(_log_filter)
    except Exception:  # noqa: BLE001
        logger.debug('log noise unpatch failed', exc_info=True)
    _log_filter = None
    _log_last.clear()


def _working_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def moonlight_mode() -> bool:
    try:
        raw = (Path(__file__).resolve().parents[1] / 'configs' / 'Moonlight Streaming.json'
               ).read_text(encoding='utf-8-sig')
        data = json.loads(raw)
        return bool(data.get('启用 Moonlight 串流模式'))
    except (OSError, ValueError):
        return False


def _streaming_active() -> bool:
    """当前真正选中的是 moonlight 窗口吗? 点下拉即时生效, 不依赖开关/重启。"""
    try:
        from ok import og
        device_manager = getattr(og, 'device_manager', None)
        device = device_manager.get_preferred_device() if device_manager else None
        if _is_moonlight_device(device):
            return True
    except Exception:  # noqa: BLE001
        pass
    return moonlight_mode()


def _press_seconds(down_time):
    return max(float(down_time), MIN_PRESS_SECONDS) if _streaming_active() else float(down_time)


def _remember_key(controller, key):
    with _held_lock:
        _held_keys.append((controller, key))


def _forget_key(controller, key):
    with _held_lock:
        try:
            _held_keys.remove((controller, key))
        except ValueError:
            pass


def _remember_mouse(controller, button):
    with _held_lock:
        _held_mouse.append((controller, button))


def _forget_mouse(controller, button):
    with _held_lock:
        try:
            _held_mouse.remove((controller, button))
        except ValueError:
            pass


def release_all(reason: str) -> int:
    """释放全部被按住的键鼠；返回释放数量。看护线程与停止路径共用。"""
    released = 0
    with _held_lock:
        pending_keys, pending_mouse = _held_keys[:], _held_mouse[:]
        _held_keys.clear()
        _held_mouse.clear()
    for controller, key in pending_keys:
        try:
            controller.release(key)
            released += 1
        except Exception:  # noqa: BLE001
            logger.debug("release key failed", exc_info=True)
    for controller, button in pending_mouse:
        try:
            controller.release(button)
            released += 1
        except Exception:  # noqa: BLE001
            logger.debug("release mouse failed", exc_info=True)
    if released:
        logger.info("moonlight released %d held inputs (%s)", released, reason)
    return released


def _watch(exit_event) -> None:
    """看护线程：异常状态(截图断线/执行器暂停/退出)下释放全部按住的键鼠。"""
    from ok import og
    while not exit_event.is_set():
        time.sleep(WATCH_INTERVAL)
        try:
            _check_focus_sustained()
        except Exception:  # noqa: BLE001
            logger.debug("focus sustained check failed", exc_info=True)
        with _held_lock:
            held = len(_held_keys) + len(_held_mouse)
        if not held:
            continue
        broken = False
        reason = ""
        try:
            executor = getattr(og, 'executor', None)
            device_manager = getattr(og, 'device_manager', None)
            capture = getattr(device_manager, 'capture_method', None) if device_manager else None
            if executor is not None and exit_event.is_set():
                broken, reason = True, "exit"
            elif capture is not None and hasattr(capture, 'connected') and not capture.connected():
                broken, reason = True, "capture disconnected"
            elif executor is not None and getattr(executor, 'paused', False):
                broken, reason = True, "executor paused"
        except Exception:  # noqa: BLE001
            logger.debug("watch probe failed", exc_info=True)
        if broken:
            release_all(reason)


def _foreground_desc() -> str:
    """当前前台窗口 '标题 | 类名 | 进程'——回答"是谁抢走了前台"。"""
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return 'none'
        title = win32gui.GetWindowText(hwnd) or ''
        cls = win32gui.GetClassName(hwnd) or ''
        return f'{title!r} class={cls} exe={_window_exe_name(hwnd) or "?"} hwnd={hwnd}'
    except Exception:  # noqa: BLE001
        logger.debug('foreground desc failed', exc_info=True)
        return 'unknown'


class _FocusMonitor:
    """挂进 HwndWindow.visible_monitors: 串流窗每次前台/后台变化都由框架轮询线程回调。"""

    def __init__(self):
        self.hwnd_window = None

    def on_visible(self, visible):
        try:
            _on_stream_visible(bool(visible))
        except Exception:  # noqa: BLE001
            logger.debug('focus monitor failed', exc_info=True)


def _ensure_focus_monitor(hwnd_window) -> None:
    global _focus_monitor
    if hwnd_window is None:
        return
    if _focus_monitor is None:
        _focus_monitor = _FocusMonitor()
    _focus_monitor.hwnd_window = hwnd_window
    monitors = getattr(hwnd_window, 'visible_monitors', None)
    if isinstance(monitors, list) and not any(m is _focus_monitor for m in monitors):
        monitors.append(_focus_monitor)
        logger.info('moonlight focus monitor attached')


def _on_stream_visible(visible: bool) -> None:
    global _lost_since
    if not _streaming_active():
        return
    now = time.monotonic()
    if visible:
        with _focus_lock:
            _lost_since = None
        return
    who = _foreground_desc()
    window = float(_ml_setting('focus_loss_window_seconds', FOCUS_LOSS_WINDOW) or 0)
    limit = int(_ml_setting('focus_loss_limit', FOCUS_LOSS_LIMIT) or 0)
    with _focus_lock:
        _lost_since = now
        losses = [t for t in _focus_losses if window > 0 and now - t < window]
        losses.append(now)
        del _focus_losses[:]
        _focus_losses.extend(losses)
        count = len(losses)
        running = _run_since is not None
    # 没在跑任务时丢前台是正常的(人在用这台机器), 只记 info
    logger.log(logging.WARNING if running else logging.INFO,
               'moonlight lost foreground -> %s', who)
    if (not running or window <= 0 or limit <= 0 or count < limit
            or not _ml_enabled('pause_on_focus_loss', True)):
        return
    _pause_for_focus(f' {window:g} 秒内 {count} 次失去前台', 'focus_fight')


def _pause_for_focus(why: str, reason: str) -> bool:
    """暂停执行器 + 释放按住的键 + 弹提示。只能从框架轮询/看护线程调用(与上游
    hwnd_window 的 pos_invalid 暂停同一条路径)。"""
    from ok import og
    executor = getattr(og, 'executor', None)
    if executor is None or getattr(executor, 'paused', True):
        return False
    try:
        paused = executor.pause()
    except Exception:  # noqa: BLE001
        logger.debug('focus guard pause failed', exc_info=True)
        return False
    if not paused:
        return False
    release_all(reason)
    logger.warning('moonlight focus guard: executor paused (%s)', why)
    try:
        from ok.core.events import communicate
        communicate.notification.emit(
            f'串流窗口{why}，任务已暂停。Moonlight 只有在前台时才接收键鼠，'
            f'运行期间请不要操作本机其它窗口；准备好后点“继续”。',
            None, True, True, 'start', None, None)
    except Exception:  # noqa: BLE001
        logger.debug('focus guard notify failed', exc_info=True)
    return True


def _check_focus_sustained() -> None:
    """看护线程每 WATCH_INTERVAL 调一次: 运行中串流窗持续不在前台 -> 暂停。"""
    limit = float(_ml_setting('focus_lost_pause_seconds', FOCUS_LOST_PAUSE_SECONDS) or 0)
    if limit <= 0 or not _ml_enabled('pause_on_focus_loss', True):
        return
    monitor = _focus_monitor
    if monitor is None or monitor.hwnd_window is None:
        return
    hwnd_window = monitor.hwnd_window
    if getattr(hwnd_window, 'visible', True) or not _streaming_active():
        return
    with _focus_lock:
        run, lost = _run_since, _lost_since
    if run is None:
        return
    # 刚点"开始"时窗口本来就可能在后台: 从运行开始那一刻起算, 等它自己回到前台
    if lost is None or lost < run:
        lost = run
    if time.monotonic() - lost < limit:
        return
    _pause_for_focus(f'已 {limit:g} 秒不在前台', 'focus_lost')


def _on_executor_running() -> None:
    global _run_since, _lost_since
    if not _streaming_active():
        return
    with _focus_lock:
        _run_since = time.monotonic()
        _lost_since = None
        del _focus_losses[:]
    if _should_minimize_gui():
        _set_gui_minimized(True)


def _should_minimize_gui() -> bool:
    """默认不碰窗口; 兼容此前写进 stealth.json 的旧键名。"""
    value = _ml_setting('minimize_gui_while_running', None)
    if value is None:
        value = _ml_setting('hide_gui_while_running', False)
    return bool(value)


def _on_executor_paused() -> None:
    global _run_since
    with _focus_lock:
        _run_since = None
        del _focus_losses[:]
    _set_gui_minimized(False)


def _main_windows():
    from PySide6.QtWidgets import QApplication
    found = []
    for widget in QApplication.topLevelWidgets():
        try:
            if not widget.isVisible() or widget.isMinimized():
                continue
            if any(base.__name__ == 'MainWindow' for base in type(widget).__mro__):
                found.append(widget)
        except Exception:  # noqa: BLE001
            continue
    return found


def _gui_apply_minimized(minimized: bool) -> None:
    """只能在 GUI 线程执行(经 _GuiBridge 信号排队过来)。

    只做最小化到任务栏, 不 hide()/不进托盘: F9 启动任务时窗口不会"消失",
    用户随时能从任务栏点回来, 也不需要托盘图标才能找回。
    """
    global _gui_minimized_by_us
    if minimized:
        if _gui_minimized_by_us:
            return
        targets = _main_windows()
        if not targets:
            return
        for widget in targets:
            widget.showMinimized()
        globals()['_gui_minimized_windows'] = targets
        _gui_minimized_by_us = True
        logger.info('moonlight: main window minimized while running (%d)', len(targets))
    else:
        if not _gui_minimized_by_us:
            return
        _gui_minimized_by_us = False
        for widget in globals().get('_gui_minimized_windows', []):
            try:
                # 不 activateWindow(): 恢复时不要把 Moonlight 的前台抢走
                widget.showNormal()
            except Exception:  # noqa: BLE001
                logger.debug('gui restore failed', exc_info=True)
        logger.info('moonlight: main window restored')


def _ensure_gui_bridge():
    """一个住在 GUI 线程的 QObject: 池线程发信号 -> 槽在 GUI 线程执行。"""
    global _gui_bridge
    if _gui_bridge is not None:
        return _gui_bridge
    from PySide6.QtCore import QCoreApplication, QObject, Signal
    app = QCoreApplication.instance()
    if app is None:
        return None

    class _GuiBridge(QObject):
        set_minimized = Signal(bool)

        def apply(self, minimized: bool):
            try:
                _gui_apply_minimized(minimized)
            except Exception:  # noqa: BLE001
                logger.debug('gui toggle failed', exc_info=True)

    bridge = _GuiBridge()
    if bridge.thread() is not app.thread():
        bridge.moveToThread(app.thread())
    bridge.set_minimized.connect(bridge.apply)
    _gui_bridge = bridge
    return bridge


def _set_gui_minimized(minimized: bool) -> None:
    try:
        bridge = _ensure_gui_bridge()
        if bridge is not None:
            bridge.set_minimized.emit(bool(minimized))
    except Exception:  # noqa: BLE001
        logger.debug('gui bridge failed', exc_info=True)


def _patch_executor_hooks() -> str:
    """TaskExecutor.start/pause/stop 包装: 运行->重置前台统计(可选最小化); 暂停/停止->恢复。"""
    from ok.task.TaskExecutor import TaskExecutor
    if getattr(TaskExecutor.start, '_sfw_ml_exec', False):
        return 'already'
    original_start, original_pause = TaskExecutor.start, TaskExecutor.pause
    original_stop = TaskExecutor.stop
    original_finish = TaskExecutor._finish_task

    def on_task_done(task=None):
        # 一次性任务正常跑完没有 pause()/stop(), 不还原的话主窗会一直藏着。
        try:
            _on_executor_paused()
        except Exception:  # noqa: BLE001
            logger.debug('task_done hook failed', exc_info=True)

    global _task_done_connected, _task_done_slot
    _task_done_slot = on_task_done
    if not _task_done_connected:
        try:
            from ok.core.events import communicate
            communicate.task_done.connect(on_task_done)
            _task_done_connected = True
        except Exception:  # noqa: BLE001
            logger.debug('task_done connect failed', exc_info=True)

    def start_guarded(self):
        result = original_start(self)
        try:
            _on_executor_running()
        except Exception:  # noqa: BLE001
            logger.debug('executor running hook failed', exc_info=True)
        return result

    def pause_guarded(self, task=None):
        result = original_pause(self, task)
        if result:
            try:
                _on_executor_paused()
            except Exception:  # noqa: BLE001
                logger.debug('executor paused hook failed', exc_info=True)
        return result

    def finish_guarded(self, task, is_trigger_task):
        result = original_finish(self, task, is_trigger_task)
        # 异常 / TaskDisabledException 路径不走 task_done, 但都会过 _finish_task
        if not is_trigger_task and getattr(self, 'current_task', None) is None:
            try:
                _on_executor_paused()
            except Exception:  # noqa: BLE001
                logger.debug('finish_task hook failed', exc_info=True)
        return result

    def stop_guarded(self):
        # 上游 stop() 不经过 pause(): 不钩它会让可选最小化一直不恢复,
        # 且 _gui_minimized_by_us 卡在 True, 下次"开始"再也不会最小化。
        result = original_stop(self)
        try:
            _on_executor_paused()
        except Exception:  # noqa: BLE001
            logger.debug('executor stopped hook failed', exc_info=True)
        return result

    start_guarded._sfw_ml_exec = True
    start_guarded._sfw_original = original_start
    pause_guarded._sfw_ml_exec = True
    pause_guarded._sfw_original = original_pause
    finish_guarded._sfw_ml_exec = True
    finish_guarded._sfw_original = original_finish
    stop_guarded._sfw_ml_exec = True
    stop_guarded._sfw_original = original_stop
    TaskExecutor.start = start_guarded
    TaskExecutor.pause = pause_guarded
    TaskExecutor.stop = stop_guarded
    TaskExecutor._finish_task = finish_guarded
    return 'installed'


def _unpatch_executor_hooks() -> None:
    global _task_done_connected, _task_done_slot
    from ok.task.TaskExecutor import TaskExecutor
    for name in ('start', 'pause', 'stop', '_finish_task'):
        current = getattr(TaskExecutor, name, None)
        if getattr(current, '_sfw_ml_exec', False):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                setattr(TaskExecutor, name, restore)
    if _task_done_connected and _task_done_slot is not None:
        try:
            from ok.core.events import communicate
            communicate.task_done.disconnect(_task_done_slot)
        except Exception:  # noqa: BLE001
            logger.debug('task_done disconnect failed', exc_info=True)
    _task_done_connected = False
    _task_done_slot = None


def _trace_writer(queue) -> None:
    import cv2
    while True:
        item = queue.get()
        if item is None:
            return
        try:
            frame, stamp, key, after_sleep, sent = item
            folder = _working_dir() / 'screenshots' / 'keytrace'
            folder.mkdir(parents=True, exist_ok=True)
            name = f'{stamp}_{key}_after{after_sleep:g}s{"" if sent else "_NOT_SENT"}.png'
            ok, buf = cv2.imencode('.png', frame)
            if ok:
                buf.tofile(str(folder / name))
            with open(folder / 'index.txt', 'a', encoding='utf-8') as handle:
                handle.write(f'{stamp}\tkey={key}\tafter_sleep={after_sleep:g}\tsent={sent}\t{name}\n')
            files = sorted(folder.glob('*.png'))
            for old in files[:-KEY_TRACE_KEEP]:
                try:
                    old.unlink()
                except OSError:
                    pass
        except Exception:  # noqa: BLE001
            logger.debug('key trace write failed', exc_info=True)


def _trace_key(task, key, after_sleep, sent) -> None:
    """发完按键后存一帧(执行器线程取最新帧, 写盘交给后台线程)。
    文件名带 after_sleep: after_sleep>0 的帧能看到按键之后画面变没变(开地图/开背包)。"""
    global _key_trace_last, _key_trace_queue
    if not _streaming_active() or not _ml_enabled('key_trace', False):
        return
    now = time.monotonic()
    if now - _key_trace_last < KEY_TRACE_MIN_INTERVAL:
        return
    _key_trace_last = now
    frame = getattr(getattr(task, 'executor', None), '_frame', None)
    if frame is None or not getattr(frame, 'size', 0):
        return
    after_sleep = float(after_sleep or 0)
    if _key_trace_queue is None:
        import queue
        _key_trace_queue = queue.Queue()
        threading.Thread(target=_trace_writer, args=(_key_trace_queue,),
                         name='sfw-moonlight-keytrace', daemon=True).start()
    safe_key = re.sub(r'[^A-Za-z0-9_.+-]', '_', str(key))[:24] or 'key'
    stamp = time.strftime('%Y-%m-%d_%H-%M-%S') + f'-{int(time.time() * 1000) % 1000:03d}'
    logger.info('key_trace key=%s after_sleep=%s sent=%s', key, after_sleep, bool(sent))
    _key_trace_queue.put((frame.copy(), stamp, safe_key, after_sleep, bool(sent)))


def _patch_key_trace() -> str:
    """任务层 ExecutorOperation.send_key 包装: 串流 + moonlight.key_trace 开启时存帧。"""
    from ok.task.task import ExecutorOperation
    original = ExecutorOperation.send_key
    if getattr(original, '_sfw_ml_trace', False):
        return 'already'

    def send_key_traced(self, key, down_time=0.02, interval=-1, after_sleep=0):
        sent = original(self, key, down_time, interval, after_sleep)
        try:
            _trace_key(self, key, after_sleep, sent)
        except Exception:  # noqa: BLE001
            logger.debug('key trace failed', exc_info=True)
        return sent

    send_key_traced._sfw_ml_trace = True
    send_key_traced._sfw_original = original
    ExecutorOperation.send_key = send_key_traced
    return 'installed'


def unpatch_moonlight_stream() -> None:
    global _focus_monitor, _gui_bridge
    _unpatch_executor_hooks()
    unpatch_log_noise()
    try:
        from ok.task.task import ExecutorOperation
        current = ExecutorOperation.send_key
        if getattr(current, '_sfw_ml_trace', False):
            ExecutorOperation.send_key = current._sfw_original
    except Exception:  # noqa: BLE001
        logger.debug('unpatch key trace failed', exc_info=True)
    monitor = _focus_monitor
    if monitor is not None and monitor.hwnd_window is not None:
        try:
            monitor.hwnd_window.visible_monitors.remove(monitor)
        except Exception:  # noqa: BLE001
            pass
    _focus_monitor = None
    if _gui_minimized_by_us:
        _set_gui_minimized(False)


def patch_start_gate() -> str:
    """串流模式: F9/启动鸣潮 不再被'程序启动后自动启动游戏'总开关拦死。

    框架 _do_start 的闸门(ok/core/start_controller.py): 总开关关 + 设备未
    connected → 直接弹'游戏未运行，请先手动启动游戏'并拒绝。串流形态下这是
    错的——用户可以手动串流好后直接 F9 捕获串流窗口(维护者 2026-12-18 确认的
    工作流)。此补丁让串流模式始终允许走 start_device: 串流窗口在 → 直接捕获;
    不在 → 拉起 moonlight(主机地址留空则只开应用, 由用户手动连接)。
    """
    from ok.core.start_controller import StartController
    original = StartController._may_launch_game
    if getattr(original, "_sfw_moonlight_gate", False):
        return "already"

    def may_launch_game(self):
        if moonlight_mode():
            return True
        return original(self)

    may_launch_game._sfw_moonlight_gate = True
    may_launch_game._sfw_moonlight_gate_original = original
    StartController._may_launch_game = may_launch_game
    logger.info("moonlight start gate patched: F9 always allowed in streaming mode")
    return "gate-patched"


def unpatch_start_gate() -> None:
    from ok.core.start_controller import StartController
    current = StartController._may_launch_game
    restore = getattr(current, "_sfw_moonlight_gate_original", None)
    if restore is not None:
        StartController._may_launch_game = restore


def _window_exe_name(hwnd):
    """窗口所属进程的可执行文件名；用 kernel32 直查，不依赖 psutil。

    psutil.Process(pid).name()/exe() 对高权限进程会抛 AccessDenied——框架枚举
    丢窗口就是这么来的。QueryFullProcessImageNameW + LIMITED_INFORMATION 句柄
    在低权限下也能拿到进程路径，这是"仿照 okwwgb 按 exe 认鸣潮窗口"的等价做法。
    """
    try:
        import ctypes
        import win32process
        _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
        if not pid:
            return ''
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            return ''
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            size = ctypes.c_ulong(len(buffer))
            if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                return Path(buffer.value).name
        finally:
            kernel32.CloseHandle(handle)
    except Exception:  # noqa: BLE001
        logger.debug('query window exe failed hwnd=%s', hwnd, exc_info=True)
    return ''


def _is_moonlight_exe(name):
    # 维护者 2026-12-18 换社区版 Moonlight V+ 后下拉认不出窗口: 进程名不再是
    # moonlight-qt.exe/Moonlight.exe 二选一。改成"名字含 moonlight 即认", 覆盖
    # 任意第三方壳(Moonlight V+ / moonlight-plus / 便携改名等); 标题兜底照旧。
    return 'moonlight' in str(name or '').casefold()


def _is_moonlight_device(device):
    if not device or device.get('device') != 'windows':
        return False
    imei = str(device.get('imei') or '')
    return (imei == MOONLIGHT_DEVICE_ID or imei.startswith('pc_ml_')
            or _window_is_moonlight(device.get('real_hwnd') or 0))


def _enumerate_moonlight_windows():
    """直接 EnumWindows 收集 Moonlight 窗口——按 exe 认，标题只做兜底。

    1) 主判据: 窗口进程 = moonlight-qt.exe(安装版) 或 Moonlight.exe(便携版)。
       维护者明确说过别人的机器不叫 "DESKTOP-xxx - Moonlight"，标题不能当唯一依据。
    2) 兜底: 标题含 moonlight（老版本/特殊壳），仍不经过 psutil。
    win32_window.find_all_visible_windows 在 psutil 抛 AccessDenied 时直接丢弃
    窗口（win32_window.py:479-480）——本函数只依赖 user32/kernel32，与目标进程
    的 psutil 权限无关。
    """
    import win32gui
    import win32con
    found = []

    def _cb(hwnd, _extra):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            if win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) & 0x00000080:
                return True  # WS_EX_TOOLWINDOW
            title = win32gui.GetWindowText(hwnd) or ''
        except Exception:  # noqa: BLE001
            return True
        if _is_moonlight_exe(_window_exe_name(hwnd)) or 'moonlight' in title.lower():
            found.append((hwnd, title))
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:  # noqa: BLE001
        logger.debug("moonlight enum windows failed", exc_info=True)
    return found


def _window_is_moonlight(hwnd):
    """窗口是否 moonlight 客户端: exe 名优先(标题无关), 标题兜底。"""
    if not hwnd:
        return False
    try:
        if _is_moonlight_exe(_window_exe_name(hwnd)):
            return True
        import win32gui
        return 'moonlight' in (win32gui.GetWindowText(hwnd) or '').lower()
    except Exception:  # noqa: BLE001
        return False


def _moonlight_bounds(hwnd, fallback=None):
    """取 moonlight 窗口边界; 最小化时 get_window_bounds 返回 0x0@-32000, 不能丢窗口。

    维护者 VM 实测(串流诊断结果.txt): 真串流窗 hwnd=656732 类=SDL_app 可见=True,
    但最小化状态下 DWM 边界 0x0 @(-32000,-32000)。原来的 `width<=10: continue`
    会把真串流窗当无效窗口丢掉, 下拉就永远显示"未运行"。
    依次尝试: DWM 边界 -> GetWindowRect -> 同进程可见 moonlight 窗的边界 ->
    调用方给的兜底(配置分辨率)。返回 (x, y, width, height, minimized)。
    """
    import win32gui
    from ok.util import win32_window
    try:
        x, y, _l, _t, width, height, _m = win32_window.get_window_bounds(hwnd)
        if width > 10 and height > 10:
            return x, y, width, height, False
    except Exception:  # noqa: BLE001
        pass
    # 最小化: GetWindowRect 仍给真实尺寸(被 -32000 偏移), 取宽高即可
    try:
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width, height = right - left, bottom - top
        if width > 10 and height > 10:
            return left, top, width, height, True
    except Exception:  # noqa: BLE001
        pass
    # 同进程另一个 moonlight 窗(如隐藏的 Qt 主窗/其他 SDL 窗)的边界
    try:
        import win32process
        _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
        for other_hwnd, _title in _enumerate_moonlight_windows():
            if other_hwnd == hwnd:
                continue
            _tid2, pid2 = win32process.GetWindowThreadProcessId(other_hwnd)
            if pid2 != pid:
                continue
            ox, oy, _ol, _ot, ow, oh, _om = win32_window.get_window_bounds(other_hwnd)
            if ow > 10 and oh > 10:
                return ox, oy, ow, oh, True
    except Exception:  # noqa: BLE001
        pass
    if fallback and fallback[0] > 10 and fallback[1] > 10:
        return 0, 0, fallback[0], fallback[1], True
    return 0, 0, 0, 0, True


def _is_stream_window(hwnd):
    """是不是"正在显示串流画面"的窗口: SDL_app 类, 或标题以 " - Moonlight" 结尾。"""
    if not hwnd:
        return False
    try:
        import win32gui
        if win32gui.GetClassName(hwnd) == _STREAM_WINDOW_CLASS:
            return True
        title = (win32gui.GetWindowText(hwnd) or '').strip().lower()
        return title.endswith(' - moonlight')
    except Exception:  # noqa: BLE001
        return False


def _best_moonlight_window(fallback=None):
    """挑"真正在显示串流画面"的窗口; 返回 (hwnd, title, x, y, width, height), 没有则 None。

    只认串流窗(SDL_app / 标题 "<主机> - Moonlight")。社区版 V+ 的 Qt 主界面/设置窗虽然
    也叫 Moonlight, 但截它拿不到游戏画面——VM 实测: 串流没开时它被当成串流窗, F9 一按
    就被当成"分辨率不对的游戏窗"强制拉成 1920x1080, 屏幕上多出一个全黑的大窗口。
    同为串流窗时: 非最小化 > 最小化, 面积大 > 小。
    """
    best = None
    for hwnd, title in _enumerate_moonlight_windows():
        if not _is_stream_window(hwnd):
            continue
        x, y, width, height, minimized = _moonlight_bounds(hwnd, fallback)
        if width <= 10 or height <= 10:
            continue
        rank = (0 if minimized else 1, width * height)
        if best is None or rank > best[0]:
            best = (rank, hwnd, title, x, y, width, height)
    return best[1:] if best is not None else None


def _moonlight_host() -> str:
    """配置里的 Sunshine 主机地址; 留空表示 Moonlight 只能由用户手动连接。"""
    try:
        from config import _moonlight_config
        return str(_moonlight_config().get('Sunshine 主机地址') or '').strip()
    except Exception:  # noqa: BLE001
        return ''


def _preferred_is_moonlight() -> bool:
    """用户在下拉里选的是不是 moonlight 项(读持久化的首选设备, 不依赖窗口是否已认出)。"""
    try:
        from ok import og
        dm = getattr(og, 'device_manager', None)
        if dm is None:
            return False
        if dm.config.get('preferred') == MOONLIGHT_DEVICE_ID:
            return True
        return _is_moonlight_device(dm.get_preferred_device())
    except Exception:  # noqa: BLE001
        return False


def _sync_selected_hwnd(hwnd) -> None:
    """把过期的 selected_hwnd 改指到当前串流窗, 让后续链路(首选设备/截图)一致。"""
    try:
        from ok import og
        dm = og.device_manager
        if dm.config.get('selected_hwnd') != hwnd:
            dm.config['selected_hwnd'] = hwnd
            dm.config.save_file()
            logger.info('moonlight selected_hwnd refreshed -> %s', hwnd)
    except Exception:  # noqa: BLE001
        logger.debug('sync selected_hwnd failed', exc_info=True)


def patch_dm_find_hwnd():
    """在 ok.util.window.find_hwnd 的【定义处】统一包装(任何模式安装)。

    血的教训(维护者 2026-12-18 实测): find_hwnd 定义在 ok.util.window,
    DeviceManager 与 hwnd_window 都是 `from ok.util.window import find_hwnd`
    的模块级引用。上一版只换掉 DeviceManager.find_hwnd 这个名字, 截图真正
    调用的 hwnd_window.find_hwnd 完全没被拦住——下拉点了 moonlight 仍截鸣潮。
    这里换定义处 + 重绑所有已导入模块的引用, 两条链路都覆盖。

    ①选中即权威: selected_hwnd 是 moonlight 窗口时直接返回——框架 select_hwnd
      的本意是"用户点谁截谁", 但原实现只在通过 exe 白名单的候选里找 selected,
      普通模式(白名单=游戏 exe)下点 moonlight 窗口被直接排除, 切换失灵。
      游戏窗口的选择不走此快捷通道(游戏登录依赖 overlay 子窗口检测), 零变化。
    ②标题兜底: 串流模式下原匹配落空时按 exe/标题找(枚举层丢窗口时)。"""
    import sys
    import ok.util.window as window_util
    original = window_util.find_hwnd
    if getattr(original, '_sfw_dm_wrapper', False):
        return 'already'

    def find_hwnd_wrapper(title, exe_names, frame_width, frame_height, player_id=-1,
                          class_name=None, selected_hwnd=0, top_hwnd_class=None, last_hwnd=0):
        if selected_hwnd and _is_stream_window(selected_hwnd):
            try:
                import win32gui
                if win32gui.IsWindow(selected_hwnd):
                    # _screen_x/_screen_y 是【屏幕绝对坐标】, 绝不能塞进 find_hwnd
                    # 返回元组的 real_x_offset/real_y_offset 位: 那两位在框架里是
                    # 【窗口 DC 内的裁剪偏移】(原版由 enum_child_windows 算, 通常 0)。
                    # 维护者 VM 实测: 塞屏幕坐标后 BitBlt_RenderFull 从窗口 DC 的
                    # (screen_x, screen_y) 处裁剪, 画面歪斜并混入别的窗口 UI。
                    # 串流窗客户区即完整画面, 无子窗口裁剪 -> offset 固定 (0, 0)。
                    _screen_x, _screen_y, width, height, minimized = _moonlight_bounds(selected_hwnd)
                    if width > 10 and height > 10:
                        title_text = win32gui.GetWindowText(selected_hwnd)
                        full_path = ''
                        try:
                            import psutil
                            import win32process
                            _tid, pid = win32process.GetWindowThreadProcessId(selected_hwnd)
                            full_path = psutil.Process(pid).exe()
                        except Exception:  # noqa: BLE001
                            pass
                        logger.info('selected_hwnd authoritative: hwnd=%s title=%r %dx%d minimized=%s screen=(%s,%s)',
                                    selected_hwnd, title_text, width, height, minimized, _screen_x, _screen_y)
                        return (title_text, selected_hwnd, full_path, 0, 0, width, height, [])
            except Exception:  # noqa: BLE001
                logger.debug('authoritative selected failed', exc_info=True)
        # ②首选设备就是 moonlight 项: 不看 selected_hwnd 直接连当前串流窗。
        #    VM 实测的死结: selected_hwnd 跨次保存在 devices.json 里, 但 Moonlight 每次重启
        #    窗口句柄都会变(换机器/复制整个目录过来更是必错); 首选设备已经是 pc_moonlight
        #    时, 再点一次下拉项也不会触发 select_hwnd(preferred 没变化), 于是 HwndWindow
        #    的 hwnd 永远是 0——下拉里看得到 Moonlight, 截图却一直是 None。
        if _preferred_is_moonlight():
            found = _best_moonlight_window()
            if found is not None:
                found_hwnd, wtitle, _fx, _fy, width, height = found
                _sync_selected_hwnd(found_hwnd)
                logger.info('moonlight preferred: attach hwnd=%s title=%r %dx%d (offset 0,0)',
                            found_hwnd, wtitle, width, height)
                return (wtitle, found_hwnd, '', 0, 0, width, height, [])
        result = original(title, exe_names, frame_width, frame_height, player_id,
                          class_name, selected_hwnd, top_hwnd_class, last_hwnd)
        if not result[1] and moonlight_mode() and exe_names and \
                any('moonlight' in str(e).lower() for e in exe_names):
            try:
                best = None
                for hwnd, wtitle in _enumerate_moonlight_windows():
                    _screen_x, _screen_y, width, height, minimized = _moonlight_bounds(hwnd)
                    if width <= 10 or height <= 10:
                        continue
                    rank = (0 if minimized else 1, width * height)
                    if best is None or rank > best[0]:
                        best = (rank, hwnd, wtitle, width, height)
                if best is not None:
                    _rank, hwnd, wtitle, width, height = best
                    logger.info('moonlight title fallback matched hwnd=%s title=%r %dx%d (offset forced 0,0)',
                                hwnd, wtitle, width, height)
                    return (wtitle, hwnd, '', 0, 0, width, height, [])
                logger.warning('moonlight title fallback: no visible window titled *Moonlight*')
            except Exception:  # noqa: BLE001
                logger.debug('moonlight title fallback failed', exc_info=True)
        return result

    find_hwnd_wrapper._sfw_dm_wrapper = True
    find_hwnd_wrapper._sfw_original = original
    window_util.find_hwnd = find_hwnd_wrapper
    rebound = []
    for module_name, module in list(sys.modules.items()):
        if module is None or module is window_util:
            continue
        if getattr(module, 'find_hwnd', None) is original:
            module.find_hwnd = find_hwnd_wrapper
            rebound.append(module_name)
    logger.info('find_hwnd wrapper at definition + rebound: %s', ','.join(rebound))
    return 'installed'


def unpatch_dm_find_hwnd():
    import sys
    import ok.util.window as window_util
    current = getattr(window_util, 'find_hwnd', None)
    restore = getattr(current, '_sfw_original', None)
    if restore is None or not getattr(current, '_sfw_dm_wrapper', False):
        return
    window_util.find_hwnd = restore
    for module in list(sys.modules.values()):
        if module is None or module is window_util:
            continue
        if getattr(module, 'find_hwnd', None) is current:
            module.find_hwnd = restore


def patch_live_window_switch():
    """游戏窗口下拉零重启切换 moonlight(任何模式安装):
    ①设备清单合并: 框架 _replace_pc_devices 只放行 exe 白名单内的窗口, 普通模式
      下拉里根本看不到 moonlight(维护者截图实录)——把 moonlight 窗口合并进清单;
    ②交互钳制: 选中 moonlight 窗口时交互强制 Pynput(PostMessage 类打不到主机)。"""
    import ok.device.DeviceManager as dm

    original_replace = dm.DeviceManager._replace_pc_devices
    if getattr(original_replace, '_sfw_ml_merge', False):
        return 'already'

    def replace_and_merge(self, pc_devices):
        original_replace(self, pc_devices)
        try:
            # 维护者截图: Moonlight 没开时下拉里"啥都没有"。和上游"游戏窗口"一样,
            # moonlight 项必须始终在下拉里——先找运行中窗口(最大那个), 没开就放一个
            # 未连接的固定项, 点选后窗口出现会自动接上。
            fallback_size = None
            try:
                from config import config as _app_config
                _res = (_app_config.get('window_size') or {}).get('resize_to') or []
                if _res:
                    fallback_size = tuple(_res[0])
            except Exception:  # noqa: BLE001
                pass
            # 同样尺寸优先取真正显示串流的那个(SDL_app); 串流窗只有在没有更合适的
            # 候选时才让位, 否则会选中 V+ 外壳的 Qt 主窗。排序规则见 _best_moonlight_window。
            best = _best_moonlight_window(fallback_size)

            # 旧身份 pc_<hwnd>/pc_ml_<hwnd> 归一到固定 pc_moonlight, 首选不跳变
            for key, device in list(self.device_dict.items()):
                if key == MOONLIGHT_DEVICE_ID or not key.startswith('pc_'):
                    continue
                if not (key.startswith('pc_ml_')
                        or _window_is_moonlight(device.get('real_hwnd') or 0)):
                    continue
                if self.config.get('preferred') == key:
                    self.config['preferred'] = MOONLIGHT_DEVICE_ID
                del self.device_dict[key]

            # 选中 moonlight 后, update_pc_device 走"选中即权威"只生成 moonlight 设备,
            # 游戏窗口会从下拉里消失——用户再也切不回去。用【原始】find_hwnd
            # (selected_hwnd=0, 不递归)按游戏 exe 把游戏窗口补回清单, 两项常驻。
            selected = self.config.get('selected_hwnd') or 0
            if _is_moonlight_device(self.get_preferred_device()) or (
                    selected and _window_is_moonlight(selected)):
                import ok.util.window as window_util
                original_find = getattr(window_util.find_hwnd, '_sfw_original', None) or window_util.find_hwnd
                win_cfg = self.windows_capture_config or {}
                exe_names = win_cfg.get('exe') or self.config.get('selected_exe')
                if isinstance(exe_names, str):
                    exe_names = [exe_names]
                try:
                    name, game_hwnd, full_path, x, y, width, height, _hwnds = original_find(
                        win_cfg.get('title'), exe_names, 0, 0, player_id=-1,
                        class_name=win_cfg.get('hwnd_class'), selected_hwnd=0,
                        top_hwnd_class=win_cfg.get('top_hwnd_class'))
                    if game_hwnd and game_hwnd != selected:
                        key = f'pc_{game_hwnd}'
                        self.device_dict[key] = {
                            'address': '', 'imei': key, 'device': 'windows',
                            'model': '', 'nick': name or (exe_names[0] if exe_names else 'PC'),
                            'width': width, 'height': height, 'hwnd': name or 'PC',
                            'capture': 'windows', 'connected': True,
                            'full_path': full_path or '', 'real_hwnd': game_hwnd,
                            'exe': exe_names,
                            'resolution': f'{width}x{height}' if width and height else '',
                        }
                        logger.info('game window kept in dropdown while moonlight selected: %s', key)
                    elif not game_hwnd:
                        # 游戏没开时也要留一个断开的游戏项(和上游未启动时一样), 否则
                        # 用户点了 moonlight 后连切回游戏的入口都没有。
                        self.device_dict['pc'] = {
                            'address': '', 'imei': 'pc', 'device': 'windows',
                            'model': '', 'nick': exe_names[0] if exe_names else 'PC',
                            'width': 0, 'height': 0, 'capture': 'windows',
                            'connected': False, 'real_hwnd': 0,
                            'full_path': self.config.get('pc_full_path') or '',
                            'exe': exe_names, 'resolution': '',
                        }
                except Exception:  # noqa: BLE001
                    logger.debug('keep game window failed', exc_info=True)

            exe_names = ['moonlight-qt.exe', 'Moonlight.exe']
            if best is not None:
                hwnd, wtitle, x, y, width, height = best
                label = wtitle if 'moonlight' in wtitle.lower() else f'Moonlight · {wtitle}'
                entry = {
                    'address': '', 'imei': MOONLIGHT_DEVICE_ID, 'device': 'windows',
                    'model': '', 'nick': label, 'width': width, 'height': height,
                    'hwnd': label, 'capture': 'windows', 'connected': True,
                    'full_path': '', 'real_hwnd': hwnd, 'exe': exe_names,
                    'resolution': f'{width}x{height}',
                }
                # "先点 moonlight、后开串流"也成立: 窗口一出现自动接上, 不用再点一次。
                # selected_hwnd 只在它仍是活着的 moonlight 窗口时才算有效——devices.json 里
                # 跨次保存的旧句柄(Moonlight 重启后就变了)必须重新绑定。
                selected_now = self.config.get('selected_hwnd') or 0
                if (self.config.get('preferred') == MOONLIGHT_DEVICE_ID
                        and not _window_is_moonlight(selected_now)):
                    self.select_hwnd(exe_names, hwnd)
                    self.start()
                    logger.info('moonlight window appeared, auto attached hwnd=%s', hwnd)
            else:
                try:
                    from config import _find_moonlight_exe
                    moonlight_path = _find_moonlight_exe() or ''
                except Exception:  # noqa: BLE001
                    moonlight_path = ''
                entry = {
                    'address': '', 'imei': MOONLIGHT_DEVICE_ID, 'device': 'windows',
                    'model': '', 'nick': 'Moonlight（未运行）', 'width': 0, 'height': 0,
                    'hwnd': 'Moonlight', 'capture': 'windows', 'connected': False,
                    'full_path': moonlight_path, 'real_hwnd': 0, 'exe': exe_names,
                    'resolution': '',
                }
            self.device_dict[MOONLIGHT_DEVICE_ID] = entry
            logger.info('moonlight dropdown entry ready: %s connected=%s hwnd=%s',
                        entry['nick'], entry['connected'], entry['real_hwnd'])
        except Exception:  # noqa: BLE001
            logger.debug('moonlight device merge skipped', exc_info=True)

    replace_and_merge._sfw_ml_merge = True
    replace_and_merge._sfw_original = original_replace
    dm.DeviceManager._replace_pc_devices = replace_and_merge

    original_gpi = dm.DeviceManager.get_preferred_interaction

    def _moonlight_needs_pynput(self) -> bool:
        """串流窗默认必须用 Pynput(前台真实键鼠)。

        PostMessage 类只往 Moonlight 窗口投递消息: 按键也许能到主机, 但战斗转视角靠的是
        相对鼠标, Moonlight 用 Raw Input(WM_INPUT) 读取, 投递消息伪造不出来——表现就是
        "角色会动, 但动不动就愣住"。VM 实测(2026-12-19)交互方式被存成 StealthPostMessage
        时正是这个现象。确实想自己试 PostMessage 的, 在 stealth.json 里写
        moonlight.allow_postmessage=true。
        """
        try:
            from stealthfw import setting
            if setting('moonlight.allow_postmessage', False):
                return False
            return (setting('moonlight.force_pynput', True)
                    and _is_moonlight_device(self.get_preferred_device()))
        except Exception:  # noqa: BLE001
            logger.debug('interaction clamp check failed', exc_info=True)
            return False

    def gpi_with_clamp(self):
        if _moonlight_needs_pynput(self):
            return 'Pynput'
        return original_gpi(self)

    gpi_with_clamp._sfw_ml_clamp = True
    gpi_with_clamp._sfw_original = original_gpi
    dm.DeviceManager.get_preferred_interaction = gpi_with_clamp

    # 点下拉的那一瞬间就把真实交互切到 Pynput。上一版只改了
    # get_preferred_interaction 的【显示值】, 真正发给串流窗口的
    # win_interaction_class 仍是 PostMessage——用户点了 moonlight 照样打不到主机。
    original_spd = dm.DeviceManager.set_preferred_device

    def spd_with_clamp(self, imei=None, index=-1):
        result = original_spd(self, imei, index)
        try:
            is_moonlight = _is_moonlight_device(self.get_preferred_device())
            if is_moonlight and not (self.get_preferred_device() or {}).get('real_hwnd'):
                # 点了"未运行"的 moonlight 项: 清掉上一次选中的游戏 hwnd, 否则
                # 它会被当成权威继续截游戏; 也让"后开串流自动接上"的条件成立。
                if self.config.get('selected_hwnd'):
                    self.config['selected_hwnd'] = 0
                    self.config.save_file()
            if is_moonlight:
                # 串流窗默认用 BitBlt_RenderFull(屏幕像素复制)。VM 实测(2026-12-19):
                # 截图方式被存成 WGC 后, 虚拟机(VMware SVGA, 无真实显卡)上 WGC 启动
                # 报"参数错误"/随后 no frame available, 战斗拿不到画面就停住。
                # 确认自己机器上 WGC 可用的, 在 stealth.json 写 moonlight.prefer_wgc=true。
                try:
                    from stealthfw import setting
                    prefer_wgc = bool(setting('moonlight.prefer_wgc', False))
                except Exception:  # noqa: BLE001
                    prefer_wgc = False
                wanted = None if prefer_wgc else 'BitBlt_RenderFull'
                if wanted and self._active_capture() != wanted:
                    self._sfw_ml_prev_capture = self._active_capture() or 'windows'
                    self.set_capture(wanted)
                    logger.info('moonlight picked: capture -> %s (saved %s)',
                                wanted, self._sfw_ml_prev_capture)
                if _moonlight_needs_pynput(self) and self._active_interaction() != 'Pynput':
                    self._sfw_ml_prev_interaction = self._active_interaction() or 'PostMessage'
                    self.set_interaction('Pynput')
                    logger.info('moonlight picked: interaction -> Pynput (saved %s)',
                                self._sfw_ml_prev_interaction)
            else:
                previous_capture = getattr(self, '_sfw_ml_prev_capture', None)
                if previous_capture is not None:
                    self._sfw_ml_prev_capture = None
                    if self._active_capture() == 'BitBlt_RenderFull':
                        self.set_capture(previous_capture)
                        logger.info('game window picked: capture restored -> %s', previous_capture)
                previous = getattr(self, '_sfw_ml_prev_interaction', None)
                if previous is not None:
                    self._sfw_ml_prev_interaction = None
                    if self._active_interaction() == 'Pynput':
                        self.set_interaction(previous)
                        logger.info('game window picked: interaction restored -> %s', previous)
        except Exception:  # noqa: BLE001
            logger.debug('interaction switch on device pick failed', exc_info=True)
        return result

    spd_with_clamp._sfw_ml_spd = True
    spd_with_clamp._sfw_original = original_spd
    dm.DeviceManager.set_preferred_device = spd_with_clamp

    # 串流窗调分辨率: 优先串流原生尺寸(默认 1080p)。上游 try_resize_to 按
    # [2560x1440, 1920x1080, 1600x900, 1280x720] 顺序取第一个放得下屏幕的——虚拟机屏幕
    # 是 2K 时会把 1080p 串流窗拉到 2560x1440(放大插值, 模板/OCR 全糊)。串流窗不存在
    # "游戏渲染分辨率"的概念, 窗口客户区 == 串流分辨率才是 1:1 像素。
    from ok.device.capture_methods.hwnd_window import HwndWindow as _HwndWindow
    original_resize = _HwndWindow.try_resize_to
    if not getattr(original_resize, '_sfw_ml_resize', False):
        def resize_stream_native_first(self, resize_to, force=False):
            if not _window_is_moonlight(self.hwnd):
                return original_resize(self, resize_to, force)
            ordered = [s for s in resize_to if tuple(s) == _STREAM_NATIVE_SIZE]
            ordered += [s for s in resize_to if tuple(s) != _STREAM_NATIVE_SIZE]
            result = original_resize(self, ordered, force)
            if result and self.width > 0 and self.height > 0:
                # 定好的尺寸要保持住: 运行中窗口被拖动/改大小, 画面比例和缩放就变了,
                # 模板要重新缩放、识别会抖(VM 实测 1480x832 -> 1480x750 -> 1480x683 一路漂)。
                # 框架自带的 check_enforced_size 会在画面尺寸持续不对时把窗口调回来。
                self.enforce_size((self.width, self.height))
            return result

        resize_stream_native_first._sfw_ml_resize = True
        resize_stream_native_first._sfw_original = original_resize
        _HwndWindow.try_resize_to = resize_stream_native_first

    # 串流没开时按 F9/启动: 不替用户再拉起一个 Moonlight。没配 Sunshine 主机地址时,
    # 拉起来的只是一个空白的客户端窗口(VM 实测: "点 F9 多出一个啥都没有的 Moonlight
    # 窗口"), 截图和输入都接不上; 配了主机地址才保留自动串流。
    from ok.core.start_controller import StartController as _StartController
    original_start_device = _StartController.start_device

    def start_device_no_blank_client(self, initial_refresh_done=False):
        try:
            from ok import og
            device = og.device_manager.get_preferred_device()
        except Exception:  # noqa: BLE001
            device = None
        if (_is_moonlight_device(device) and not device.get('connected')
                and not _moonlight_host()):
            from ok.core.events import communicate
            communicate.starting_emulator.emit(
                True, '请先在 Moonlight 里连接主机开始串流，串流窗口出现后会自动接上', 0)
            logger.info('moonlight not streaming: skip launching moonlight client')
            return False
        return original_start_device(self, initial_refresh_done)

    if not getattr(original_start_device, '_sfw_ml_start', False):
        start_device_no_blank_client._sfw_ml_start = True
        start_device_no_blank_client._sfw_original = original_start_device
        _StartController.start_device = start_device_no_blank_client

    # 串流窗不走 WGC: 虚拟机上 WGC 起不来(参数错误), 即使偶尔起来也会中途丢帧。
    # 在 WGC 的启动入口拦下, 框架会自然落到下一个截图方式(BitBlt_RenderFull)。
    from ok.device.capture_methods.windows_graphics import WindowsGraphicsCaptureMethod as _Wgc
    original_sos = _Wgc.start_or_stop
    if not getattr(original_sos, '_sfw_ml_sos', False):
        def start_or_stop_skip_stream(self, *args, **kwargs):
            try:
                from stealthfw import setting
                if (not setting('moonlight.prefer_wgc', False)
                        and _window_is_moonlight(getattr(getattr(self, 'hwnd_window', None), 'hwnd', 0))):
                    return False
            except Exception:  # noqa: BLE001
                logger.debug('wgc stream skip check failed', exc_info=True)
            return original_sos(self, *args, **kwargs)

        start_or_stop_skip_stream._sfw_ml_sos = True
        start_or_stop_skip_stream._sfw_original = original_sos
        _Wgc.start_or_stop = start_or_stop_skip_stream
    logger.info('live window switch installed (device merge + interaction clamp + pick switch)')
    return 'installed'


def unpatch_live_window_switch():
    import ok.device.DeviceManager as dm
    for name in ('_replace_pc_devices', 'get_preferred_interaction', 'set_preferred_device'):
        current = getattr(dm.DeviceManager, name, None)
        if current is not None and (getattr(current, '_sfw_ml_merge', False)
                                    or getattr(current, '_sfw_ml_clamp', False)
                                    or getattr(current, '_sfw_ml_spd', False)):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                setattr(dm.DeviceManager, name, restore)
    try:
        from ok.device.capture_methods.hwnd_window import HwndWindow
        current = HwndWindow.try_resize_to
        if getattr(current, '_sfw_ml_resize', False):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                HwndWindow.try_resize_to = restore
    except Exception:  # noqa: BLE001
        logger.debug('unpatch try_resize_to failed', exc_info=True)
    for module_name, class_name, attr, marker in (
            ('ok.core.start_controller', 'StartController', 'start_device', '_sfw_ml_start'),
            ('ok.device.capture_methods.windows_graphics', 'WindowsGraphicsCaptureMethod',
             'start_or_stop', '_sfw_ml_sos')):
        try:
            import importlib
            cls = getattr(importlib.import_module(module_name), class_name)
            current = getattr(cls, attr)
            if getattr(current, marker, False):
                restore = getattr(current, '_sfw_original', None)
                if restore is not None:
                    setattr(cls, attr, restore)
        except Exception:  # noqa: BLE001
            logger.debug('unpatch %s failed', attr, exc_info=True)


def patch_moonlight_stream() -> str:
    """安装 Pynput 时序/释放加固(任何模式), 仅选中 moonlight 窗口时真正放宽。

    普通模式(选中的是游戏窗口)保持上游原时序, 不记按住键, 零行为变化。
    """
    import importlib
    # 前台守护 / 主窗隐藏 / 发按键存帧 / 日志降噪: 各自带幂等标记, 不受下面 already 早退影响
    hooks = (f"exec:{_patch_executor_hooks()}", f"trace:{_patch_key_trace()}",
             f"log:{patch_log_noise()}")
    module = importlib.import_module("ok.device.interaction_methods.pynput")
    interaction_cls = getattr(module, "PynputInteraction", None)
    if interaction_cls is None or getattr(interaction_cls, _MARK, False):
        return "already-or-missing " + " ".join(hooks)

    original_clickable = interaction_cls.clickable

    def clickable(self):
        # 维护者实测的死结: 用户点 okwwgb 的"开始"按钮后 Moonlight 不再是前台,
        # 上游 Pynput.clickable() 默认直接返回 False, 任务的键鼠输入整段被跳过。
        # 打开 keep_on_top 让它在输入前自动把目标窗口置前(框架自带 bring_to_front,
        # 含 Alt 键技巧绕开 Windows 前台锁), 串流窗回到前台后输入才经 Moonlight
        # 转发到主机游戏。非 moonlight 设备不碰这个属性, 原行为零变化。
        try:
            if _streaming_active():
                self.keep_on_top = True
                self._sfw_ml_keep_top_set = True
                _ensure_focus_monitor(getattr(self, 'hwnd_window', None))
            elif getattr(self, '_sfw_ml_keep_top_set', False):
                self.keep_on_top = False
                self._sfw_ml_keep_top_set = False
        except Exception:  # noqa: BLE001
            logger.debug('moonlight keep_on_top failed', exc_info=True)
        return original_clickable(self)

    original_click = interaction_cls.click
    original_send_key = interaction_cls.send_key
    original_key_down = interaction_cls.send_key_down
    original_key_up = interaction_cls.send_key_up
    original_mouse_down = interaction_cls.mouse_down
    original_mouse_up = interaction_cls.mouse_up

    def click(self, x=-1, y=-1, move_back=False, name=None, down_time=0.01, move=False, key="left"):
        return original_click(self, x, y, move_back, name, _press_seconds(down_time), move, key)

    def send_key(self, key, down_time=0.01):
        original_send_key(self, key, _press_seconds(down_time))

    def send_key_down(self, key):
        # 框架在窗口不可交互时会直接早退不按下——先对齐同一条件, 避免把
        # "没按下的键"记进按住表
        if not self.clickable():
            original_key_down(self, key)
            return
        controller, parsed_key = self._key_controller(key)
        original_key_down(self, key)
        if _streaming_active():
            _remember_key(controller, parsed_key)

    def send_key_up(self, key):
        controller, parsed_key = self._key_controller(key)
        _forget_key(controller, parsed_key)
        original_key_up(self, key)

    def mouse_down(self, x=-1, y=-1, name=None, key="left"):
        if not self.clickable():
            original_mouse_down(self, x, y, name, key)
            return
        from pynput import mouse
        controller = mouse.Controller()
        original_mouse_down(self, x, y, name, key)
        if _streaming_active():
            _remember_mouse(controller, self.get_mouse_button(key))

    def mouse_up(self, key="left"):
        from pynput import mouse
        controller = mouse.Controller()
        _forget_mouse(controller, self.get_mouse_button(key))
        original_mouse_up(self, key)

    def click_tracked(self, x=-1, y=-1, move_back=False, name=None, down_time=0.01,
                      move=False, key="left"):
        # click = press + sleep + release, 自带闭合, 不进入按住表; 只放宽按下时长。
        # 串流协议保证 move 先于 press 到达, 无需额外的移动沉降。
        return click(self, x, y, move_back, name, down_time, move, key)

    interaction_cls.clickable = clickable
    interaction_cls.click = click_tracked
    interaction_cls.send_key = send_key
    interaction_cls.send_key_down = send_key_down
    interaction_cls.send_key_up = send_key_up
    interaction_cls.mouse_down = mouse_down
    interaction_cls.mouse_up = mouse_up
    for attr, original in (("clickable", original_clickable), ("click", original_click),
                           ("send_key", original_send_key),
                           ("send_key_down", original_key_down), ("send_key_up", original_key_up),
                           ("mouse_down", original_mouse_down), ("mouse_up", original_mouse_up)):
        setattr(getattr(interaction_cls, attr), "_sfw_original", original)
    setattr(interaction_cls, _MARK, True)

    global _watcher_started
    if not _watcher_started:
        _watcher_started = True
        # apply 阶段 og.ok 还没创建(框架稍后才建应用对象), 惰性等它就位再启动看护
        threading.Thread(target=_start_watcher_lazy, name="sfw-moonlight-watch-starter",
                         daemon=True).start()
    if moonlight_mode():
        patch_start_gate()  # 仅旧开关模式才放开 F9 代启, 普通模式闸门保持原语义
    return f"conditional timing>={MIN_PRESS_SECONDS:.2f}s,watcher pending " + " ".join(hooks)


def _start_watcher_lazy(timeout=600):
    from ok import og
    deadline = time.time() + timeout
    exit_event = None
    while time.time() < deadline:
        exit_event = getattr(getattr(og, 'ok', None), 'exit_event', None)
        if exit_event is not None:
            break
        time.sleep(1.0)
    if exit_event is None:
        logger.warning("moonlight release watcher not started: app exit_event never appeared")
        return
    threading.Thread(target=_watch, args=(exit_event,),
                     name="sfw-moonlight-release", daemon=True).start()
    logger.info("moonlight release watcher started")


# --------------------------------------------------------------------------
# Win10 强开 WGC（capture.force_wgc_win10，默认开）
# --------------------------------------------------------------------------
_WGC_ORIGINALS: dict = {}


def _wgc_should_force() -> bool:
    """只在 WGC API 可用但被无边框门槛挡掉的版本区间强开。"""
    try:
        from stealthfw import enabled
        if not enabled("capture.force_wgc_win10", True):
            return False
        import platform
        build = int(platform.version().split(".")[-1])
        from ok.util.window import WGC_MIN_BUILD, WGC_NO_BORDER_MIN_BUILD
        return WGC_MIN_BUILD <= build < WGC_NO_BORDER_MIN_BUILD
    except Exception:  # noqa: BLE001
        logger.debug('wgc force check failed', exc_info=True)
        return False


def patch_wgc_win10() -> str:
    """Win10(build 19041~20347) 强开 WGC 截图, 绕开原版的 20348 无边框门槛。

    原版把 windows_graphics_available() 绑在 WGC_NO_BORDER_MIN_BUILD=20348,
    但 WGC API 从 19041 就有; 20348 只是 IsBorderRequired=False(无边框)所需。
    强开做法: 可用性函数对 19041+ 返回 True(配合真实 COM 探测),
    并把 WGC_REQUEST_BORDERLESS 设为 False(不碰 Win10 不支持的无边框属性)。
    失败时可用性函数回退原判定, 不影响启动。
    """
    if not _wgc_should_force():
        return 'not-applicable'
    if _WGC_ORIGINALS.get('done'):
        return 'already'
    try:
        import sys
        import ok.util.window as window_util
        import ok.util.win32_window as win32_util
        from ok.device.capture_methods import windows_graphics as wg

        original = window_util.windows_graphics_available  # 转发层(动态解析走它)
        _WGC_ORIGINALS['available'] = original
        _WGC_ORIGINALS['modules'] = []

        def available_forced():
            # 先做真实 COM 探测(与上游同款), 探测通过才认可用
            try:
                from ok.rotypes import idldsl  # noqa: F401
                from ok.rotypes.roapi import GetActivationFactory
                from ok.rotypes.Windows.Graphics.Capture import IGraphicsCaptureItemInterop
                GetActivationFactory('Windows.Graphics.Capture.GraphicsCaptureItem').astype(
                    IGraphicsCaptureItemInterop)
                return True
            except Exception as exc:
                logger.warning(f'force WGC build {win32_util.WINDOWS_BUILD_NUMBER} '
                               f'COM probe failed, fallback: {exc}')
                return bool(original())

        available_forced._sfw_wgc = True
        available_forced._sfw_original = original
        window_util.windows_graphics_available = available_forced

        # 重绑所有 from ok.util.window import windows_graphics_available 的模块
        for name, module in list(sys.modules.items()):
            if module is None or module is window_util:
                continue
            if getattr(module, 'windows_graphics_available', None) is original:
                module.windows_graphics_available = available_forced
                _WGC_ORIGINALS['modules'].append((name, module))

        # 不请求无边框: Win10 上 IsBorderRequired=False 不可用
        _WGC_ORIGINALS['borderless'] = wg.WGC_REQUEST_BORDERLESS
        wg.WGC_REQUEST_BORDERLESS = False
        _WGC_ORIGINALS['done'] = True
        logger.info('force WGC on Win10 build %s (borderless off)',
                    win32_util.WINDOWS_BUILD_NUMBER)
        return f'forced(build={win32_util.WINDOWS_BUILD_NUMBER},borderless=off)'
    except Exception as exc:  # noqa: BLE001
        logger.warning(f'force WGC failed, keep original: {exc}')
        unpatch_wgc_win10()
        return f'failed({type(exc).__name__})'


def unpatch_wgc_win10() -> None:
    if not _WGC_ORIGINALS.get('done'):
        return
    try:
        import ok.util.window as window_util
        original = _WGC_ORIGINALS.get('available')
        if original is not None:
            window_util.windows_graphics_available = original
            for _name, module in _WGC_ORIGINALS.get('modules', []):
                module.windows_graphics_available = original
        from ok.device.capture_methods import windows_graphics as wg
        wg.WGC_REQUEST_BORDERLESS = _WGC_ORIGINALS.get('borderless', False)
    except Exception:  # noqa: BLE001
        logger.debug('unpatch wgc failed', exc_info=True)
    _WGC_ORIGINALS.clear()
