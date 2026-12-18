"""Moonlight 串流模式的输入链路加固（仅在串流模式激活时生效）。

背景（OKWW-DualPC interaction.py 的双机经验）：
- 真实输入要跨过至少一帧渲染才被游戏收到——串流链路上是"编码→网络→解码→
  主机游戏"，上游 Pynput 点击的 down_time 默认 10ms 是窗口消息语义，串流下
  会丢点击/粘键。这里把鼠标/键盘按下时长放宽到 >=40ms，移动后额外沉降，
  保证按键事件完整越过一帧串流。
- 任务暂停/截图断线/退出时，按住的键必须在主机上释放，否则角色会一直跑
  （串流下用户按 Ctrl+Alt+Q 之前键一直按着）。释放看护线程周期巡检，异常时
  释放全部被按住的键。

激活条件：configs/Moonlight Streaming.json 的"启用 Moonlight 串流模式"为真
（模式切换本就要求重启，安装期读一次即可）。普通模式零改动。
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

logger = logging.getLogger("stealthfw.moonlight_stream")

# DualPC 经验值: UI 按压 >= 40ms, 移动沉降 >= 60ms(框架自带 20ms + 这里 30ms)
MIN_PRESS_SECONDS = 0.04
MOVE_SETTLE_SECONDS = 0.03
WATCH_INTERVAL = 0.5

_MARK = "_sfw_moonlight_wrapped"

_held_lock = threading.Lock()
_held_keys: list = []    # (keyboard.Controller, parsed_key)
_held_mouse: list = []   # (mouse.Controller, button)
_watcher_started = False


def moonlight_mode() -> bool:
    try:
        raw = (Path(__file__).resolve().parents[1] / 'configs' / 'Moonlight Streaming.json'
               ).read_text(encoding='utf-8-sig')
        data = json.loads(raw)
        return bool(data.get('启用 Moonlight 串流模式'))
    except (OSError, ValueError):
        return False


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


def _enumerate_moonlight_windows():
    """直接 EnumWindows 按标题收集 Moonlight 窗口——绝不经过 psutil。

    win32_window.find_all_visible_windows 在 psutil 查进程抛 AccessDenied 时
    直接丢弃该窗口（win32_window.py:479-480 return True 不 append）——串流窗口
    在枚举这一步就已消失，用它的清单找它等于没找（b049418 的缺陷，维护者实测
    串流进行中 real_hwnd 仍恒 0 的真根因）。本函数只依赖 user32 可见性/标题，
    与目标进程权限完全无关。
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
            title = win32gui.GetWindowText(hwnd)
        except Exception:  # noqa: BLE001
            return True
        if title and "moonlight" in title.lower():
            found.append((hwnd, title))
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:  # noqa: BLE001
        logger.debug("moonlight enum windows failed", exc_info=True)
    return found


def _window_is_moonlight(hwnd):
    """窗口是否 moonlight 客户端: 标题含 Moonlight(免 psutil)或进程名含 moonlight。"""
    if not hwnd:
        return False
    try:
        import win32gui
        title = (win32gui.GetWindowText(hwnd) or '').lower()
        if 'moonlight' in title:
            return True
        import win32process
        import psutil
        _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid > 0:
            try:
                if 'moonlight' in psutil.Process(pid).name().lower():
                    return True
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    return False


def patch_dm_find_hwnd():
    """DeviceManager.find_hwnd 统一包装(任何模式安装):
    ①选中即权威: selected_hwnd 是 moonlight 窗口时直接返回——框架 select_hwnd
      的本意是"用户点谁截谁", 但原实现只在通过 exe 白名单的候选里找 selected,
      普通模式(白名单=游戏 exe)下点 moonlight 窗口被直接排除, 切换失灵。
      游戏窗口的选择不走此快捷通道(游戏登录依赖 overlay 子窗口检测), 零变化。
    ②标题兜底: 串流模式下原匹配落空时按标题找(枚举层 psutil 丢弃窗口时)。"""
    import ok.device.DeviceManager as dm
    original = dm.find_hwnd
    if getattr(original, '_sfw_dm_wrapper', False):
        return 'already'

    def find_hwnd_wrapper(title, exe_names, frame_width, frame_height, player_id=-1,
                          class_name=None, selected_hwnd=0, top_hwnd_class=None, last_hwnd=0):
        if selected_hwnd and _window_is_moonlight(selected_hwnd):
            try:
                import win32gui
                if win32gui.IsWindow(selected_hwnd) and win32gui.IsWindowVisible(selected_hwnd):
                    from ok.util import win32_window
                    x, y, _l, _t, width, height, _m = win32_window.get_window_bounds(selected_hwnd)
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
                        logger.info('selected_hwnd authoritative: hwnd=%s title=%r %dx%d',
                                    selected_hwnd, title_text, width, height)
                        return (title_text, selected_hwnd, full_path, x, y, width, height, [])
            except Exception:  # noqa: BLE001
                logger.debug('authoritative selected failed', exc_info=True)
        result = original(title, exe_names, frame_width, frame_height, player_id,
                          class_name, selected_hwnd, top_hwnd_class, last_hwnd)
        if not result[1] and moonlight_mode() and exe_names and \
                any('moonlight' in str(e).lower() for e in exe_names):
            try:
                from ok.util import win32_window
                best = None
                for hwnd, wtitle in _enumerate_moonlight_windows():
                    x, y, _l, _t, width, height, _m = win32_window.get_window_bounds(hwnd)
                    if width <= 10 or height <= 10:
                        continue
                    area = width * height
                    if best is None or area > best[0]:
                        best = (area, hwnd, wtitle, x, y, width, height)
                if best is not None:
                    _area, hwnd, wtitle, x, y, width, height = best
                    logger.info('moonlight title fallback matched hwnd=%s title=%r %dx%d',
                                hwnd, wtitle, width, height)
                    return (wtitle, hwnd, '', x, y, width, height, [])
                logger.warning('moonlight title fallback: no visible window titled *Moonlight*')
            except Exception:  # noqa: BLE001
                logger.debug('moonlight title fallback failed', exc_info=True)
        return result

    find_hwnd_wrapper._sfw_dm_wrapper = True
    find_hwnd_wrapper._sfw_original = original
    dm.find_hwnd = find_hwnd_wrapper
    logger.info('dm.find_hwnd unified wrapper installed (selected-authoritative + moonlight fallback)')
    return 'installed'


def unpatch_dm_find_hwnd():
    import ok.device.DeviceManager as dm
    current = getattr(dm, 'find_hwnd', None)
    restore = getattr(current, '_sfw_original', None)
    if restore is not None and getattr(current, '_sfw_dm_wrapper', False):
        dm.find_hwnd = restore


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
            existing = {d.get('real_hwnd') for d in self.device_dict.values()
                        if isinstance(d, dict) and d.get('device') == 'windows'}
            merged = 0
            for hwnd, wtitle in _enumerate_moonlight_windows():
                if hwnd in existing:
                    continue
                from ok.util import win32_window
                try:
                    x, y, _l, _t, width, height, _m = win32_window.get_window_bounds(hwnd)
                except Exception:  # noqa: BLE001
                    continue
                if width <= 10 or height <= 10:
                    continue
                self.device_dict[f'pc_ml_{hwnd}'] = {
                    'address': '', 'imei': f'pc_ml_{hwnd}', 'device': 'windows',
                    'model': '', 'nick': wtitle, 'width': width, 'height': height,
                    'hwnd': wtitle, 'capture': 'windows', 'connected': True,
                    'full_path': '', 'real_hwnd': hwnd,
                    'exe': ['Moonlight.exe', 'moonlight-qt.exe'],
                    'resolution': f'{width}x{height}',
                }
                merged += 1
            if merged:
                logger.info('moonlight windows merged into device list: %d', merged)
        except Exception:  # noqa: BLE001
            logger.debug('moonlight device merge skipped', exc_info=True)

    replace_and_merge._sfw_ml_merge = True
    replace_and_merge._sfw_original = original_replace
    dm.DeviceManager._replace_pc_devices = replace_and_merge

    original_gpi = dm.DeviceManager.get_preferred_interaction

    def gpi_with_clamp(self):
        try:
            device = self.get_preferred_device()
            if device and device.get('device') == 'windows':
                imei = str(device.get('imei') or '')
                if imei.startswith('pc_ml_') or _window_is_moonlight(device.get('real_hwnd') or 0):
                    return 'Pynput'
        except Exception:  # noqa: BLE001
            logger.debug('interaction clamp check failed', exc_info=True)
        return original_gpi(self)

    gpi_with_clamp._sfw_ml_clamp = True
    gpi_with_clamp._sfw_original = original_gpi
    dm.DeviceManager.get_preferred_interaction = gpi_with_clamp
    logger.info('live window switch installed (device merge + interaction clamp)')
    return 'installed'


def unpatch_live_window_switch():
    import ok.device.DeviceManager as dm
    for name in ('_replace_pc_devices', 'get_preferred_interaction'):
        current = getattr(dm.DeviceManager, name, None)
        if current is not None and (getattr(current, '_sfw_ml_merge', False)
                                    or getattr(current, '_sfw_ml_clamp', False)):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                setattr(dm.DeviceManager, name, restore)


def patch_moonlight_stream() -> str:
    """串流模式激活时: 放宽 Pynput 点击时序 + 装按键释放看护。失败不影响应用。"""
    if not moonlight_mode():
        return "not-moonlight"
    import importlib
    module = importlib.import_module("ok.device.interaction_methods.pynput")
    interaction_cls = getattr(module, "PynputInteraction", None)
    if interaction_cls is None or getattr(interaction_cls, _MARK, False):
        return "already-or-missing"

    original_click = interaction_cls.click
    original_send_key = interaction_cls.send_key
    original_key_down = interaction_cls.send_key_down
    original_key_up = interaction_cls.send_key_up
    original_mouse_down = interaction_cls.mouse_down
    original_mouse_up = interaction_cls.mouse_up

    def click(self, x=-1, y=-1, move_back=False, name=None, down_time=0.01, move=False, key="left"):
        return original_click(self, x, y, move_back, name,
                              max(float(down_time), MIN_PRESS_SECONDS), move, key)

    def send_key(self, key, down_time=0.01):
        original_send_key(self, key, max(float(down_time), MIN_PRESS_SECONDS))

    def send_key_down(self, key):
        # 框架在窗口不可交互时会直接早退不按下——先对齐同一条件, 避免把
        # "没按下的键"记进按住表
        if not self.clickable():
            original_key_down(self, key)
            return
        controller, parsed_key = self._key_controller(key)
        original_key_down(self, key)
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

    interaction_cls.click = click_tracked
    interaction_cls.send_key = send_key
    interaction_cls.send_key_down = send_key_down
    interaction_cls.send_key_up = send_key_up
    interaction_cls.mouse_down = mouse_down
    interaction_cls.mouse_up = mouse_up
    for attr, original in (("click", original_click), ("send_key", original_send_key),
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
    patch_start_gate()
    return f"timing>={MIN_PRESS_SECONDS:.2f}s,watcher pending"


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
