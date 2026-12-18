"""Moonlight 串流模式的输入链路加固（仅在串流模式激活时生效）。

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

# 下拉里固定的 moonlight 项——和上游"游戏窗口"一样始终可见, 不依赖 Moonlight 是否已启动
MOONLIGHT_DEVICE_ID = 'pc_moonlight'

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
        if selected_hwnd and _window_is_moonlight(selected_hwnd):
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
            best = None
            for hwnd, wtitle in _enumerate_moonlight_windows():
                x, y, width, height, minimized = _moonlight_bounds(hwnd, fallback_size)
                if width <= 10 or height <= 10:
                    continue
                # 同样尺寸优先取真正显示串流的那个(非最小化); 最小化窗仅在
                # 没有正常窗时才作为候选, 否则会选中隐藏的 Qt 主窗。
                rank = (0 if minimized else 1, width * height)
                if best is None or rank > best[0]:
                    best = (rank, hwnd, wtitle, x, y, width, height)
            if best is not None:
                best = (best[0][1],) + best[1:]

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
                _area, hwnd, wtitle, x, y, width, height = best
                label = wtitle if 'moonlight' in wtitle.lower() else f'Moonlight · {wtitle}'
                entry = {
                    'address': '', 'imei': MOONLIGHT_DEVICE_ID, 'device': 'windows',
                    'model': '', 'nick': label, 'width': width, 'height': height,
                    'hwnd': label, 'capture': 'windows', 'connected': True,
                    'full_path': '', 'real_hwnd': hwnd, 'exe': exe_names,
                    'resolution': f'{width}x{height}',
                }
                # "先点 moonlight、后开串流"也成立: 窗口一出现自动接上, 不用再点一次
                if (self.config.get('preferred') == MOONLIGHT_DEVICE_ID
                        and not (self.config.get('selected_hwnd') or 0)):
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

    def gpi_with_clamp(self):
        # 维护者 2026-12-18 要求: moonlight 下交互方式由用户自己选、自己测,
        # 不再强制 Pynput。仅在 stealth.json 显式 config.moonlight_force_pynput=true
        # 时才钳制(默认关), 用户选 PostMessage/StealthPostMessage 一律尊重。
        try:
            from stealthfw import setting
            if (setting('moonlight.force_pynput', False)
                    and _is_moonlight_device(self.get_preferred_device())):
                return 'Pynput'
        except Exception:  # noqa: BLE001
            logger.debug('interaction clamp check failed', exc_info=True)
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
                # 强开 WGC 后跟随 capture.prefer(WGC 优先, 硬件加速串流窗才截得到);
                # 仅在 capture.moonlight_force_bitblt=true 时回退 BitBlt_RenderFull。
                try:
                    from stealthfw import setting
                    force_bitblt = bool(setting('capture.moonlight_force_bitblt', False))
                except Exception:  # noqa: BLE001
                    force_bitblt = False
                wanted = 'BitBlt_RenderFull' if force_bitblt else None
                if wanted and self._active_capture() != wanted:
                    self._sfw_ml_prev_capture = self._active_capture() or 'windows'
                    self.set_capture(wanted)
                    logger.info('moonlight picked: capture -> %s (saved %s)',
                                wanted, self._sfw_ml_prev_capture)
                # 交互方式不再强制: 用户自己选什么就用什么。只有显式开了
                # moonlight.force_pynput 才钳到 Pynput(默认关)。
                try:
                    from stealthfw import setting
                    force_pynput = bool(setting('moonlight.force_pynput', False))
                except Exception:  # noqa: BLE001
                    force_pynput = False
                if force_pynput and self._active_interaction() != 'Pynput':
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


def patch_moonlight_stream() -> str:
    """安装 Pynput 时序/释放加固(任何模式), 仅选中 moonlight 窗口时真正放宽。

    普通模式(选中的是游戏窗口)保持上游原时序, 不记按住键, 零行为变化。
    """
    import importlib
    module = importlib.import_module("ok.device.interaction_methods.pynput")
    interaction_cls = getattr(module, "PynputInteraction", None)
    if interaction_cls is None or getattr(interaction_cls, _MARK, False):
        return "already-or-missing"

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
    return f"conditional timing>={MIN_PRESS_SECONDS:.2f}s,watcher pending"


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
