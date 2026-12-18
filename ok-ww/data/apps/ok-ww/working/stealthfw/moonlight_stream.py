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
