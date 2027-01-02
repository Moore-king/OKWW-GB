"""OK-WW Plugin: Hot-switch real vs fake pointer lock for Cloud Wuthering Waves.

Installs a reversible pointer-lock bridge into ``ok.device.capture_methods.browser``
at import time (in memory only, without modifying any official ok-ww file) so the
user can hot-switch live without restarting the cloud game:
  - ON  (Enabled):  Real browser pointer lock -> smooth 360 camera rotation in open world.
  - OFF (Disabled): Original fake pointer lock -> background CDP automation without OS focus.
"""

from __future__ import annotations

import asyncio
import threading

from ok import Logger, TriggerTask, og

logger = Logger.get_logger(__name__)

_CFG_MENU_CURSOR = '手操时显示菜单鼠标'
_LEGACY_CFG_MENU_CURSOR = '手动模式恢复菜单光标'

# Reversible replacement for ok.device.capture_methods.browser.FAKE_POINTER_LOCK_JS.
# Saves native pointer-lock APIs before wrapping them so mode can be hot-switched live.
# Accepts optional args: (desiredMode, restoreCursorNow) or no args when invoked as init script.
REVERSIBLE_POINTER_LOCK_JS = r'''(opts) => {
  if (window.__okPointerLockOff) {
    return 'blocked_by_off';
  }
  const desiredMode = typeof opts === 'string'
    ? opts
    : (opts && typeof opts === 'object' ? opts.mode : undefined);
  const restoreCursorNow = Boolean(opts && typeof opts === 'object' && opts.restoreCursor);

  if (!window.__okPointerLockBridge) {
    const nativeReq = Element.prototype.requestPointerLock;
    const hasHtmlReq = Boolean(
      window.HTMLElement &&
      Object.prototype.hasOwnProperty.call(HTMLElement.prototype, 'requestPointerLock')
    );
    const nativeHtmlReq = hasHtmlReq ? HTMLElement.prototype.requestPointerLock : null;
    const nativeExit = Document.prototype.exitPointerLock;
    const nativeDesc = Object.getOwnPropertyDescriptor(Document.prototype, 'pointerLockElement');

    window.__okFakePointerLock = null;
    const fakeReq = function () {
      if (window.__okFakePointerLock !== this) {
        window.__okFakePointerLock = this;
        document.dispatchEvent(new Event('pointerlockchange'));
      }
      return Promise.resolve();
    };
    const fakeExit = function () {
      if (window.__okFakePointerLock) {
        window.__okFakePointerLock = null;
        document.dispatchEvent(new Event('pointerlockchange'));
      }
    };

    const bridge = {
      mode: 'fake',
      initialized: false,
      setMode(nextMode) {
        const target = nextMode === 'real' ? 'real' : 'fake';
        if (bridge.initialized && bridge.mode === target) {
          if (target === 'fake') {
            for (const el of document.querySelectorAll('video, canvas')) {
              if (Object.prototype.hasOwnProperty.call(el, 'requestPointerLock') &&
                  el.requestPointerLock !== fakeReq) {
                el.requestPointerLock = fakeReq;
              }
            }
          }
          return bridge.mode;
        }
        if (target === 'real') {
          const wasFakeLocked = window.__okFakePointerLock !== null;
          window.__okFakePointerLock = null;
          Element.prototype.requestPointerLock = nativeReq;
          if (hasHtmlReq) {
            HTMLElement.prototype.requestPointerLock = nativeHtmlReq;
          }
          Document.prototype.exitPointerLock = nativeExit;
          if (nativeDesc) {
            Object.defineProperty(Document.prototype, 'pointerLockElement', nativeDesc);
          }
          for (const el of document.querySelectorAll('video, canvas')) {
            if (Object.prototype.hasOwnProperty.call(el, 'requestPointerLock') &&
                el.requestPointerLock === fakeReq) {
              el.requestPointerLock = nativeReq;
            }
          }
          bridge.mode = 'real';
          bridge.initialized = true;
          if (wasFakeLocked) {
            document.dispatchEvent(new Event('pointerlockchange'));
          }
        } else {
          try {
            if (bridge.mode === 'real' && document.pointerLockElement && nativeExit) {
              nativeExit.call(document);
            }
          } catch (e) {}
          Object.defineProperty(Document.prototype, 'pointerLockElement', {
            configurable: true,
            get() { return window.__okFakePointerLock; },
          });
          Element.prototype.requestPointerLock = fakeReq;
          if (hasHtmlReq) {
            HTMLElement.prototype.requestPointerLock = fakeReq;
          }
          Document.prototype.exitPointerLock = fakeExit;
          for (const el of document.querySelectorAll('video, canvas')) {
            if (Object.prototype.hasOwnProperty.call(el, 'requestPointerLock')) {
              el.requestPointerLock = fakeReq;
            }
          }
          bridge.mode = 'fake';
          bridge.initialized = true;
        }
        return bridge.mode;
      },
    };
    window.__okPointerLockBridge = bridge;
    window.__okRequestPointerLock = fakeReq;
  }

  const next = (desiredMode === 'real' || desiredMode === 'fake')
    ? desiredMode
    : (window.__okPointerLockBridge.mode || 'fake');
  const result = window.__okPointerLockBridge.setMode(next);
  if (restoreCursorNow && window.__okWWCursor && typeof window.__okWWCursor.restore === 'function') {
    try {
      window.__okWWCursor.restore();
    } catch (e) {}
  }
  return result;
}'''


_hook_lock = threading.Lock()
_browser_hook_installed = False
_cursor_hook_installed = False
_show_menu_cursor_active = False


def _install_browser_hook() -> bool:
    """Replace FAKE_POINTER_LOCK_JS in memory with the reversible version."""
    global _browser_hook_installed
    with _hook_lock:
        if _browser_hook_installed:
            return True
        try:
            from ok.device.capture_methods import browser as browser_mod
            browser_mod.FAKE_POINTER_LOCK_JS = REVERSIBLE_POINTER_LOCK_JS
            _browser_hook_installed = True
            logger.info('ok_cloud_pointer_lock: reversible pointer-lock bridge installed')
            return True
        except Exception as exc:
            logger.warning(f'ok_cloud_pointer_lock: failed to install browser hook: {exc}')
            return False


def _install_cursor_hook() -> bool:
    """Override Hide System Cursor in memory during manual mode without mutating Cloud Game.json."""
    global _cursor_hook_installed
    with _hook_lock:
        if _cursor_hook_installed:
            return True
        try:
            from src import cloud_input
            orig_enabled = getattr(cloud_input, '_enabled', None)
            if not callable(orig_enabled):
                return False
            if getattr(orig_enabled, '_ok_cloud_pointer_lock_wrapped', False):
                _cursor_hook_installed = True
                return True

            hide_key = getattr(cloud_input, 'KEY_HIDE_CURSOR', 'Hide System Cursor')

            def _wrapped_enabled(key):
                if key == hide_key and _show_menu_cursor_active:
                    return False
                return orig_enabled(key)

            _wrapped_enabled._ok_cloud_pointer_lock_wrapped = True
            cloud_input._enabled = _wrapped_enabled
            _cursor_hook_installed = True
            logger.info('ok_cloud_pointer_lock: menu cursor hook installed')
            return True
        except Exception as exc:
            logger.debug(f'ok_cloud_pointer_lock: cursor hook skipped: {exc}')
            return False


def _run_quietly(capture, coro, timeout: float = 3.0):
    """Run a coroutine on the browser event loop without spamming ERROR logs during navigation."""
    loop = getattr(capture, 'loop', None)
    if loop is None or not loop.is_running():
        coro.close()
        return None
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    try:
        return future.result(timeout=timeout)
    except Exception as exc:
        logger.debug(f'ok_cloud_pointer_lock: browser eval skipped: {exc}')
        return None


_install_browser_hook()
_install_cursor_hook()


class CloudPointerLockTask(TriggerTask):
    """Hot-switch between real pointer lock (manual play) and fake pointer lock (background)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '视角热切换（免重启）'
        self.description = (
            '开启：手操模式（真实鼠标锁，大世界可 360° 正常转视角）\n'
            '关闭：挂机模式（假鼠标锁，后台自动任务不抢鼠标）\n'
            '支持游戏中随时切换，无需重启云鸣潮；请保持云游戏「锁定鼠标模式」为默认的「伪锁定（旧）」。'
        )
        self.default_config.update({
            # OKWW-GB 适配：默认关闭（避免装上即被锁鼠标），用户可在任务页自行开启
            '_enabled': False,
            _CFG_MENU_CURSOR: True,
        })
        self.config_description.update({
            _CFG_MENU_CURSOR: (
                '开启手操模式时，按 Alt / Esc 打开菜单、地图或背包可正常看到鼠标，关闭后自动恢复隐藏。'
            ),
        })
        self.trigger_interval = 60.0
        self._sync_lock = threading.Lock()
        self._wake_event = threading.Event()
        self._applied_token = None
        self._applied_mode = None
        self._warned_off_page = None
        self._watcher_started = False

    def on_create(self):
        super().on_create()
        _install_browser_hook()
        _install_cursor_hook()
        if _LEGACY_CFG_MENU_CURSOR in self.config and _CFG_MENU_CURSOR not in self.config:
            self.config[_CFG_MENU_CURSOR] = bool(self.config[_LEGACY_CFG_MENU_CURSOR])
        self._update_cursor_override()
        self._start_watcher()
        self._request_sync()

    def enable(self):
        super().enable()
        self._update_cursor_override()
        self._request_sync()

    def disable(self):
        super().disable()
        self._update_cursor_override()
        self._request_sync()

    def run(self):
        # Mode syncing is handled asynchronously by the lightweight watcher thread.
        return False

    def _desired_mode(self) -> str:
        return 'real' if self.enabled else 'fake'

    def _should_show_menu_cursor(self, mode: str | None = None) -> bool:
        target = self._desired_mode() if mode is None else mode
        return target == 'real' and bool(self.config.get(_CFG_MENU_CURSOR, True))

    def _update_cursor_override(self, mode: str | None = None) -> bool:
        global _show_menu_cursor_active
        want_show = self._should_show_menu_cursor(mode)
        _show_menu_cursor_active = want_show
        return want_show

    def _request_sync(self) -> None:
        self._wake_event.set()

    @staticmethod
    def _page_token(capture, page):
        epoch = getattr(capture, 'pointer_lock_epoch', 0)
        loaded_count = len(getattr(page, '_loaded', ()) or ())
        return (page, epoch, loaded_count)

    @staticmethod
    def _is_capture_ready(capture, page) -> bool:
        if page is None or page.is_closed():
            return False
        loop = getattr(capture, 'loop', None)
        if loop is None or not loop.is_running():
            return False
        if getattr(page, 'main_frame', None) is None:
            return False
        # Wait until _launch_browser_async finishes navigation & window attach (or WebRTC mode).
        if getattr(capture, 'capture_mode', 'wgc') != 'webrtc' and not getattr(capture, 'hwnd', 0):
            return False
        return True

    def _sync_now(self) -> None:
        with self._sync_lock:
            mode = self._desired_mode()
            show_menu_cursor = self._update_cursor_override(mode)
            try:
                from ok.device.capture_methods.browser import BrowserCaptureMethod
                manager = getattr(og, 'device_manager', None)
                capture = getattr(manager, 'capture_method', None) if manager else None
                if not isinstance(capture, BrowserCaptureMethod):
                    self._applied_token = None
                    self._applied_mode = None
                    self._warned_off_page = None
                    return

                page = getattr(capture, 'page', None)
                if not self._is_capture_ready(capture, page):
                    return

                if getattr(capture, 'pointer_lock_mode', None) == 'off':
                    if self._warned_off_page is not page:
                        self._warned_off_page = page
                        logger.warning(
                            'ok_cloud_pointer_lock: 当前云游戏「锁定鼠标模式」为绝对坐标，'
                            '请在设置中改为默认的「伪锁定（旧）」并重启浏览器以启用热切换'
                        )
                    return

                token = self._page_token(capture, page)
                if self._applied_token == token and self._applied_mode == mode:
                    return

                payload = {'mode': mode, 'restoreCursor': show_menu_cursor}

                async def _apply():
                    if page.is_closed():
                        return None
                    main_frame = getattr(page, 'main_frame', None)
                    if main_frame is None or main_frame.is_detached():
                        return None
                    main_result = await main_frame.evaluate(REVERSIBLE_POINTER_LOCK_JS, payload)
                    for frame in list(getattr(page, 'frames', ()) or ()):
                        if frame is main_frame or frame.is_detached():
                            continue
                        try:
                            await frame.evaluate(REVERSIBLE_POINTER_LOCK_JS, payload)
                        except Exception:
                            pass
                    return main_result

                result = _run_quietly(capture, _apply())
                if result == 'blocked_by_off':
                    if self._warned_off_page is not page:
                        self._warned_off_page = page
                        logger.warning(
                            'ok_cloud_pointer_lock: 检测到页面已禁用指针锁定（绝对坐标模式），'
                            '请将云游戏「锁定鼠标模式」改为「伪锁定（旧）」并重启浏览器'
                        )
                    return
                if result == mode:
                    self._applied_token = token
                    self._applied_mode = mode
                    self._warned_off_page = None
                    logger.info(f'ok_cloud_pointer_lock: switched cloud pointer lock -> {mode}')
            except Exception as exc:
                logger.debug(f'ok_cloud_pointer_lock: sync failed: {exc}')

    def _start_watcher(self) -> None:
        if self._watcher_started:
            return
        self._watcher_started = True
        exit_event = getattr(og, 'exit_event', None)

        def _watch():
            while True:
                if exit_event is not None and exit_event.is_set():
                    break
                woken = self._wake_event.wait(0.5)
                if woken:
                    self._wake_event.clear()
                if exit_event is not None and exit_event.is_set():
                    break
                self._sync_now()

        threading.Thread(target=_watch, name='CloudPointerLockWatch', daemon=True).start()
