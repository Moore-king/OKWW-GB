"""不碰账号的端到端测试 5：新的软件内更新流程（退出主程序 → 独立更新窗口）。

流程：
  解压当前 share 包到隔离目录 → 改成旧版安装状态（版本号/一个代码文件/清单哈希）→
  本地 HTTP（支持 Range）托管 dist 的索引与更新包 → 用包内 python 跑
  ``stealthfw.updater_core.prepare_update()``（设置 OKWW_GB_UPDATER_HEADLESS=1，
  真实启动 pythonw -I updater_gui.py --headless）→ 校验：
  - 进度事件覆盖 prepare/download/verify/apply/launch/done 且 overall 单调递增；
  - 更新后代码文件/清单/app.json 版本推进，用户数据（configs/stealth.json/
    update-settings.json）原样保留；
  - 启动走「官方启动器」路径（测试用 OKWW_GB_UPDATER_LAUNCH_JSON 替身记录环境变量：
    PYAPPIFY_APP_VERSION/STARTING/NOTE/RESTART_DIR/PACKAGE_DIR）；
  - 失败场景（更新源不可达）：窗口核心返回 error，旧版本文件不变。

用法：
    python tools\\tests\\e2e_updater_window.py
    python tools\\tests\\e2e_updater_window.py --keep
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
INDEX = DIST / "okww-gb-win32-update.json"
OLD_VERSION = "v4.0.1.03"
TARGET_REL = "working/src/task/BossBook.py"
APP_PREFIX_IN_ZIP = "OKWW-GB/ok-ww/data/apps/ok-ww/"

RUNNER = r'''
import json, os, subprocess, sys
app_dir, target, old_version, out_path = sys.argv[1:5]
sys.path.insert(0, os.path.join(app_dir, "working"))
from stealthfw import updater_core
# 模拟主程序正在退出：由子进程 PID 触发 package_apply 的等待退出逻辑
dummy = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.8)"])
proc, request_path = updater_core.prepare_update(
    app_dir, target, previous_version=old_version, mode="in-app", pid=dummy.pid)
rc = proc.wait(timeout=300)
dummy.wait(timeout=15)
with open(out_path, "w", encoding="utf-8") as fh:
    json.dump({"launcher_rc": rc, "request": str(request_path)}, fh, ensure_ascii=False)
sys.exit(0 if rc == 0 else rc)
'''

LAUNCHER_STUB = r'''
import json, os, sys
keys = ("PYAPPIFY_PACKAGE_DIR", "PYAPPIFY_RESTART_DIR", "PYAPPIFY_APP_VERSION",
        "PYAPPIFY_APP_STARTING_VERSION", "PYAPPIFY_UPDATE_NOTE")
data = {key: os.environ.get(key) for key in keys}
data["cwd"] = os.getcwd()
with open(sys.argv[1], "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False)
'''


class Handler(http.server.SimpleHTTPRequestHandler):
    range_enabled = True

    def log_message(self, fmt, *args):
        pass

    def _target_file(self):
        rel = self.path.split("?", 1)[0].lstrip("/")
        try:
            rel = http.server.urllib.parse.unquote(rel)  # type: ignore[attr-defined]
        except Exception:
            pass
        path = (DIST / rel).resolve()
        if not str(path).lower().startswith(str(DIST.resolve()).lower()):
            return None
        return path if path.is_file() else None

    def do_GET(self):
        path = self._target_file()
        if path is None:
            self.send_error(404)
            return
        size = path.stat().st_size
        rng = self.headers.get("Range")
        if rng and self.range_enabled:
            m = re.match(r"bytes=(\d+)-(\d*)$", rng.strip())
            if not m:
                self.send_error(416)
                return
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
            if start >= size or end >= size or start > end:
                self.send_error(416)
                return
            length = end - start + 1
            self.send_response(206)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with path.open("rb") as fh:
                fh.seek(start)
                remaining = length
                try:
                    while remaining > 0:
                        chunk = fh.read(min(1024 * 1024, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                except (ConnectionResetError, BrokenPipeError):
                    pass
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Accept-Ranges", "bytes" if self.range_enabled else "none")
        self.send_header("Content-Length", str(size))
        self.end_headers()
        with path.open("rb") as fh:
            try:
                shutil.copyfileobj(fh, self.wfile)
            except (ConnectionResetError, BrokenPipeError):
                pass


class QuietServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        import sys as _sys
        exc = _sys.exc_info()[1]
        if not isinstance(exc, (ConnectionResetError, BrokenPipeError)):
            super().handle_error(request, client_address)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cleanup_tree(path: Path):
    def _onerr(func, p, exc):
        try:
            os.chmod(p, 0o777)
            func(p)
        except Exception:
            pass
    for _ in range(8):
        shutil.rmtree(path, onerror=_onerr)
        if not path.exists():
            return True
        time.sleep(0.5)
    return not path.exists()


def read_events(path: Path):
    events = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                events.append(json.loads(line))
    except OSError:
        pass
    return events


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    index = json.loads(INDEX.read_text(encoding="utf-8"))
    target = index["version"]
    zip_path = DIST / f"OKWW-GB_{target}_share.zip"
    if not zip_path.is_file():
        raise SystemExit(f"share zip not found: {zip_path}")

    handler = functools.partial(Handler, directory=str(DIST))
    httpd = QuietServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{port}/"
    print(f"local update source: {base_url}")

    tmp = Path(tempfile.mkdtemp(prefix="okww_e2e_upd_window_"))
    errs = []
    try:
        t0 = time.perf_counter()
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp / "old")
            fresh_target_bytes = zf.read(APP_PREFIX_IN_ZIP + TARGET_REL)
        root = tmp / "old" / "OKWW-GB"
        app_dir = root / "ok-ww" / "data" / "apps" / "ok-ww"
        work = app_dir / "working"
        py = app_dir / "python" / "python.exe"
        manifest_path = app_dir / "pyappify-package.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if manifest.get("version") != target:
            raise SystemExit(f"share zip version {manifest.get('version')} != {target}")
        old_manifest = json.loads(json.dumps(manifest))
        old_manifest["version"] = OLD_VERSION
        # 更新源指向本地 HTTP
        old_manifest["update"] = {"sources": [{"type": "http", "url": base_url}]}
        target_file = app_dir / TARGET_REL
        old_bytes = target_file.read_bytes() + b"\n# e2e-old-updater-window\n"
        target_file.write_bytes(old_bytes)
        old_manifest["files"][TARGET_REL] = {"size": len(old_bytes), "sha256": sha(old_bytes)}
        manifest_path.write_text(json.dumps(old_manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        aj_path = app_dir / "app.json"
        aj = json.loads(aj_path.read_text(encoding="utf-8-sig"))
        aj["current_version"] = OLD_VERSION
        aj_path.write_text(json.dumps(aj, ensure_ascii=False, indent=4), encoding="utf-8")

        basic_path = work / "configs" / "Basic Options.json"
        basic = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        basic["_e2e_user_marker"] = "keep-config"
        basic_path.write_text(json.dumps(basic, ensure_ascii=False, indent=2), encoding="utf-8")
        stealth_path = work / "stealth.json"
        st = json.loads(stealth_path.read_text(encoding="utf-8-sig"))
        st["_e2e_user_marker"] = "keep-stealth"
        stealth_path.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        settings_path = app_dir / "update-settings.json"
        settings_path.write_text(json.dumps({"e2e_user_marker": "keep-update-settings"}), encoding="utf-8")

        runner = tmp / "runner.py"
        runner.write_text(RUNNER, encoding="utf-8")
        stub = tmp / "launcher_stub.py"
        stub.write_text(LAUNCHER_STUB, encoding="utf-8")
        marker = tmp / "launch_marker.json"
        flow_out = tmp / "flow_out.json"
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["OKWW_GB_UPDATER_HEADLESS"] = "1"
        env["OKWW_GB_UPDATER_LAUNCH_JSON"] = json.dumps(
            [str(py), str(stub), str(marker)], ensure_ascii=False)
        proc = subprocess.run([str(py), str(runner), str(app_dir), target, OLD_VERSION, str(flow_out)],
                              cwd=str(work), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=args.timeout)
        elapsed = round(time.perf_counter() - t0, 1)
        print(f"runner rc={proc.returncode} elapsed={elapsed}s")
        if proc.returncode != 0:
            print("runner stdout:", proc.stdout[-1500:])
            print("runner stderr:", proc.stderr[-1500:])
            errs.append(f"runner rc={proc.returncode}")

        update_dir = app_dir / ".update"
        marker_deadline = time.time() + 10
        while time.time() < marker_deadline and not marker.is_file():
            time.sleep(0.1)
        result = json.loads((update_dir / "updater-result.json").read_text(encoding="utf-8"))
        events = read_events(update_dir / "updater-events.jsonl")
        marker_data = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else None
        stages = {event.get("stage") for event in events}
        print("result:", {k: result.get(k) for k in ("status", "version", "previous_version", "package", "message")})
        print("stages:", sorted(s for s in stages if s))
        print("launch marker:", marker_data)

        if result.get("status") != "success":
            errs.append(f"result status={result.get('status')} detail={result.get('detail')}")
        if result.get("version") != target or result.get("previous_version") != OLD_VERSION:
            errs.append("result versions mismatch")
        for stage in ("prepare", "download", "verify", "apply", "launch", "done"):
            if stage not in stages:
                errs.append(f"progress event missing stage {stage}")
        download = [e for e in events if e.get("stage") == "download"]
        if not download or max(e.get("percent") or 0 for e in download) < 100:
            errs.append("download progress did not reach 100%")
        overalls = [e.get("overall", 0) for e in events if e.get("stage") in
                    ("prepare", "download", "verify", "apply", "launch", "done")]
        if overalls != sorted(overalls):
            errs.append("overall progress decreased")
        if not any(e.get("stage") == "apply" and e.get("message") == "正在替换文件…" for e in events):
            # 极小更新可能只来得及记录进入安装阶段；至少在最终状态里看到替换完成
            if not any(e.get("stage") == "apply" for e in events):
                errs.append("no apply stage event")
        log_text = ""
        for name in ("updater.log", "update.log"):
            p = update_dir / name
            if p.is_file():
                log_text += "\n--- %s ---\n" % name + p.read_text(encoding="utf-8", errors="replace")
        if "Incremental package for" not in log_text and "Full package for" not in log_text:
            errs.append("apply log lacks package application evidence")
        if "Updated to %s" % target not in log_text:
            errs.append("update.log lacks Updated to evidence")

        if target_file.read_bytes() != fresh_target_bytes:
            errs.append("BossBook.py not restored to target bytes")
        new_manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if new_manifest.get("version") != target:
            errs.append(f"manifest version {new_manifest.get('version')} != {target}")
        new_aj = json.loads(aj_path.read_text(encoding="utf-8-sig"))
        if new_aj.get("current_version") != target:
            errs.append(f"app.json current_version={new_aj.get('current_version')} != {target}")
        basic_after = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        if basic_after.get("_e2e_user_marker") != "keep-config":
            errs.append("Basic Options user marker lost")
        st_after = json.loads(stealth_path.read_text(encoding="utf-8-sig"))
        if st_after.get("_e2e_user_marker") != "keep-stealth":
            errs.append("stealth.json user marker lost")
        settings_after = json.loads(settings_path.read_text(encoding="utf-8-sig"))
        if settings_after.get("e2e_user_marker") != "keep-update-settings":
            errs.append("update-settings user marker lost")
        if not marker_data:
            errs.append("launcher stub was not called")
        else:
            if marker_data.get("PYAPPIFY_APP_VERSION") != target:
                errs.append(f"launcher env APP_VERSION={marker_data.get('PYAPPIFY_APP_VERSION')}")
            if marker_data.get("PYAPPIFY_APP_STARTING_VERSION") != OLD_VERSION:
                errs.append("launcher env APP_STARTING_VERSION wrong")
            if os.path.normcase(os.path.abspath(marker_data.get("PYAPPIFY_RESTART_DIR") or "")) != os.path.normcase(str(app_dir)):
                errs.append("launcher env RESTART_DIR wrong")
            if os.path.normcase(os.path.abspath(marker_data.get("PYAPPIFY_PACKAGE_DIR") or "")) != os.path.normcase(str(app_dir)):
                errs.append("launcher env PACKAGE_DIR wrong")
            if not marker_data.get("PYAPPIFY_UPDATE_NOTE"):
                errs.append("launcher env UPDATE_NOTE empty")
        # 更新完应清理下载的临时包；保留 updater/应用日志与快照
        if (update_dir / "incremental.zip").exists() or (update_dir / "full.zip").exists():
            errs.append("downloaded package not cleaned up")

        # ---- 失败场景：更新源不可达，文件应保持不变 ----
        print("--- error scenario ---")
        cur_manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        cur_manifest["update"] = {"sources": [{"type": "http", "url": "http://127.0.0.1:1/"}]}
        manifest_path.write_text(json.dumps(cur_manifest, ensure_ascii=False), encoding="utf-8")
        before_bytes = target_file.read_bytes()
        before_aj = aj_path.read_bytes()
        err_job = {
            "format": 1, "mode": "in-app", "app_dir": str(app_dir),
            "target_version": "v4.0.5.99", "previous_version": target, "pid": 0,
            "relaunch": None,
        }
        job_path = tmp / "error_job.json"
        job_path.write_text(json.dumps(err_job, ensure_ascii=False), encoding="utf-8")
        updater_gui = app_dir / ".update" / "updater_gui.py"
        env2 = os.environ.copy()
        env2["PYTHONIOENCODING"] = "utf-8"
        # 不设置 HEADLESS 也要走无窗口（显式 --headless）
        proc2 = subprocess.run([str(py), "-I", str(updater_gui), "--job", str(job_path), "--headless"],
                               cwd=str(app_dir), env=env2, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120)
        err_result = json.loads((update_dir / "updater-result.json").read_text(encoding="utf-8"))
        print("error result:", {k: err_result.get(k) for k in ("status", "message", "detail")})
        if proc2.returncode != 1:
            errs.append(f"error scenario exit code {proc2.returncode} != 1")
        if err_result.get("status") != "error":
            errs.append(f"error scenario status={err_result.get('status')}")
        if "日志" not in (err_result.get("detail") or "") and not err_result.get("detail"):
            errs.append("error result lacks detail")
        if target_file.read_bytes() != before_bytes:
            errs.append("error scenario changed target file")
        if aj_path.read_bytes() != before_aj:
            errs.append("error scenario changed app.json")

        # ---- 急修入口：--emergency（根目录一键更新器同一路径，自行查最新版） ----
        print("--- emergency scenario ---")
        em_manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        em_manifest["version"] = OLD_VERSION
        em_manifest["update"] = {"sources": [{"type": "http", "url": base_url}]}
        em_manifest["files"][TARGET_REL] = {"size": len(old_bytes), "sha256": sha(old_bytes)}
        manifest_path.write_text(json.dumps(em_manifest, ensure_ascii=False), encoding="utf-8")
        target_file.write_bytes(old_bytes)
        em_aj = json.loads(aj_path.read_text(encoding="utf-8-sig"))
        em_aj["current_version"] = OLD_VERSION
        aj_path.write_text(json.dumps(em_aj, ensure_ascii=False, indent=4), encoding="utf-8")
        em_marker = tmp / "emergency_marker.json"
        env3 = os.environ.copy()
        env3["PYTHONIOENCODING"] = "utf-8"
        env3["OKWW_GB_UPDATER_LAUNCH_JSON"] = json.dumps(
            [str(py), str(stub), str(em_marker)], ensure_ascii=False)
        env3.pop("OKWW_GB_UPDATER_HEADLESS", None)
        emergency_gui = work / "stealthfw" / "updater_gui.py"
        proc3 = subprocess.run(
            [str(py), "-I", str(emergency_gui), "--emergency", "--headless"],
            cwd=str(work), env=env3, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=args.timeout)
        em_deadline = time.time() + 10
        while time.time() < em_deadline and not em_marker.is_file():
            time.sleep(0.1)
        em_result = json.loads((update_dir / "updater-result.json").read_text(encoding="utf-8"))
        print("emergency result:", {k: em_result.get(k) for k in ("status", "version", "previous_version")})
        if proc3.returncode != 0:
            errs.append(f"emergency rc={proc3.returncode} stderr={proc3.stderr[-300:]}")
        if em_result.get("status") != "success" or em_result.get("version") != target:
            errs.append(f"emergency result wrong: {em_result.get('status')} / {em_result.get('version')}")
        if target_file.read_bytes() != fresh_target_bytes:
            errs.append("emergency scenario did not restore target file")
        if not em_marker.is_file():
            errs.append("emergency launcher stub not called")
        else:
            em_data = json.loads(em_marker.read_text(encoding="utf-8"))
            if em_data.get("PYAPPIFY_APP_VERSION") != target:
                errs.append("emergency launcher APP_VERSION wrong")

        if args.keep:
            print("kept:", tmp)
        if errs:
            print("FAIL:", *errs, sep="\n  - ")
            return 1
        print("PASS: updater window flow E2E")
        return 0
    finally:
        httpd.shutdown()
        httpd.server_close()
        if not args.keep:
            cleanup_tree(tmp)


if __name__ == "__main__":
    raise SystemExit(main())
