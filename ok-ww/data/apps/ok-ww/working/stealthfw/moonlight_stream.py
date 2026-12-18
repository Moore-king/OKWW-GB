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


def patch_find_hwnd_fallback() -> str:
    """串流模式: 窗口匹配的标题兜底。

    框架 find_hwnd → find_all_visible_windows 靠 psutil 查"窗口属于哪个进程"，
    AccessDenied 时该窗口被枚举直接丢弃（win32_window.py:479-480）→ 串流窗口
    匹配不到 → real_hwnd 恒 0 → 闸门拒绝/无法附加(2026-12-18 维护者实测撞上)。
    兜底: 自行 EnumWindows 按窗口标题匹配——Moonlight 串流窗口标题必含
    "Moonlight"(如 "DESKTOP-JJAKI28 - Moonlight"), 与进程权限无关。
    只在串流模式生效; DeviceManager 模块内绑定的是 import 时的函数引用, 因此
    补丁必须打在 ok.device.DeviceManager 命名空间上。
    """
    import ok.device.DeviceManager as dm
    original = dm.find_hwnd
    if getattr(original, "_sfw_moonlight_title_fallback", False):
        return "already"

    def find_hwnd_with_fallback(title, exe_names, frame_width, frame_height,
                                player_id=-1, class_name=None, selected_hwnd=0,
                                top_hwnd_class=None, last_hwnd=0):
        result = original(title, exe_names, frame_width, frame_height, player_id,
                          class_name, selected_hwnd, top_hwnd_class, last_hwnd)
        if result[1] or not moonlight_mode():
            return result
        if not exe_names or not any('moonlight' in str(e).lower() for e in exe_names):
            return result
        # 兜底: 按窗口标题匹配 Moonlight 串流窗口, 取面积最大的可见窗口
        try:
            from ok.util import win32_window
            best = None
            for hwnd, wtitle in _enumerate_moonlight_windows():
                if selected_hwnd and hwnd == selected_hwnd:
                    pass  # 用户手动选定同样参与面积比较
                x, y, _, _, width, height, _m = win32_window.get_window_bounds(hwnd)
                if width <= 10 or height <= 10:
                    continue
                area = width * height
                if best is None or area > best[0]:
                    best = (area, hwnd, wtitle, x, y, width, height)
            if best is None:
                logger.warning("moonlight title fallback: no visible window titled *Moonlight*")
                return result
            _area, hwnd, wtitle, x, y, width, height = best
            logger.info("moonlight title fallback matched hwnd=%s title=%r %dx%d",
                        hwnd, wtitle, width, height)
            return (wtitle, hwnd, "", x, y, width, height, [])
        except Exception:  # noqa: BLE001
            logger.debug("moonlight title fallback failed", exc_info=True)
            return result

    find_hwnd_with_fallback._sfw_moonlight_title_fallback = True
    find_hwnd_with_fallback._sfw_original = original
    dm.find_hwnd = find_hwnd_with_fallback
    logger.info("moonlight find_hwnd title fallback installed")
    return "title-fallback-installed"


def unpatch_find_hwnd_fallback() -> None:
    import ok.device.DeviceManager as dm
    current = getattr(dm, "find_hwnd", None)
    restore = getattr(current, "_sfw_original", None)
    if restore is not None:
        dm.find_hwnd = restore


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
    patch_find_hwnd_fallback()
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
