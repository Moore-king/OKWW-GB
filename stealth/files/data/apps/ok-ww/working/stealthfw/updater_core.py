"""独立更新窗口的核心流程（无界面，stdlib + 包内 pyappify 快照）。

由 ``updater_gui.py``（Tk 窗口）、应用内「关于 → 应用更新」与根目录
``OKWW-GB一键更新.cmd`` 共用：

1. 准备：读当前安装清单，确定目标版本，生成下载计划（ranged 增量优先，失败退整包）；
2. 下载：带取消与进度回调（已下载/总量/速度），多个源依次尝试；
3. 校验：完整性/增量基准检查；
4. 安装：调 ``.update/package_apply.py``（备份→替换→逐文件 sha256 校验→失败回滚），
   读它写出的进度文件（阶段/已完成文件数/总数）转成界面事件；
5. 启动：用官方 ``OKWW-GB 启动.cmd`` 拉起新版本（保留 seed 轮换/影子对账），
   并带上 PYAPPIFY_RESTART_* 环境变量让「更新成功」页照常出现。

这个模块会被应用复制到 ``<app>/.update/updater_core.py`` 独立运行；它只依赖标准库和
``.update/lib/pyappify`` 快照，不 import ``stealthfw``/``ok``，避免更新替换文件时被破坏。
"""
from __future__ import annotations

import ctypes
import hashlib
import importlib
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UPDATE_DIR_NAME = ".update"
REQUEST_FILE = "updater-request.json"
STATUS_FILE = "updater-status.json"
RESULT_FILE = "updater-result.json"
EVENTS_FILE = "updater-events.jsonl"
UPDATER_LOG = "updater.log"
APPLY_PROGRESS_FILE = "apply-progress.json"
APPLY_JOB_FILE = "package-job.json"
APPLY_LOG = "update.log"

STAGE_ORDER = ("prepare", "download", "verify", "apply", "launch")
STAGE_WEIGHTS = {"prepare": 5, "download": 45, "verify": 5, "apply": 35, "launch": 10}
STAGE_BASE = {}
_acc = 0
for _stage in STAGE_ORDER:
    STAGE_BASE[_stage] = _acc
    _acc += STAGE_WEIGHTS[_stage]

SOURCE_LABELS = {"github": "GitHub", "http": "镜像源", "mirrorchyan": "MirrorChyan"}
LAUNCHER_NAME = "OKWW-GB 启动.cmd"
DOWNLOAD_CHUNK = 256 * 1024

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
DETACHED_PROCESS = 0x00000008 if os.name == "nt" else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if os.name == "nt" else 0


class UpdateError(RuntimeError):
    """更新过程中可向用户解释的错误。"""


class Cancelled(UpdateError):
    """用户取消（仅允许在准备/下载阶段）。"""


class AlreadyLatest(UpdateError):
    """急修入口检查后发现已是最新版本。"""

    def __init__(self, current):
        super().__init__("当前已是最新版本")
        self.current = current


class ApplyFailed(UpdateError):
    """package_apply 返回失败；rolled_back 表示旧版本文件是否已完整恢复。"""

    def __init__(self, message, detail="", rolled_back=False):
        super().__init__(message)
        self.detail = detail
        self.rolled_back = bool(rolled_back)


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def write_json_atomic(path, data):
    path = str(path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.flush()
        try:
            os.fsync(handle.fileno())
        except OSError:
            pass
    os.replace(tmp, path)


def update_dir_for(app_dir):
    return Path(os.path.abspath(app_dir)) / UPDATE_DIR_NAME


def find_install_root(app_dir):
    """安装根：含官方 ``OKWW-GB 启动.cmd`` 的目录；找不到返回 None。"""
    current = Path(os.path.abspath(app_dir))
    for candidate in [current, *current.parents][:6]:
        if (candidate / LAUNCHER_NAME).is_file():
            return candidate
    return None


def _source_label(source, url=""):
    label = SOURCE_LABELS.get(str(source), str(source))
    host = ""
    try:
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
    except Exception:
        host = ""
    if host.endswith("github.com") or "githubusercontent" in host:
        return "GitHub"
    if "cnb.cool" in host:
        return "CNB 镜像"
    if "atomgit.com" in host:
        return "AtomGit 镜像"
    return label


def _mutex_name(app_dir):
    digest = hashlib.md5(os.path.normcase(os.path.abspath(app_dir)).encode("utf-8")).hexdigest()[:16]
    return f"OKWWGB_Updater_{digest}"


def acquire_updater_lock(app_dir):
    """单实例锁；返回句柄（非 Windows 返回 True），已被占用返回 None。"""
    if os.name != "nt":
        return True
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.GetLastError.restype = ctypes.c_ulong
    handle = kernel32.CreateMutexW(None, False, _mutex_name(app_dir))
    if not handle:
        return True
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return None
    return handle


def updater_running(app_dir):
    if os.name != "nt":
        return False
    handle = acquire_updater_lock(app_dir)
    if handle is None:
        return True
    release_updater_lock(handle)
    return False


def release_updater_lock(handle):
    if handle and handle is not True and os.name == "nt":
        try:
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass


def _relaunch_info():
    original = getattr(sys, "orig_argv", None) or [sys.executable] + sys.argv
    return {
        "argv": [sys.executable] + list(original[1:]),
        "cwd": os.getcwd(),
        "pythonpath": os.environ.get("PYTHONPATH"),
    }


def prepare_updater_files(app_dir):
    """把 updater_gui/updater_core 复制到 ``.update``，返回 (.update, gui 脚本路径)。"""
    update_dir = update_dir_for(app_dir)
    update_dir.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve().parent
    for name in ("updater_gui.py", "updater_core.py"):
        source = here / name
        target = update_dir / name
        if source.is_file() and source.resolve() != target.resolve():
            shutil.copy2(source, target)
    return update_dir, update_dir / "updater_gui.py"


def build_request(app_dir, target_version, previous_version=None, mode="in-app",
                  pid=None, source=None):
    app_dir = os.path.abspath(app_dir)
    request = {
        "format": 1,
        "mode": mode,
        "app_dir": app_dir,
        "target_version": str(target_version) if target_version else None,
        "previous_version": str(previous_version) if previous_version else None,
        "pid": int(pid) if pid else 0,
        "relaunch": _relaunch_info(),
        "created_at": time.time(),
    }
    if source:
        request["source"] = source
    return request


def launch_updater_process(app_dir, request_path, headless=False):
    """启动独立更新窗口进程（pythonw 无控制台）。"""
    app_dir = os.path.abspath(app_dir)
    update_dir = update_dir_for(app_dir)
    pythonw = Path(app_dir) / "python" / "pythonw.exe"
    python_exe = pythonw if pythonw.is_file() else Path(sys.executable)
    command = [str(python_exe), "-I", str(update_dir / "updater_gui.py"),
               "--job", str(request_path)]
    if headless or os.environ.get("OKWW_GB_UPDATER_HEADLESS") == "1":
        command.append("--headless")
    env = os.environ.copy()
    env["PYAPPIFY_PACKAGE_DIR"] = app_dir
    env.setdefault("PYTHONIOENCODING", "utf-8")
    flags = 0
    if os.name == "nt":
        flags = CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS
    return subprocess.Popen(command, cwd=str(update_dir), env=env, close_fds=True,
                            creationflags=flags)


def prepare_update(app_dir, target_version, previous_version=None, mode="in-app",
                   pid=None, source=None):
    """应用内/脚本调用：写请求 + 复制脚本 + 拉起更新窗口；返回 (Popen, request_path)。"""
    app_dir = os.path.abspath(app_dir)
    update_dir, _gui = prepare_updater_files(app_dir)
    request = build_request(app_dir, target_version, previous_version, mode=mode,
                           pid=pid, source=source)
    request_path = update_dir / REQUEST_FILE
    write_json_atomic(request_path, request)
    proc = launch_updater_process(app_dir, request_path)
    return proc, request_path


def launch_installed_app(app_dir, version=None, previous_version=None, notes=None,
                         fallback_relaunch=None, log=None):
    """启动（或重启）OKWW-GB。

    优先走安装根的官方启动器 ``OKWW-GB 启动.cmd``（保证 seed 轮换/影子对账/根级文件）；
    测试可用环境变量 ``OKWW_GB_UPDATER_LAUNCH_JSON``（JSON 数组）替换启动命令。
    """
    app_dir = os.path.abspath(app_dir)
    env = os.environ.copy()
    env["PYAPPIFY_PACKAGE_DIR"] = app_dir
    if version:
        env["PYAPPIFY_RESTART_DIR"] = app_dir
        env["PYAPPIFY_APP_VERSION"] = str(version)
        env["PYAPPIFY_APP_STARTING_VERSION"] = str(previous_version or version)
        env["PYAPPIFY_UPDATE_NOTE"] = (
            json.dumps(list(notes or []), ensure_ascii=False) if notes else ""
        )
    else:
        env.pop("PYAPPIFY_RESTART_DIR", None)
        env.pop("PYAPPIFY_UPDATE_NOTE", None)

    override = (os.environ.get("OKWW_GB_UPDATER_LAUNCH_JSON") or "").strip()
    if override:
        argv = json.loads(override)
        if not isinstance(argv, list) or not argv:
            raise UpdateError("OKWW_GB_UPDATER_LAUNCH_JSON 不是非空 JSON 数组")
        return subprocess.Popen([str(part) for part in argv], cwd=app_dir, env=env,
                                close_fds=True)

    root = find_install_root(app_dir)
    if root is not None:
        launcher = root / LAUNCHER_NAME
        command = [os.environ.get("ComSpec", "cmd.exe"), "/c", str(launcher)]
        flags = 0
        if os.name == "nt":
            flags = CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        return subprocess.Popen(command, cwd=str(root), env=env, close_fds=True,
                                creationflags=flags)

    # 兜底：按原命令（影子宿主/启动参数）重开
    info = fallback_relaunch or {}
    argv = info.get("argv")
    if not argv:
        raise UpdateError("找不到官方启动器，也没有可用的重启命令")
    for key in ("PYAPPIFY_APP_VERSION", "PYAPPIFY_APP_STARTING_VERSION",
                "PYAPPIFY_UPDATE_NOTE"):
        if version:
            env[key] = {
                "PYAPPIFY_APP_VERSION": str(version),
                "PYAPPIFY_APP_STARTING_VERSION": str(previous_version or version),
                "PYAPPIFY_UPDATE_NOTE": env.get("PYAPPIFY_UPDATE_NOTE", ""),
            }[key]
    pythonpath = info.get("pythonpath")
    if pythonpath is None:
        env.pop("PYTHONPATH", None)
    else:
        env["PYTHONPATH"] = pythonpath
    flags = CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    return subprocess.Popen([str(part) for part in argv], cwd=info.get("cwd"), env=env,
                            close_fds=True, creationflags=flags)


class UpdateSession:
    """一次更新会话（准备 → 下载 → 校验 → 安装 → 启动）。"""

    def __init__(self, request, emit_callback=None, cancel_event=None, update_dir=None):
        self.request = dict(request or {})
        self.app_dir = os.path.abspath(self.request.get("app_dir") or "")
        if not self.app_dir or not os.path.isdir(self.app_dir):
            raise UpdateError("找不到安装目录：%s" % self.request.get("app_dir"))
        self.update_dir = Path(update_dir or update_dir_for(self.app_dir))
        self.update_dir.mkdir(parents=True, exist_ok=True)
        self.emit_callback = emit_callback
        self.cancel_event = cancel_event or threading.Event()
        self.previous_version = self.request.get("previous_version")
        self.current_version = self.previous_version
        self.target_version = self.request.get("target_version")
        self.notes = []
        self.package = None
        self._pu = self._pr = None
        self._state = "running"
        self._overall = 0.0
        self._dl = None
        self._events_path = str(self.update_dir / EVENTS_FILE)
        self._status_path = str(self.update_dir / STATUS_FILE)
        self._result_path = str(self.update_dir / RESULT_FILE)
        try:
            open(self._events_path, "w", encoding="utf-8").close()
        except OSError:
            pass
        self.log = self._make_logger()

    def _make_logger(self):
        logger = logging.getLogger("okww.updater")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        for handler in list(logger.handlers):
            try:
                logger.removeHandler(handler)
                handler.close()
            except Exception:
                pass
        try:
            handler = logging.FileHandler(str(self.update_dir / UPDATER_LOG), mode="w",
                                          encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
        except OSError:
            logger.addHandler(logging.NullHandler())
        return logger

    # ---- events / status ---------------------------------------------------

    def _emit(self, stage, percent=None, message="", detail="", force=False):
        event = {
            "stage": stage,
            "percent": None if percent is None else round(max(0.0, min(100.0, float(percent))), 1),
            "overall": round(self._overall, 1),
            "message": message or "",
            "detail": detail or "",
            "current_version": self.current_version,
            "target_version": self.target_version,
            "state": self._state,
            "time": round(time.time(), 3),
        }
        if stage in STAGE_BASE:
            if stage == "done":
                self._overall = 100.0
            if percent is not None:
                candidate = STAGE_BASE[stage] + STAGE_WEIGHTS[stage] * event["percent"] / 100.0
                self._overall = max(self._overall, min(100.0, candidate))
            elif stage == "prepare":
                self._overall = max(self._overall, STAGE_BASE[stage])
            event["overall"] = round(self._overall, 1)
        elif stage in ("done", "latest"):
            self._overall = 100.0
            event["overall"] = 100.0
        elif stage == "error":
            event["state"] = "error"
        elif stage == "cancelled":
            event["state"] = "cancelled"
        try:
            with open(self._events_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        except OSError:
            pass
        try:
            write_json_atomic(self._status_path, event)
        except OSError:
            pass
        if self.emit_callback is not None:
            try:
                self.emit_callback(dict(event))
            except Exception:
                pass
        return event

    def _write_result(self, result):
        state = result.get("status", "error")
        self._state = state
        payload = dict(result)
        payload.setdefault("version", self.target_version)
        payload.setdefault("previous_version", self.current_version)
        payload.setdefault("update_dir", str(self.update_dir))
        payload.setdefault("log", str(self.update_dir / UPDATER_LOG))
        try:
            write_json_atomic(self._result_path, payload)
        except OSError:
            pass
        status = {
            "stage": state if state in ("error", "done", "cancelled", "latest") else "done",
            "percent": 100.0 if state == "success" else None,
            "overall": self._overall if state != "success" else 100.0,
            "message": payload.get("message", ""),
            "detail": payload.get("detail", ""),
            "current_version": self.current_version,
            "target_version": self.target_version,
            "state": state,
            "result": payload,
            "time": round(time.time(), 3),
        }
        if state == "success":
            status["stage"] = "done"
        elif state == "error":
            status["stage"] = "error"
        try:
            write_json_atomic(self._status_path, status)
        except OSError:
            pass

    # ---- runtime / context -------------------------------------------------

    def _snapshot_pyappify(self):
        source = Path(self.app_dir) / "working" / "pyappify"
        if not source.is_dir():
            raise UpdateError("找不到 pyappify 更新组件：%s" % source)
        lib = self.update_dir / "lib"
        target = lib / "pyappify"
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        lib.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
        lib_str = str(lib)
        if lib_str in sys.path:
            sys.path.remove(lib_str)
        sys.path.insert(0, lib_str)
        for name in list(sys.modules):
            if name == "pyappify" or name.startswith("pyappify."):
                sys.modules.pop(name, None)
        self._pu = importlib.import_module("pyappify.package_update")
        self._pr = importlib.import_module("pyappify.package_range")

    def _check_cancel(self):
        if self.cancel_event.is_set():
            raise Cancelled("已取消更新")

    def _prepare_context(self):
        self._emit("prepare", 0, "正在准备更新…")
        self._check_cancel()
        self._snapshot_pyappify()
        try:
            self.package = self._pu.read_package(self.app_dir)
        except Exception as error:
            raise UpdateError("读取安装清单失败：%s" % error)
        self.current_version = self.package.get("version") or self.previous_version
        self.previous_version = self.current_version
        if not self.target_version:
            self._emit("prepare", 10, "正在检查最新版本…")
            try:
                entries = self._pu.get_version_list(release_only=True, timeout=45,
                                                    exit_event=self.cancel_event)
            except InterruptedError:
                raise Cancelled("已取消更新")
            except Exception as error:
                raise UpdateError("检查更新失败：%s" % error)
            newer = next((item for item in entries if item.get("relation") == "newer"), None)
            if newer is None:
                raise AlreadyLatest(self.current_version)
            self.target_version = str(newer.get("version"))
            self.notes = list(newer.get("update_note") or [])
        self._check_cancel()
        if self.target_version == self.current_version:
            raise AlreadyLatest(self.current_version)
        self._emit("prepare", 35, "正在获取更新信息…",
                   detail="%s → %s" % (self.current_version, self.target_version))
        try:
            plan, notes = self._pu._package_plan(self.app_dir, self.package,
                                                 self.target_version, timeout=45)
        except InterruptedError:
            raise Cancelled("已取消更新")
        except Exception as error:
            raise UpdateError("获取更新信息失败：%s" % error)
        if notes and not self.notes:
            self.notes = list(notes)
        if not plan:
            raise UpdateError("没有可用的更新包")
        self._check_cancel()
        self._emit("prepare", 100, "更新信息已就绪",
                   detail="%s → %s" % (self.current_version, self.target_version))
        return plan

    # ---- download ----------------------------------------------------------

    def _begin_download(self):
        self._dl = {"start": time.monotonic(), "last_time": time.monotonic(),
                    "last_done": 0, "last_emit": 0.0, "speed": 0.0, "label": "",
                    "total": 0}

    def _on_download_bytes(self, done, total, label, force=False):
        state = self._dl or {}
        now = time.monotonic()
        start = state.get("start", now)
        last_time = state.get("last_time", now)
        last_done = state.get("last_done", 0)
        if now - last_time >= 0.15:
            speed = (done - last_done) / max(now - last_time, 1e-3)
            state["speed"] = speed if state.get("speed") in (None, 0) else (
                0.65 * state.get("speed", 0) + 0.35 * speed)
            state["last_time"], state["last_done"] = now, done
        state["total"] = total or state.get("total") or 0
        if not force and now - state.get("last_emit", 0.0) < 0.08:
            return
        state["last_emit"] = now
        total = state["total"]
        speed = state.get("speed", 0.0)
        mb = 1024.0 * 1024.0
        if total and total > 0:
            percent = min(100.0, done * 100.0 / total)
            detail = "%.1f MB / %.1f MB" % (done / mb, total / mb)
            if speed > 0:
                detail += " · %.1f MB/s" % (speed / mb)
                remaining = max(0.0, (total - done) / speed)
                if remaining >= 1 and remaining < 3600:
                    detail += " · 剩余约 %d 秒" % int(round(remaining))
        else:
            percent = None
            detail = "已下载 %.1f MB" % (done / mb)
            if speed > 0:
                detail += " · %.1f MB/s" % (speed / mb)
        detail += " · 来源：%s" % (label or "更新源")
        self._emit("download", percent, "正在下载更新包…", detail=detail)

    def _download_file(self, url, target, sha256, size_hint, label):
        target = Path(target)
        partial = Path(str(target) + ".part")
        for stale in (partial,):
            try:
                if stale.exists():
                    stale.unlink()
            except OSError:
                pass
        digest = hashlib.sha256()
        done = 0
        user_agent = self._pu._user_agent()
        self._begin_download()
        self._dl["label"] = label
        self._emit("download", 0, "正在下载更新包…",
                   detail="来源：%s" % label)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": user_agent})
            with urllib.request.urlopen(request, timeout=60) as response:
                total = int(response.headers.get("Content-Length") or 0) or (size_hint or 0)
                self._dl["total"] = total
                with open(partial, "wb") as output:
                    while True:
                        self._check_cancel()
                        chunk = response.read(DOWNLOAD_CHUNK)
                        if not chunk:
                            break
                        output.write(chunk)
                        digest.update(chunk)
                        done += len(chunk)
                        self._on_download_bytes(done, total or None, label)
            self._check_cancel()
            if sha256 and digest.hexdigest().lower() != str(sha256).lower():
                raise UpdateError("更新包 sha256 校验不通过")
            os.replace(partial, target)
            self._on_download_bytes(done, self._dl.get("total") or done, label, force=True)
        except InterruptedError:
            raise Cancelled("已取消更新")
        except BaseException:
            try:
                if partial.exists():
                    partial.unlink()
            except OSError:
                pass
            raise

    def _obtain_package(self, plan):
        errors = []
        for url, sha256, kind, source, size in plan:
            self._check_cancel()
            label = _source_label(source, url)
            self.log.info("trying %s package from %s (%s)", kind, source, url)
            target = None
            try:
                if kind == "ranged":
                    target = self.update_dir / "incremental.zip"
                    for stale in (target, Path(str(target) + ".part")):
                        if stale.exists():
                            stale.unlink()
                    self._begin_download()
                    self._dl["label"] = label
                    self._emit("download", 0, "正在下载更新包…",
                               detail="来源：%s · 正在读取更新包索引…" % label)
                    progress = lambda fetched, total: self._on_download_bytes(
                        fetched, total, label)
                    try:
                        result = self._pr.build_incremental(
                            url, size, self.package, self.target_version, str(target),
                            90, self._pu._user_agent(), exit_event=self.cancel_event,
                            log=self.log, progress=progress)
                    except InterruptedError:
                        raise Cancelled("已取消更新")
                    self.log.info("ranged download fetched %.1f MB in %d requests",
                                  result.get("fetched", 0) / 1024.0 / 1024.0,
                                  result.get("requests", 0))
                    if not target.is_file():
                        raise UpdateError("增量包没有生成")
                    fetched_bytes = int(result.get("fetched") or 0)
                    if fetched_bytes:
                        self._on_download_bytes(fetched_bytes, fetched_bytes, label, force=True)
                    kind_out = "incremental"
                elif kind == "incremental":
                    target = self.update_dir / "incremental.zip"
                    self._download_file(url, target, sha256, size, label)
                    kind_out = "incremental"
                else:
                    target = self.update_dir / "full.zip"
                    self._download_file(url, target, sha256, size, label)
                    kind_out = "full"
                self._emit("download", 100, "更新包下载完成",
                           detail="来源：%s" % label)
                self._check_cancel()
                # 校验更新包
                self._emit("verify", 0, "正在校验更新包…",
                           detail="检查文件完整性")
                if kind_out == "incremental":
                    try:
                        fits = self._pu._fits_installed(self.app_dir, self.package,
                                                        str(target), self.target_version)
                    except Exception as error:
                        raise UpdateError("增量包校验失败：%s" % error)
                    if not fits:
                        raise UpdateError("增量包与当前安装不匹配")
                    detail = "增量包校验通过，仅替换有变化的文件"
                else:
                    detail = "完整包校验通过"
                self._emit("verify", 100, "更新包校验通过", detail=detail)
                return {"path": target, "kind": kind_out, "source": source,
                        "label": label, "url": url}
            except Cancelled:
                for stale in filter(None, (target, Path(str(target) + ".part") if target else None)):
                    try:
                        stale.unlink()
                    except OSError:
                        pass
                raise
            except Exception as error:
                self.log.warning("package attempt failed (%s/%s): %s", kind, source, error)
                errors.append("%s %s：%s" % (label, kind, error))
                if target is not None:
                    for stale in (target, Path(str(target) + ".part")):
                        try:
                            if stale.exists():
                                stale.unlink()
                        except OSError:
                            pass
                continue
        raise UpdateError("更新包下载失败：%s" % ("；".join(errors[-3:]) or "没有可用的更新源"))

    # ---- apply -------------------------------------------------------------

    def _apply_package(self, choice):
        self._check_cancel()
        snapshot_apply = self.update_dir / "lib" / "pyappify" / "package_apply.py"
        if not snapshot_apply.is_file():
            raise UpdateError("找不到更新应用器")
        apply_script = self.update_dir / "package_apply.py"
        shutil.copyfile(snapshot_apply, apply_script)
        progress_path = self.update_dir / APPLY_PROGRESS_FILE
        try:
            if progress_path.exists():
                progress_path.unlink()
        except OSError:
            pass
        job = {
            "app_dir": self.app_dir,
            "version": self.target_version,
            "previous_version": self.current_version,
            "repair": False,
            "package_path": str(choice["path"]),
            "kind": choice["kind"],
            "full_fallback": None,
            "update_note": self.notes or [],
            "pid": int(self.request.get("pid") or 0),
            "exit_timeout": int(self.request.get("exit_timeout") or 8),
            "relaunch": {},
            "cleanup": [str(choice["path"])],
            "progress_file": str(progress_path),
            "no_close_delay": True,
        }
        job_path = self.update_dir / APPLY_JOB_FILE
        write_json_atomic(job_path, job)
        flags = 0
        if os.name == "nt":
            flags = CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        command = [sys.executable, "-I", str(apply_script), str(job_path)]
        self.log.info("starting applier: %s", command)
        proc = subprocess.Popen(command, cwd=str(self.update_dir),
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, close_fds=True,
                                creationflags=flags)
        self._emit("apply", 0, "正在等待主程序退出…",
                   detail="程序退出后开始替换文件")
        last_progress = None
        last_percent = 0.0
        deadline = time.monotonic() + 900
        while proc.poll() is None:
            if time.monotonic() > deadline:
                try:
                    proc.kill()
                except OSError:
                    pass
                raise ApplyFailed("更新超时", "安装进程长时间没有结束，已终止并保留旧版本")
            data = read_json(progress_path) if progress_path.is_file() else None
            if data and data != last_progress:
                last_progress = data
                stage = data.get("stage")
                message = data.get("message") or ""
                done = data.get("done")
                total = data.get("total")
                if stage == "apply" and total:
                    try:
                        percent = min(99.0, float(done or 0) * 100.0 / float(total))
                    except (TypeError, ValueError, ZeroDivisionError):
                        percent = 0.0
                    last_percent = max(last_percent, percent)
                    self._emit("apply", last_percent, "正在替换文件…",
                               detail="已处理 %s/%s 个文件" % (done, total))
                elif stage == "verify":
                    self._emit("apply", 99, "正在校验新文件…",
                               detail="逐个核对文件哈希")
                elif stage == "rollback":
                    self._emit("apply", last_percent, "更新失败，正在恢复旧版本…",
                               detail=message or "请稍候")
                elif stage == "stopping":
                    self._emit("apply", 0, "正在等待主程序退出…",
                               detail="程序退出后开始替换文件")
                elif stage == "done":
                    pass
            time.sleep(0.06)
        returncode = proc.wait()
        data = read_json(progress_path) if progress_path.is_file() else {}
        data = data or {}
        if returncode == 0 and data.get("result") == "success":
            self._emit("apply", 100, "文件替换完成", detail="新版本文件已就绪")
            return
        if not data.get("result"):
            raise ApplyFailed("更新程序异常退出，请查看日志后重试",
                              "日志：%s" % (self.update_dir / APPLY_LOG),
                              rolled_back=False)
        rolled_back = bool(data.get("rolled_back"))
        tail = data.get("message") or ""
        detail = "日志：%s" % (self.update_dir / APPLY_LOG)
        if tail:
            detail = "%s（%s）" % (detail, tail)
        if rolled_back:
            raise ApplyFailed("更新未完成，已自动恢复旧版本", detail, rolled_back=True)
        raise ApplyFailed("更新失败：恢复旧版本时出现问题，请查看日志或重新下载完整包",
                          detail, rolled_back=False)

    def _launch(self):
        self._emit("launch", 0, "正在启动 OKWW-GB…", detail="通过官方启动器打开新版本")
        try:
            launch_installed_app(
                self.app_dir, version=self.target_version,
                previous_version=self.current_version, notes=self.notes,
                fallback_relaunch=self.request.get("relaunch"), log=self.log)
        except Exception as error:
            self.log.exception("launch failed")
            raise UpdateError("更新完成，但自动启动失败：%s" % error) from error
        self._emit("launch", 100, "已启动 OKWW-GB", detail="更新完成")

    # ---- run ---------------------------------------------------------------

    def run(self):
        choice = None
        try:
            self._state = "running"
            plan = self._prepare_context()
            choice = self._obtain_package(plan)
            self._apply_package(choice)
            try:
                self._launch()
            except UpdateError as error:
                result = {
                    "status": "error", "updated": True, "rolled_back": False,
                    "message": "更新完成，但自动启动失败",
                    "detail": str(error),
                    "version": self.target_version,
                    "previous_version": self.current_version,
                }
                self._state = "error"
                self._emit("error", None, result["message"], detail=result["detail"])
                self._write_result(result)
                return result
            self._state = "success"
            self._emit("done", 100, "更新完成，正在启动新版本…",
                       detail="%s → %s" % (self.current_version, self.target_version))
            result = {
                "status": "success",
                "message": "更新完成",
                "detail": "%s → %s" % (self.current_version, self.target_version),
                "version": self.target_version,
                "previous_version": self.current_version,
                "package": choice["kind"],
                "source": choice["source"],
            }
            self.log.info("update success: %s -> %s (%s)", self.current_version,
                          self.target_version, choice["kind"])
            self._write_result(result)
            return result
        except AlreadyLatest as error:
            self._state = "latest"
            result = {
                "status": "latest",
                "message": "当前已是最新版本",
                "detail": "当前版本 %s，无需更新。" % error.current,
                "version": error.current,
                "previous_version": error.current,
            }
            self._emit("latest", 100, result["message"], detail=result["detail"])
            self._write_result(result)
            return result
        except Cancelled as error:
            self.log.info("update cancelled: %s", error)
            self._state = "cancelled"
            result = {
                "status": "cancelled",
                "message": "已取消更新",
                "detail": "当前版本未改动。",
                "version": self.current_version,
                "previous_version": self.current_version,
            }
            self._emit("cancelled", None, result["message"], detail=result["detail"])
            self._write_result(result)
            return result
        except Exception as error:
            self.log.exception("update failed")
            self._state = "error"
            if isinstance(error, ApplyFailed):
                message, detail, rolled = str(error), error.detail, error.rolled_back
            else:
                message = "更新失败"
                detail = str(error) or type(error).__name__
                rolled = False
            # 主信息保持简短，具体原因放到第二行（太长会截断，完整内容在日志）
            result = {
                "status": "error",
                "message": message,
                "detail": detail,
                "rolled_back": rolled,
                "version": self.current_version,
                "previous_version": self.current_version,
                "target_version": self.target_version,
            }
            self._emit("error", None, message, detail=(detail or ""))
            self._write_result(result)
            return result
