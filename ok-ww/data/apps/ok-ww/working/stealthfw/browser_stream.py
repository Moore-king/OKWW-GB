"""浏览器串流（云玩加）适配层。

形态（2026-12-19 与维护者实测定案）：
- 主机跑鸣潮 + 云玩加（被控端，虚拟显示器 2 = Parsec Virtual Display Adapter，
  1920x1080@120Hz 铺满鸣潮），本机（虚拟机）跑 okwwgb；
- 框架【原生】支持 browser 设备：config.py 已有 'browser' 组（上游云鸣潮网页版用），
  DeviceManager.update_browser_device 生成下拉项，do_start 自动建
  BrowserCaptureMethod（CDP 驱动 Edge/Chrome）+ BrowserInteraction（CDP 键鼠）；
- 本层只做以下几件事，零 config.py 文件改动：
  ①配置重定向：stealth.json 的 browser_stream.url 指向云玩加共享链接时，把
    config['browser'] 字典原地改写（进程内可恢复）。url 留空 = 不启用，
    上游云鸣潮配置原样保留。（.52 起 GUI 配置页优先，stealth.json 兜底）
  ②Win10 虚拟机适配：webrtc 模式的帧来自页面 WebRTC <video> 直接抽取 /
    页面截图，根本不用 WGC——但原版在两处用 windows_graphics_available()
    当门禁（update_browser_device 只在 WGC 可用时才放下拉项、start_browser
    直接抛异常）。Win10 19044 上该判定为 False，浏览器设备整个消失。打两
    个补丁：webrtc 模式绕开 WGC 门禁（wgc 模式保持原语义）。
  ③串流输入时序加固：BrowserInteraction 的 CDP 按压时长沿用框架默认 10ms，
    与 Moonlight 同样的"串流丢点击"问题（§10 串流链路输入时序：真实输入要
    跨至少一帧渲染）。把按压放宽到 >=40ms；并跟踪按住的键，暂停/断线/退出
    时释放——粘键在主机上会让角色一直跑。
  ④启动链路加固（.54~.56）：启动前重跑重定向（GUI 链接保存即生效）、
    connected 纠偏（页面开着但不是串流页=未连接，同域跳变不算残留）、
    webrtc 启动容错（上游找不到浏览器原生窗口就关浏览器自毁，而 webrtc
    抓帧/CDP 键鼠都不需要窗口——豁免之，页面保留继续抓帧）。

实测依据（2026-12-19，扩展接管真机验证）：CDP 合成键鼠对云玩加页面全部
生效（镜头转动 / 角色位移 / 右键菜单），无需 pointer lock——云玩加"鼠标"
输入模式把客户端光标位置转成主机相对位移。框架 fake_pointer_lock 进一步
兜底页面主动请求锁定的情况。

不启用的形态：stealth.json 不写 browser_stream.url → 本层除补丁外零行为
（补丁对 wgc 模式 / 非 webrtc 场景不改变语义）。
"""
from __future__ import annotations

import logging
import threading
import time

logger = logging.getLogger("stealthfw.browser_stream")

# DualPC/Moonlight 同款经验值：串流链路上按压 >= 40ms 才能完整越过一帧
MIN_PRESS_SECONDS = 0.04
WATCH_INTERVAL = 0.5

_MARK_DEV = "_sfw_bs_dev"
_MARK_START = "_sfw_bs_start"
_MARK_INTER = "_sfw_bs_inter"
_MARK_CONN = "_sfw_bs_conn"
_MARK_ASYNC = "_sfw_bs_async"

_original_browser_config: dict = {}   # config['browser'] 被改字段的进程内快照
_held_lock = threading.Lock()
_held_keys: list = []                 # page.keyboard 当前按住的键名
_watcher_started = False


def _bs_setting(key, default=None):
    try:
        from stealthfw import setting
        return setting(f'browser_stream.{key}', default)
    except Exception:  # noqa: BLE001
        return default


def browser_stream_url() -> str:
    """云玩加共享链接：GUI 配置页(configs/浏览器串流(云玩加).json)优先，stealth.json 兜底；空 = 未配置。"""
    try:
        from config import _browser_stream_config
        url = str((_browser_stream_config() or {}).get('云玩加共享链接') or '').strip().strip('"')
        if url:
            return url
    except Exception:  # noqa: BLE001  配置页未落地/导入失败时走 stealth.json
        pass
    return str(_bs_setting('url') or '').strip().strip('"')


def _stream_active() -> bool:
    """当前选中的设备是不是 browser（下拉点选即生效，不依赖开关/重启）。"""
    try:
        from ok import og
        device = getattr(og, 'device_manager', None)
        device = device.get_preferred_device() if device else None
        return bool(device) and device.get('device') == 'browser'
    except Exception:  # noqa: BLE001
        return False


def configure_browser_config(config) -> str:
    """把 config.py 的 'browser' 组重定向到云玩加（原地改写，进程内可恢复）。"""
    url = browser_stream_url()
    if not url:
        return 'not-configured'
    browser = config.get('browser')
    if not isinstance(browser, dict):
        return 'missing-browser-group'
    if not _original_browser_config:
        for key in ('url', 'resolution', 'channels', 'capture', 'args',
                    'nick', 'fake_pointer_lock', 'navigation_timeout'):
            if key in browser:
                _original_browser_config[key] = browser[key]
    browser['url'] = url
    nick = _bs_setting('nick')
    if nick:
        browser['nick'] = str(nick)
    resolution = _bs_setting('resolution')
    if isinstance(resolution, (list, tuple)) and len(resolution) == 2:
        browser['resolution'] = (int(resolution[0]), int(resolution[1]))
    channels = _bs_setting('channels')
    if isinstance(channels, (list, tuple)) and channels:
        browser['channels'] = [str(c) for c in channels]
    capture = _bs_setting('capture')
    if capture:
        browser['capture'] = str(capture)
    fake = _bs_setting('fake_pointer_lock')
    if fake is not None:
        browser['fake_pointer_lock'] = bool(fake)
    nav = None
    try:
        from config import _browser_stream_config
        nav = (_browser_stream_config() or {}).get('页面加载超时(秒)')
    except Exception:  # noqa: BLE001
        nav = None
    if nav is None:
        nav = _bs_setting('navigation_timeout')
    if nav:
        try:
            browser['navigation_timeout'] = int(nav)
        except (TypeError, ValueError):
            pass
    extra_args = _bs_setting('args')
    if isinstance(extra_args, (list, tuple)) and extra_args:
        base = [a for a in (browser.get('args') or []) if a not in extra_args]
        browser['args'] = base + [str(a) for a in extra_args]
    logger.info('browser_stream: browser config redirected url=%s capture=%s res=%s channels=%s',
                url, browser.get('capture'), browser.get('resolution'), browser.get('channels'))
    return 'configured'


def restore_browser_config(config) -> None:
    """uninstall 对称恢复：把改过的字段还原成快照值（仅进程内有意义）。"""
    global _original_browser_config
    if not _original_browser_config:
        return
    browser = config.get('browser')
    if isinstance(browser, dict):
        for key, value in _original_browser_config.items():
            if value is None:
                browser.pop(key, None)
            else:
                browser[key] = value
    _original_browser_config = {}


# ---- 按住的键：跟踪 + 释放 ---------------------------------------------------

def _remember_key(key) -> None:
    with _held_lock:
        if key not in _held_keys:
            _held_keys.append(key)


def _forget_key(key) -> None:
    with _held_lock:
        try:
            _held_keys.remove(key)
        except ValueError:
            pass


def release_all(reason: str) -> int:
    """释放全部按住的键（经 capture 的 CDP keyboard.up）；返回释放数量。"""
    released = 0
    capture = None
    try:
        from ok import og
        capture = getattr(getattr(og, 'device_manager', None), 'capture_method', None)
    except Exception:  # noqa: BLE001
        capture = None
    if capture is None or not hasattr(capture, 'page') or capture.page is None:
        with _held_lock:
            _held_keys.clear()
        return 0
    with _held_lock:
        pending, _held_keys[:] = _held_keys[:], []
    for key in pending:
        try:
            capture.run_in_loop(capture.page.keyboard.up(key))
            released += 1
        except Exception:  # noqa: BLE001
            logger.debug('browser release key failed', exc_info=True)
    if released:
        logger.info('browser_stream released %d held keys (%s)', released, reason)
    return released


def _watch(exit_event) -> None:
    """看护线程：暂停/断线/退出时释放按住的键（Moonlight 同款语义）。"""
    from ok import og
    while not exit_event.is_set():
        time.sleep(WATCH_INTERVAL)
        try:
            with _held_lock:
                held = len(_held_keys)
            if not held:
                continue
            broken, reason = False, ""
            executor = getattr(og, 'executor', None)
            device_manager = getattr(og, 'device_manager', None)
            capture = getattr(device_manager, 'capture_method', None) if device_manager else None
            if exit_event.is_set():
                broken, reason = True, "exit"
            elif capture is not None and hasattr(capture, 'connected') and not capture.connected():
                broken, reason = True, "capture disconnected"
            elif executor is not None and getattr(executor, 'paused', False):
                broken, reason = True, "executor paused"
            if broken:
                release_all(reason)
        except Exception:  # noqa: BLE001
            logger.debug('browser watch probe failed', exc_info=True)


def _start_watcher_lazy(timeout=600) -> None:
    from ok import og
    deadline = time.time() + timeout
    exit_event = None
    while time.time() < deadline:
        exit_event = getattr(getattr(og, 'ok', None), 'exit_event', None)
        if exit_event is not None:
            break
        time.sleep(1.0)
    if exit_event is None:
        logger.warning("browser_stream release watcher not started: no exit_event")
        return
    threading.Thread(target=_watch, args=(exit_event,),
                     name="sfw-browser-release", daemon=True).start()
    logger.info("browser_stream release watcher started")


def _bs_page_url(capture) -> str:
    try:
        return str(capture.page.url or '')
    except Exception:  # noqa: BLE001
        return ''


def _bs_same_site(a: str, b: str) -> bool:
    """URL 同站判定（忽略 query/fragment）。

    云玩加加入会话后页面地址会跳变（share#token=xxx → 会话页），逐字符比对
    会把正常串流误判成"残留旧页"反复重导航；残留页（如上游云鸣潮）与串流
    链接是不同域名，域名比对足以区分。
    """
    from urllib.parse import urlparse
    try:
        pa, pb = urlparse(a), urlparse(b)
        return bool(pa.netloc) and pa.netloc == pb.netloc
    except Exception:  # noqa: BLE001
        return a == b


def _bs_clamp_resolution(res, workarea=None):
    """窗口自适应(.57)：浏览器窗口不超出屏幕工作区（去掉任务栏）。

    上游按 config['browser']['resolution']（默认 1920x1080）开窗口，在 1080p
    屏幕上加上标题栏和任务栏就超出屏幕，窗口四边被截断——维护者要求串流页
    面像普通用法一样整窗可见。超出时按工作区等比缩小（保持宽高比）；webrtc
    抓帧来自视频流本身（主机端 1080p），不受本机窗口缩小影响。
    ``workarea`` 供测试注入 (宽, 高)；None 时实际查询屏幕。
    """
    try:
        w, h = int(res[0]), int(res[1])
        if workarea is None:
            import ctypes

            class _RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                            ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            user32 = ctypes.windll.user32
            try:
                user32.SetProcessDPIAware()
            except Exception:  # noqa: BLE001
                pass
            rc = _RECT()
            if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
                workarea = (rc.right - rc.left, rc.bottom - rc.top)
            else:
                workarea = (user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
        wa_w, wa_h = int(workarea[0]), int(workarea[1])
        if w <= wa_w and h <= wa_h:
            return (w, h), None
        scale = min(wa_w / w, wa_h / h)
        nw = int(w * scale) - int(w * scale) % 2
        nh = int(h * scale) - int(h * scale) % 2
        return (max(nw, 640), max(nh, 360)), (wa_w, wa_h)
    except Exception:  # noqa: BLE001
        return res, None


def _bs_page_needs_navigation(capture) -> bool:
    """页面开着但开的不是目标串流页 → 需要纠正导航(.55/.56)。

    只在用户显式点"启动鸣潮"时经 start wrapper 调用：用精确 URL 比对——
    页面 URL 与设置页链接有任何差异（包括换新 token 的链接）都重新导航，
    保证"换链接 → 点启动 → 切到新页"。
    （框架周期性调用的 connected() 用 _bs_same_site 同域判定，见下——
    云玩加加入会话后页面地址会跳变，精确比对会把正常串流误判成残留页。）
    """
    target = browser_stream_url()
    if not target:
        return False
    return _bs_page_url(capture).rstrip('/') != target.rstrip('/')


# ---- 补丁 --------------------------------------------------------------------

def patch_browser_stream() -> str:
    """配置重定向 + 两个 webrtc 门禁补丁 + BrowserInteraction 时序加固。"""
    steps = []
    # ① config['browser'] 重定向。apply 阶段 config 可能尚未被 stealth_main 导入，
    #    这里惰性导入；stealth_main 随后的 from config import config 拿到的是
    #    同一个模块对象，重定向不会被覆盖（configure() 不碰 'browser' 键）。
    try:
        from config import config as _app_config
        steps.append(f"config:{configure_browser_config(_app_config)}")
    except Exception as exc:  # noqa: BLE001
        steps.append(f"config:failed({type(exc).__name__})")
        logger.debug('browser config redirect failed', exc_info=True)

    # ② 下拉门禁：原版 update_browser_device 要求 windows_graphics_available()
    #    （WGC），Win10 虚拟机上为 False，browser 设备根本不进下拉。webrtc 模式
    #    不用 WGC：原调用后若无 browser 项且重定向已启用，补一个（字段与原版
    #    update_browser_device 一致，只是去掉 WGC 前置条件）。
    from ok.device.capture_methods.browser import BrowserCaptureMethod
    from ok.device.interaction_methods.browser import BrowserInteraction
    import ok.device.DeviceManager as dm
    original_update = dm.DeviceManager.update_browser_device
    if not getattr(original_update, _MARK_DEV, False):

        def update_browser_device_no_wgc_gate(self):
            original_update(self)
            try:
                # 常驻下拉(维护者 2026-12-19 要求): browser 设备不再依赖 WGC/链接配置,
                # 无链接时显示"未配置链接"并在启动时给出指引(见 start_browser 门禁)。
                url = browser_stream_url()
                cfg = self.browser_config if isinstance(self.browser_config, dict) else {}
                default_nick = str(_bs_setting('nick') or '浏览器串流(云玩加)')
                res = cfg.get('resolution') or _bs_setting('resolution') or (1920, 1080)
                width, height = int(res[0]), int(res[1])
                connected = False
                if isinstance(self.capture_method, BrowserCaptureMethod):
                    connected = self.capture_method.connected()
                if url:
                    # .56: nick 固定用本层命名, 不取 cfg['nick']——上游 config['browser']
                    # 自带 nick"云游戏(需要Win11并安装Chrome或Edge)", 配置态会顶掉
                    # "浏览器串流(云玩加)", 用户看到以为设备被换成了云鸣潮。
                    nick = default_nick
                    address = url
                else:
                    nick = f'{default_nick}（未配置链接）'
                    address = None
                self.device_dict['browser'] = {
                    "address": address,
                    "imei": 'browser',
                    "device": "browser",
                    "nick": nick,
                    "width": width,
                    "height": height,
                    "connected": connected,
                    "resolution": f"{width}x{height}",
                }
                logger.info('browser_stream: browser device pinned to dropdown '
                            '(configured=%s, webrtc mode does not need WGC)', bool(url))
            except Exception:  # noqa: BLE001
                logger.debug('browser device add failed', exc_info=True)

        update_browser_device_no_wgc_gate._sfw_bs_dev = True
        update_browser_device_no_wgc_gate._sfw_original = original_update
        dm.DeviceManager.update_browser_device = update_browser_device_no_wgc_gate
        steps.append('device-gate:patched')

    # ③ 启动门禁：原版 start_browser 无条件要求 WGC 可用，webrtc 模式直接抛
    #    CaptureException。webrtc 分支绕开（wgc 模式保持原语义）。
    original_start = BrowserCaptureMethod.start_browser
    if not getattr(original_start, _MARK_START, False):

        def start_browser_no_wgc_gate(self):
            if not browser_stream_url():
                raise RuntimeError(
                    '浏览器串流(云玩加)未配置链接：①主机云玩加生成共享链接(控制权限选"协作控制"、'
                    '分享持续时间选"无限制"；链接有效期最长1小时, 过期请回主机重新生成)；'
                    '②打开软件设置页"浏览器串流(云玩加)"，把链接填进'
                    '"云玩加共享链接"保存(立即生效, 无需重启)；③下拉重新选"浏览器串流(云玩加)"点"启动鸣潮"')
            # 启动前重跑重定向(.54 修复): 重定向原本只在进程启动(apply)时执行一次,
            # 启动后才在 GUI 填链接的话 config['browser'].url 仍是上游云鸣潮地址,
            # 门禁看到新链接放行、导航却走旧 URL——用户实测"填了链接打开的是云鸣潮"。
            # config['browser'] 与 BrowserCaptureMethod.config 是同一个 dict 引用,
            # 原地改写启动时即生效, 无需重启。
            try:
                from config import config as _app_config
                result = configure_browser_config(_app_config)
                logger.info('browser_stream: pre-start redirect -> %s', result)
            except Exception:  # noqa: BLE001
                logger.debug('browser_stream pre-start redirect failed', exc_info=True)
            if self.capture_mode == 'webrtc' and (
                    self.page is None or self.page.is_closed() or _bs_page_needs_navigation(self)):
                # .55: 页面开着但不是目标页(旧尝试残留)也强制走 _start_browser_async——
                # 它会对 URL 匹配的页复用、对残留页 goto 目标链接并注入抓帧 JS、关掉多余页。
                # 原版 start_browser 对"页面已开"直接 return 不导航, 残留页永远纠正不了。
                logger.info('browser_stream: start browser (webrtc, WGC gate skipped, '
                            'page_missing=%s)', self.page is None or self.page.is_closed())
                # .57 窗口自适应：窗口(含标题栏)超出屏幕工作区时等比缩小，串流页
                # 整窗可见。_size 在 __init__ 已按 config resolution 定格，两处都要改。
                res_now = self.config.get('resolution')
                if isinstance(res_now, (tuple, list)) and len(res_now) == 2:
                    clamped, workarea = _bs_clamp_resolution(res_now)
                    if workarea is not None:
                        logger.info('browser_stream: resolution %sx%s exceeds screen work area '
                                    '%sx%s -> clamp to %sx%s (capture still uses host stream '
                                    'resolution)', res_now[0], res_now[1], workarea[0], workarea[1],
                                    clamped[0], clamped[1])
                        self.config['resolution'] = clamped
                        try:
                            self._size = (int(clamped[0]), int(clamped[1]))
                        except Exception:  # noqa: BLE001
                            pass
                self.run_in_loop(self._start_browser_async())
                # .56: run_in_loop 会吞掉异常只打日志——浏览器没起来/页面没开成时
                # 上游静默失败, 用户只看到"无法启动游戏"不知道为什么。给出可见指引。
                if self.browser is None or self.page is None or self.page.is_closed():
                    raise RuntimeError(
                        '浏览器串流启动失败：页面没能打开或中途被关闭。常见原因：本机没有安装'
                        'Edge/Chrome 或浏览器正在更新；共享链接已过期（有效期最长 1 小时，请在主机'
                        '重新生成后填入设置页）。详细原因请点软件主界面"打开文件夹"，把 logs 目录里'
                        '最新的日志文件发给开发者。')
                return
            return original_start(self)

        start_browser_no_wgc_gate._sfw_bs_start = True
        start_browser_no_wgc_gate._sfw_original = original_start
        BrowserCaptureMethod.start_browser = start_browser_no_wgc_gate
        steps.append('start-gate:patched')

    # ③'' webrtc 启动容错(.56): 上游 _launch_browser_async 尾部要求 10 秒内用页面
    #    标题找到浏览器原生窗口(find_hwnd, 用于 wgc 抓帧/窗口几何), 找不到就
    #    raise CaptureException, _start_browser_async 随即 _close_async 把页面和
    #    浏览器整个关掉——实测表现: 串流页弹出→约10秒后自动消失→"无法启动游戏"。
    #    而 webrtc 抓帧走页面 WebRTC/截图(_webrtc_or_screenshot_frame), 键鼠走
    #    CDP 纯页面坐标(BrowserInteraction 不碰 hwnd)——窗口找不到对 webrtc 是
    #    非致命问题。浏览器已起来、页面已导航时吞掉窗口类异常, hwnd 置 0 继续;
    #    浏览器本身没起来(launch 失败)照旧 raise。
    original_launch = BrowserCaptureMethod._launch_browser_async
    if not getattr(original_launch, _MARK_ASYNC, False):

        async def launch_webrtc_tolerant(self):
            try:
                await original_launch(self)
            except Exception as exc:  # noqa: BLE001
                if (self.capture_mode == 'webrtc'
                        and getattr(self, 'browser', None) is not None
                        and getattr(self, 'page', None) is not None
                        and not self.page.is_closed()):
                    logger.warning('browser_stream: webrtc tolerates launch-tail failure '
                                   '(page stays open; page-only capture needs no native '
                                   'window): %s', exc)
                    self.hwnd = 0
                    return
                raise

        launch_webrtc_tolerant._sfw_bs_async = True
        launch_webrtc_tolerant._sfw_original = original_launch
        BrowserCaptureMethod._launch_browser_async = launch_webrtc_tolerant
        steps.append('launch-tolerant:patched')

    # ③' connected 纠偏(.55): 上游 connected() 只看 page 是否存在/未关, 不看开的是什么页。
    #    Edge 里残留旧页面(如失败尝试留下的云鸣潮页)时 do_start 误判"已连接"而跳过
    #    start_browser, 重定向永远没机会执行——页面 URL 与目标串流链接不符时视为未连接,
    #    让 do_start 走 start_browser(由 ③ 的分支纠正导航)。未配置链接时不介入, 上游
    #    云鸣潮网页版形态原样。
    original_connected = BrowserCaptureMethod.connected
    if not getattr(original_connected, _MARK_CONN, False):

        def connected_not_stale(self):
            ok = original_connected(self)
            if not ok:
                return False
            target = browser_stream_url()
            if not target:
                return ok
            try:
                page_url = str(self.page.url or '')
            except Exception:  # noqa: BLE001
                return ok
            if _bs_same_site(page_url, target):
                return True
            logger.info('browser_stream: page %s != target link -> report not connected, '
                        'do_start will re-navigate', page_url)
            return False

        connected_not_stale._sfw_bs_conn = True
        connected_not_stale._sfw_original = original_connected
        BrowserCaptureMethod.connected = connected_not_stale
        steps.append('connected-stale:patched')

    # ④ 串流输入时序：CDP 按压 >= 40ms（跨至少一帧串流），按住的键进释放看护。
    interaction_cls = BrowserInteraction
    original_click = interaction_cls.click
    original_send_key = interaction_cls.send_key
    original_key_down = interaction_cls.send_key_down
    original_key_up = interaction_cls.send_key_up
    if not getattr(interaction_cls, _MARK_INTER, False):

        def _press(down_time):
            return max(float(down_time), MIN_PRESS_SECONDS) if _stream_active() else float(down_time)

        def click(self, x=-1, y=-1, move_back=False, name=None, down_time=0.01, move=True, key="left"):
            return original_click(self, x, y, move_back, name, _press(down_time), move, key)

        def send_key(self, key, down_time=0.02):
            original_send_key(self, key, _press(down_time))

        def send_key_down(self, key):
            original_key_down(self, key)
            if _stream_active():
                _remember_key(_bs_map_key(self, key))

        def send_key_up(self, key):
            _forget_key(_bs_map_key(self, key))
            original_key_up(self, key)

        interaction_cls.click = click
        interaction_cls.send_key = send_key
        interaction_cls.send_key_down = send_key_down
        interaction_cls.send_key_up = send_key_up
        click._sfw_original = original_click
        send_key._sfw_original = original_send_key
        send_key_down._sfw_original = original_key_down
        send_key_up._sfw_original = original_key_up
        setattr(interaction_cls, _MARK_INTER, True)
        steps.append('interaction:patched')

    global _watcher_started
    if not _watcher_started:
        _watcher_started = True
        threading.Thread(target=_start_watcher_lazy, name="sfw-browser-watch-starter",
                         daemon=True).start()
    return ' '.join(steps)


def _bs_map_key(interaction, key) -> str:
    """与 BrowserInteraction._map_key 同口径：拿 CDP key 名做按住表键。"""
    try:
        return interaction._map_key(key)
    except Exception:  # noqa: BLE001
        return str(key)


def unpatch_browser_stream() -> None:
    try:
        from config import config as _app_config
        restore_browser_config(_app_config)
    except Exception:  # noqa: BLE001
        logger.debug('browser config restore skipped', exc_info=True)
    import ok.device.DeviceManager as dm
    for name, marker in (('update_browser_device', _MARK_DEV),):
        current = getattr(dm.DeviceManager, name, None)
        if current is not None and getattr(current, marker, False):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                setattr(dm.DeviceManager, name, restore)
    try:
        from ok.device.capture_methods.browser import BrowserCaptureMethod
        from ok.device.interaction_methods.browser import BrowserInteraction
        current = BrowserCaptureMethod.start_browser
        if getattr(current, _MARK_START, False):
            restore = getattr(current, '_sfw_original', None)
            if restore is not None:
                BrowserCaptureMethod.start_browser = restore
        current_conn = BrowserCaptureMethod.connected
        if getattr(current_conn, _MARK_CONN, False):
            restore_conn = getattr(current_conn, '_sfw_original', None)
            if restore_conn is not None:
                BrowserCaptureMethod.connected = restore_conn
        current_async = BrowserCaptureMethod._launch_browser_async
        if getattr(current_async, _MARK_ASYNC, False):
            restore_async = getattr(current_async, '_sfw_original', None)
            if restore_async is not None:
                BrowserCaptureMethod._launch_browser_async = restore_async
        if getattr(BrowserInteraction, _MARK_INTER, False):
            for attr in ('click', 'send_key', 'send_key_down', 'send_key_up'):
                wrapped = getattr(BrowserInteraction, attr, None)
                restore = getattr(wrapped, '_sfw_original', None) if wrapped else None
                if restore is not None:
                    setattr(BrowserInteraction, attr, restore)
            try:
                delattr(BrowserInteraction, _MARK_INTER)
            except AttributeError:
                pass
    except Exception:  # noqa: BLE001
        logger.debug('unpatch browser capture failed', exc_info=True)
    release_all('uninstall')
    with _held_lock:
        _held_keys.clear()
