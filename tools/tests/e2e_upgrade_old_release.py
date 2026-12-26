"""不碰账号的端到端测试 4：任意旧发行包（默认 v3.8.37.03）自动更新到当前最新版。

用法（用宿主内嵌 python 或任意 Python 3.12+）：
    python tools\\tests\\e2e_upgrade_old_release.py
    python tools\\tests\\e2e_upgrade_old_release.py --old-zip 归档/.../OKWW-GB_v4.0.1.12_share.zip
    python tools\\tests\\e2e_upgrade_old_release.py --keep

两条路径都跑：
  A. 本地 HTTP 支持 Range → 旧更新器走增量（ranged）构建并应用；
  B. 本地 HTTP 不支持 Range → 旧更新器退回全量（full）包下载并应用。
每次从 归档/OKWW-GB_v3.8.37.03_旧加密发行包/OKWW-GB_v3.8.37.03_share.zip 解压全新旧安装，
用旧包内嵌 python + 旧 pyappify.package_update.update_to_version 走真实下载/校验/应用/重启标记，
结束后把升级结果树与当前最新 share 包解压树逐文件比对：
  - 代码/资源/配置模板文件必须逐字节一致，且不得残留旧版文件；
  - 允许的差异仅限用户数据与运行状态（app.json 状态字段、configs 用户配置、stealth.json seed、
    update-settings / .update 日志 等），并逐项列出。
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
WORKSPACE = ROOT.parent
DIST = ROOT / "dist"
INDEX = DIST / "okww-gb-win32-update.json"
OLD_ZIP = WORKSPACE / "归档" / "OKWW-GB_v3.8.37.03_旧加密发行包" / "OKWW-GB_v3.8.37.03_share.zip"

RUNNER = r'''
import json, os, sys
marker = sys.argv[1]
version = os.environ.get("PYAPPIFY_APP_VERSION")
if version:
    with open(marker, "w", encoding="utf-8") as fh:
        json.dump({"version": version, "starting": os.environ.get("PYAPPIFY_APP_STARTING_VERSION")}, fh)
    sys.exit(0)
sys.path.insert(0, os.getcwd())
from pyappify import package_update
result = package_update.update_to_version(sys.argv[2], timeout=240, start=True)
print("UPDATE_RESULT " + json.dumps({k: v for k, v in result.items() if k != "update_note"}, ensure_ascii=False), flush=True)
os._exit(0)
'''


class Handler(http.server.SimpleHTTPRequestHandler):
    range_enabled = True

    def log_message(self, fmt, *args):
        pass

    def _target_file(self) -> Path | None:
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
        exc = sys.exc_info()[1]
        if not isinstance(exc, (ConnectionResetError, BrokenPipeError)):
            super().handle_error(request, client_address)


def read_tree(root: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            if name.endswith(".pyc"):
                continue
            p = Path(base) / name
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


USER_DATA_PATTERNS = [
    re.compile(r"^ok-ww/data/apps/ok-ww/app\.json$"),
    re.compile(r"^ok-ww/data/apps/ok-ww/update-settings\.json$"),
    re.compile(r"^ok-ww/data/apps/ok-ww/\.update/"),
    re.compile(r"^ok-ww/data/apps/ok-ww/working/configs/"),
    re.compile(r"^ok-ww/data/apps/ok-ww/working/stealth\.json$"),
    re.compile(r"^ok-ww/data/apps/ok-ww/working/logs/"),
    re.compile(r"^ok-ww/data/apps/ok-ww/working/cache/"),
]


def is_user_data(rel: str) -> bool:
    return any(p.search(rel) for p in USER_DATA_PATTERNS)


def compare_trees(fresh: dict[str, bytes], updated: dict[str, bytes]):
    missing = sorted(set(fresh) - set(updated))
    extra = sorted(set(updated) - set(fresh))
    diff = sorted(k for k in (set(fresh) & set(updated)) if fresh[k] != updated[k])
    hard: list[str] = []
    soft: list[str] = []
    for kind, items in (("missing", missing), ("extra", extra), ("diff", diff)):
        for rel in items:
            (soft if is_user_data(rel) else hard).append(f"{kind}:{rel}")
    return {"hard": hard, "soft": soft, "missing": missing, "extra": extra, "diff": diff}


def run_scenario(old_zip: Path, new_zip: Path, index: dict, range_enabled: bool, target: str, keep: bool) -> tuple[bool, list[str]]:
    label = "ranged-incremental" if range_enabled else "full-fallback"
    errs: list[str] = []
    handler_cls = type(f"Handler_{'ranged' if range_enabled else 'full'}", (Handler,),
                       {"range_enabled": range_enabled})
    handler = functools.partial(handler_cls)
    httpd = QuietServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{port}/"
    tmp = Path(tempfile.mkdtemp(prefix=f"okww_e2e_old_{label}_"))
    try:
        t0 = time.perf_counter()
        with zipfile.ZipFile(old_zip) as zf:
            zf.extractall(tmp / "old")
        root = tmp / "old" / "OKWW-GB"
        app_dir = root / "ok-ww" / "data" / "apps" / "ok-ww"
        work = app_dir / "working"
        py = app_dir / "python" / "python.exe"
        manifest_path = app_dir / "pyappify-package.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        old_version = manifest.get("version")
        if not isinstance(old_version, str) or not old_version.startswith("v"):
            errs.append(f"old zip version {old_version!r}")
        manifest["update"] = {"sources": [{"type": "http", "url": base_url}]}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

        # 用户数据标记（更新不得动）
        basic_path = work / "configs" / "Basic Options.json"
        basic = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        basic["_e2e_user_marker"] = "keep-config"
        basic_path.write_text(json.dumps(basic, ensure_ascii=False, indent=2), encoding="utf-8")
        stealth_path = work / "stealth.json"
        st = json.loads(stealth_path.read_text(encoding="utf-8-sig"))
        st["_e2e_user_marker"] = "keep-stealth"
        stealth_path.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")

        runner = tmp / "runner.py"
        marker = tmp / "relaunch_marker.json"
        runner.write_text(RUNNER, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([str(py), str(runner), str(marker), target],
                              cwd=work, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=300)
        deadline = time.time() + 300
        while time.time() < deadline and not marker.is_file():
            time.sleep(0.5)
        elapsed = round(time.perf_counter() - t0, 1)
        marker_data = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else None
        logs = ""
        if (app_dir / ".update").is_dir():
            for p in sorted((app_dir / ".update").rglob("*.log")):
                logs += p.read_text(encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            errs.append(f"runner rc={proc.returncode} stderr={proc.stderr[-500:]}")
        patched_marker = f"Incremental package for {target}" in logs
        if range_enabled and not patched_marker:
            errs.append("expected incremental (ranged) path, log does not show it")
        if (not range_enabled) and patched_marker:
            errs.append("expected full fallback path, but log shows incremental")

        # 与全新 share 包解压树比对
        with zipfile.ZipFile(new_zip) as zf:
            zf.extractall(tmp / "fresh")
        fresh = read_tree(tmp / "fresh" / "OKWW-GB")
        updated = read_tree(root)
        cmp = compare_trees(fresh, updated)

        # 允许差异的内容级校验
        aj_updated = json.loads(updated.get("ok-ww/data/apps/ok-ww/app.json", b"{}").decode("utf-8-sig"))
        aj_fresh = json.loads(fresh["ok-ww/data/apps/ok-ww/app.json"].decode("utf-8-sig"))
        if aj_updated.get("current_version") != target:
            errs.append(f"app.json current_version={aj_updated.get('current_version')} != {target}")
        for key in sorted(set(aj_updated) | set(aj_fresh)):
            if key in {"current_version", "app_starting_version", "update_note", "available_versions",
                       "update_state", "update_target_version", "update_error", "last_start", "running"}:
                continue
            if aj_updated.get(key) != aj_fresh.get(key):
                errs.append(f"app.json field {key} differs from fresh package")
        man_updated = json.loads(updated.get("ok-ww/data/apps/ok-ww/pyappify-package.json", b"{}").decode("utf-8-sig"))
        if man_updated.get("version") != target:
            errs.append(f"manifest version={man_updated.get('version')} != {target}")
        basic_after = json.loads(updated.get("ok-ww/data/apps/ok-ww/working/configs/Basic Options.json", b"{}").decode("utf-8-sig"))
        if basic_after.get("_e2e_user_marker") != "keep-config":
            errs.append("Basic Options user marker lost")
        st_after = json.loads(updated.get("ok-ww/data/apps/ok-ww/working/stealth.json", b"{}").decode("utf-8-sig"))
        if st_after.get("_e2e_user_marker") != "keep-stealth":
            errs.append("stealth.json user marker lost")
        if not marker_data or marker_data.get("version") != target:
            errs.append(f"relaunch marker: {marker_data}")
        if not logs:
            errs.append("no update log found")

        errs.extend(cmp["hard"])
        print(f"=== [{label}] old {old_version} -> {target} ({elapsed}s) ===")
        print(f"runner_rc={proc.returncode} relaunch_marker={marker_data} incremental_used={patched_marker}")
        print(f"fresh_files={len(fresh)} updated_files={len(updated)}")
        print(f"hard_diffs={len(cmp['hard'])} soft_diffs={len(cmp['soft'])}")
        for item in cmp["soft"]:
            print("  soft:", item)
        for item in cmp["hard"][:30]:
            print("  HARD:", item)
        if (range_enabled and not patched_marker) or ((not range_enabled) and patched_marker):
            print("--- update log tail ---")
            print(logs[:2500])
            print("...")
            print(logs[-800:])
        if keep:
            print("kept:", tmp)
        if errs:
            print(f"FAIL [{label}]:", *errs[:30], sep="\n  - ")
            return False, errs
        print(f"PASS [{label}]")
        return True, errs
    finally:
        httpd.shutdown()
        httpd.server_close()
        if not keep:
            cleanup_tree(tmp)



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
    ap.add_argument("--old-zip", default=str(OLD_ZIP))
    ap.add_argument("--new-zip", default="")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    old_zip = Path(args.old_zip).resolve()
    if not old_zip.is_file():
        raise SystemExit(f"old zip not found: {old_zip}")
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    target = index["version"]
    new_zip = Path(args.new_zip).resolve() if args.new_zip else DIST / f"OKWW-GB_{target}_share.zip"
    if not new_zip.is_file():
        raise SystemExit(f"new zip not found: {new_zip}")
    print(f"old={old_zip.name} new={new_zip.name} target={target}")
    ok_all = True
    for ranged in (True, False):
        ok, errs = run_scenario(old_zip, new_zip, index, ranged, target, args.keep)
        ok_all = ok_all and ok
        if not ok:
            break
    print("PASS: old-release upgrade E2E" if ok_all else "FAIL: old-release upgrade E2E")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
