"""不碰账号的端到端测试 2：本地 HTTP 更新源走 下载 → 校验 → 应用 → 重启 全流程。

用法：
    python tools\\tests\\e2e_updater_local.py
    python tools\\tests\\e2e_updater_local.py --keep

流程：解压当前 share 包到隔离目录 → 把安装状态改成旧版 v4.0.1.03（改版本号、改一个
代码文件的旧内容与旧清单哈希、写入用户数据标记）→ 启本地 HTTP 服务（托管 dist 的
更新索引与 update 整包）→ 用包内 python 调真实 pyappify.package_update.update_to_version
下载并启动真实 package_apply 应用器 → 应用器等 runner 退出后替换文件并重启 runner →
校验代码文件更新为目标字节、清单/app.json 版本推进、用户数据（configs/stealth.json/
update-settings.json）原样保留、重启标记存在、更新日志成功。
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import json
import os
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
DEFAULT_ZIP = DIST / "OKWW-GB_v4.0.1.08_share.zip"
INDEX = DIST / "okww-gb-win32-update.json"
TARGET_VERSION = "v4.0.1.08"
OLD_VERSION = "v4.0.1.03"

RUNNER = r'''
import json, os, sys
marker = sys.argv[1]
version = os.environ.get("PYAPPIFY_APP_VERSION")
if version:
    with open(marker, "w", encoding="utf-8") as fh:
        json.dump({"version": version, "starting": os.environ.get("PYAPPIFY_APP_STARTING_VERSION"),
                   "note": os.environ.get("PYAPPIFY_UPDATE_NOTE", "")[:200]}, fh, ensure_ascii=False)
    sys.exit(0)
sys.path.insert(0, os.getcwd())
from pyappify import package_update
result = package_update.update_to_version(sys.argv[2], timeout=120, start=True)
print("UPDATE_RESULT " + json.dumps({k: v for k, v in result.items() if k != "update_note"}, ensure_ascii=False), flush=True)
os._exit(0)
'''


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


class QuietServer(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # 客户端拿到 Range 401/200 后主动断开属正常路径，不打印堆栈噪音
        import sys as _sys
        if not isinstance(_sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
            super().handle_error(request, client_address)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()



def cleanup_tree(path):
    """删除临时目录：chmod 重试 + 等待句柄释放（E2E 残留在 TEMP 里不卫生）。"""
    import time as _time
    def _onerr(func, p, exc):
        try:
            os.chmod(p, 0o777)
            func(p)
        except Exception:
            pass
    for _ in range(8):
        shutil.rmtree(path, onerror=_onerr)
        if not os.path.lexists(path):
            return True
        _time.sleep(0.5)
    return not os.path.lexists(path)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=str(DEFAULT_ZIP))
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()
    zip_path = Path(args.zip).resolve()
    if not zip_path.is_file():
        raise SystemExit(f"zip not found: {zip_path}")
    if not INDEX.is_file():
        raise SystemExit(f"index not found: {INDEX}")
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    if index.get("version") != TARGET_VERSION:
        raise SystemExit(f"index version {index.get('version')} != {TARGET_VERSION}")
    full_name = (index.get("full") or {}).get("file")
    if not full_name or not (DIST / full_name).is_file():
        raise SystemExit(f"update package missing: {full_name}")

    handler = functools.partial(QuietHandler, directory=str(DIST))
    httpd = QuietServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{port}/"
    print(f"local update source: {base_url}")

    tmp = Path(tempfile.mkdtemp(prefix="okww_e2e_upd_"))
    try:
        t0 = time.perf_counter()
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        root = tmp / "OKWW-GB"
        app_dir = root / "ok-ww" / "data" / "apps" / "ok-ww"
        work = app_dir / "working"
        py = app_dir / "python" / "python.exe"
        manifest_path = app_dir / "pyappify-package.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if manifest.get("version") != TARGET_VERSION:
            raise SystemExit("share zip version != target")

        # ---- 改造成旧版 v4.0.1.03 安装状态 ----
        manifest["version"] = OLD_VERSION
        manifest["update"] = {"sources": [{"type": "http", "url": base_url}]}
        target_rel = "working/src/task/BossBook.py"
        target_file = app_dir / target_rel
        target_bytes = target_file.read_bytes()
        old_bytes = target_bytes + b"\n# e2e-old-version-2026-12-24\n"
        target_file.write_bytes(old_bytes)
        manifest["files"][target_rel] = {"size": len(old_bytes), "sha256": hashlib.sha256(old_bytes).hexdigest()}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        app_json_path = app_dir / "app.json"
        aj = json.loads(app_json_path.read_text(encoding="utf-8-sig"))
        aj["current_version"] = OLD_VERSION
        app_json_path.write_text(json.dumps(aj, ensure_ascii=False, indent=2), encoding="utf-8")

        # 用户数据标记（更新绝不能碰）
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

        runner = tmp / "e2e_update_runner.py"
        marker = tmp / "relaunch_marker.json"
        runner.write_text(RUNNER, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([str(py), str(runner), str(marker), TARGET_VERSION],
                              cwd=work, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=args.timeout)
        deadline = time.time() + args.timeout
        while time.time() < deadline and not marker.is_file():
            time.sleep(0.5)
        elapsed = round(time.perf_counter() - t0, 1)
        marker_data = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else None
        print("=== updater local HTTP E2E ===")
        print(f"elapsed={elapsed}s runner_rc={proc.returncode} marker={marker_data}")
        print((proc.stdout or "")[-1000:])
        job_logs = sorted((app_dir / ".update").rglob("*.log")) if (app_dir / ".update").is_dir() else []
        log_text = ""
        for p in job_logs:
            log_text += "\n--- %s ---\n" % p.name + p.read_text(encoding="utf-8", errors="replace")
        print(log_text[-2500:])
        if proc.returncode != 0:
            print("runner stderr:", (proc.stderr or "")[-1500:])

        errs = []
        def check(cond, msg):
            if not cond:
                errs.append(msg)
        new_manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        check(new_manifest.get("version") == TARGET_VERSION, f"manifest version {new_manifest.get('version')}")
        new_app_json = json.loads(app_json_path.read_text(encoding="utf-8-sig"))
        check(new_app_json.get("current_version") == TARGET_VERSION,
              f"app.json version {new_app_json.get('current_version')}")
        check(target_file.read_bytes() == target_bytes, "BossBook.py not restored to target bytes")
        check(new_manifest["files"][target_rel]["sha256"] == hashlib.sha256(target_file.read_bytes()).hexdigest(),
              "manifest sha vs disk mismatch after update")
        basic_after = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        check(basic_after.get("_e2e_user_marker") == "keep-config", "Basic Options user data lost")
        st_after = json.loads(stealth_path.read_text(encoding="utf-8-sig"))
        check(st_after.get("_e2e_user_marker") == "keep-stealth", "stealth.json user data lost")
        settings_after = json.loads(settings_path.read_text(encoding="utf-8-sig"))
        check(settings_after.get("e2e_user_marker") == "keep-update-settings", "update-settings user data lost")
        check(bool(marker_data) and marker_data.get("version") == TARGET_VERSION,
              f"relaunch marker: {marker_data}")
        check("update completed" in log_text.lower() or "app.json current_version" in log_text,
              "update.log lacks completion evidence")
        if errs:
            print("FAIL:", *errs, sep="\n  - ")
            return 1
        print("PASS: updater local HTTP E2E")
        return 0
    finally:
        httpd.shutdown()
        httpd.server_close()
        if args.keep:
            print(f"kept temp dir: {tmp}")
        else:
            cleanup_tree(tmp)


if __name__ == "__main__":
    raise SystemExit(main())
