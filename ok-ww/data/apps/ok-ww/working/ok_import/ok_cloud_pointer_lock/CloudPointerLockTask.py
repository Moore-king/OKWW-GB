"""OK-WW Plugin: Toggle real vs fake pointer lock for Cloud Wuthering Waves.

Installs a reversible pointer-lock bridge into ``ok.device.capture_methods.browser``
at import time (in memory only, without modifying any official ok-ww file) so the
user can switch live between:
  - ON  (Enabled):  Real browser pointer lock -> smooth 360 camera rotation in open world.
  - OFF (Disabled): Original fake pointer lock -> background CDP automation without OS focus.
"""

from __future__ import annotations

import threading

from ok import Logger, TriggerTask, og

logger = Logger.get_logger(__name__)

# Reversible replacement for ok.device.capture_methods.browser.FAKE_POINTER_LOCK_JS.
# Saves native pointer-lock APIs before wrapping them so mode can be switched live.
REVERSIBLE_POINTER_LOCK_JS = r'''() => {
  if (!window.__okPointerLockBridge) {
    const nativeReq = Element.prototype.requestPointerLock;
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
      // OKWW-GB 适配：初始为 fake（与原版假指针锁定一致），任务开启后由 _sync_now 切到 real
      mode: 'fake',
      setMode(nextMode) {
        const target = nextMode === 'real' ? 'real' : 'fake';
        if (target === 'real') {
          const wasFakeLocked = window.__okFakePointerLock !== null;
          window.__okFakePointerLock = null;
          Element.prototype.requestPointerLock = nativeReq;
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
          Document.prototype.exitPointerLock = fakeExit;
          for (const el of document.querySelectorAll('video, canvas')) {
            if (Object.prototype.hasOwnProperty.call(el, 'requestPointerLock')) {
              el.requestPointerLock = fakeReq;
            }
          }
          bridge.mode = 'fake';
        }
        return bridge.mode;
      },
    };
    window.__okPointerLockBridge = bridge;
    window.__okRequestPointerLock = fakeReq;
  }
  return window.__okPointerLockBridge.setMode(window.__okPointerLockBridge.mode || 'fake');
}'''


_hook_installed = False
_hook_lock = threading.Lock()


def _install_browser_hook() -> bool:
    """Replace FAKE_POINTER_LOCK_JS in memory with the reversible version."""
    global _hook_installed
    with _hook_lock:
        if _hook_installed:
            return True
        try:
            from ok.device.capture_methods import browser as browser_mod
            browser_mod.FAKE_POINTER_LOCK_JS = REVERSIBLE_POINTER_LOCK_JS
            _hook_installed = True
            logger.info('ok_cloud_pointer_lock: reversible pointer-lock bridge installed')
            return True
        except Exception as exc:
            logger.warning(f'ok_cloud_pointer_lock: failed to install browser hook: {exc}')
            return False


_install_browser_hook()


class CloudPointerLockTask(TriggerTask):
    """Toggle switch for Cloud Wuthering Waves real pointer lock vs fake pointer lock."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '云鸣潮真实鼠标锁'
        self.description = (
            '开启：恢复浏览器真实鼠标锁定（大世界可 360° 正常转视角，按 Alt/Esc 呼出鼠标）；\n'
            '关闭：切回原版假指针锁定（适合后台挂机）。支持运行中实时切换，无需重启。'
        )
        self.default_config.update({
            # OKWW-GB 适配：默认关闭（避免装上即被锁鼠标），用户可在任务页自行开启
            '_enabled': False,
            '手动模式恢复菜单光标': True,
        })
        self.config_description.update({
            '手动模式恢复菜单光标': (
                '开启真实鼠标锁时临时关闭「Hide System Cursor」，使按 Alt/Esc 打开菜单时可见鼠标；'
                '关闭开关时自动恢复原设置。'
            ),
        })
        self.trigger_interval = 60.0
        self._applied_page = None
        self._applied_mode = None
        self._saved_hide_cursor = None
        self._watcher_started = False

    def on_create(self):
        super().on_create()
        _install_browser_hook()
        self._start_watcher()
        self._sync_now()

    def enable(self):
        super().enable()
        self._sync_now()

    def disable(self):
        super().disable()
        self._sync_now()

    def run(self):
        # Mode syncing is handled immediately on toggle and by the lightweight watcher thread.
        return False

    def _desired_mode(self) -> str:
        return 'real' if self.enabled else 'fake'

    def _sync_cursor_option(self, mode: str) -> None:
        if not self.config.get('手动模式恢复菜单光标', True):
            return
        try:
            if not getattr(og, 'global_config', None):
                return
            cloud_cfg = og.global_config.get_config('Cloud Game')
            if cloud_cfg is None:
                return
            if mode == 'real':
                if self._saved_hide_cursor is None:
                    self._saved_hide_cursor = bool(cloud_cfg.get('Hide System Cursor', True))
                if cloud_cfg.get('Hide System Cursor', True) is not False:
                    cloud_cfg['Hide System Cursor'] = False
            else:
                if self._saved_hide_cursor is not None:
                    cloud_cfg['Hide System Cursor'] = self._saved_hide_cursor
                    self._saved_hide_cursor = None
        except Exception as exc:
            logger.debug(f'ok_cloud_pointer_lock: cursor option sync skipped: {exc}')

    def _sync_now(self) -> None:
        mode = self._desired_mode()
        self._sync_cursor_option(mode)
        try:
            from ok.device.capture_methods.browser import BrowserCaptureMethod
            manager = getattr(og, 'device_manager', None)
            capture = getattr(manager, 'capture_method', None) if manager else None
            if not isinstance(capture, BrowserCaptureMethod):
                self._applied_page = None
                self._applied_mode = None
                return
            page = getattr(capture, 'page', None)
            if page is None or page.is_closed() or not capture.loop.is_running():
                return
            if self._applied_page is page and self._applied_mode == mode:
                return

            async def _apply():
                if page.is_closed():
                    return None
                has_bridge = await page.evaluate('() => Boolean(window.__okPointerLockBridge)')
                if not has_bridge:
                    await page.evaluate(REVERSIBLE_POINTER_LOCK_JS)
                return await page.evaluate(f"() => window.__okPointerLockBridge.setMode('{mode}')")

            result = capture.run_in_loop(_apply())
            if result == mode:
                self._applied_page = page
                self._applied_mode = mode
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
                if exit_event is not None:
                    if exit_event.wait(0.5):
                        break
                else:
                    import time
                    time.sleep(0.5)
                self._sync_now()

        threading.Thread(target=_watch, name='CloudPointerLockWatch', daemon=True).start()
