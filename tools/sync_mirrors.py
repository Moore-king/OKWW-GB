"""把源码与更新产物同步到国内镜像（CNB / AtomGit），供软件内自动更新使用。

用法
----

    python tools\\sync_mirrors.py                    # 推 git + 上传 dist 里当前版本的产物
    python tools\\sync_mirrors.py --git-only         # 只推源码，不动 Release 附件
    python tools\\sync_mirrors.py --assets-only      # 只传附件
    python tools\\sync_mirrors.py --dry-run          # 只打印将要做的事

做三件事：

1. 把 master 与当前版本 tag 推到 CNB、AtomGit 的同名镜像仓库；
2. 确保两镜像各有一个 ``stable`` 标签的 Release（更新器的 http 源固定指向它）；
3. 把 dist 里的更新索引（okww-gb-win32-update.json）、发行 zip 与 .sha256
   传到该 stable Release（同名覆盖，永远指向最新版）。

凭据读工作区根的 ``.tokens/令牌填这里.txt``（不入库、不打印）。
GitHub 主仓由 publish_release.py 负责，这里只管镜像。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import mimetypes
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT.parent / ".tokens" / "令牌填这里.txt"

GITHUB_REPO = "Moore-king/OKWW-GB"
CNB_REPO = "Moore-king/OKWW-GB"
CNB_WEB = "https://cnb.cool"
CNB_API = "https://api.cnb.cool"
ATOMGIT_NS = "Moore-king"
ATOMGIT_WEB = "https://atomgit.com"
ATOMGIT_API = "https://api.atomgit.com/api/v5"

STABLE_TAG = "stable"
INDEX_NAME = "okww-gb-win32-update.json"
APP = ROOT / "ok-ww" / "data" / "apps" / "ok-ww"
STABLE_BODY = "软件内自动更新专用源：此处附件永远指向最新版，请勿手动下载本页，去 Releases 列表挑版本。"

ctx = ssl._create_unverified_context()


def read_tokens() -> dict[str, str]:
    if not TOKEN_FILE.is_file():
        raise SystemExit(f"找不到令牌文件：{TOKEN_FILE}")
    tokens: dict[str, str] = {}
    for line in TOKEN_FILE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(CNB_TOKEN|CNB_USER|ATOMGIT_TOKEN|ATOMGIT_USER)=(\S+)", line.strip())
        if m:
            tokens[m.group(1)] = m.group(2)
    missing = [k for k in ("CNB_TOKEN", "CNB_USER", "ATOMGIT_TOKEN", "ATOMGIT_USER") if k not in tokens]
    if missing:
        raise SystemExit(f"令牌文件缺 {missing}")
    return tokens


def request(method: str, url: str, *, token: str = "", headers: dict | None = None,
            payload: dict | None = None, data: bytes | None = None,
            content_type: str = "application/json") -> tuple[int, bytes]:
    head = {"User-Agent": "OKWW-GB-mirror-sync", "Accept": "application/vnd.cnb.api+json"}
    if token:
        head["Authorization"] = f"Bearer {token}"
    if headers:
        head.update(headers)
    body = data
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    # OBS 等对象存储会用回调头里的 Content-Type 参与签名，不能被默认值覆盖
    if body is not None and "Content-Type" not in head:
        head["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body, headers=head, method=method)
    try:
        with urllib.request.urlopen(req, timeout=1800, context=ctx) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace").encode("utf-8", "replace")
    except OSError as error:
        return 0, str(error).encode()


def stream_upload(method: str, url: str, headers: dict, path: Path, timeout: int = 1800) -> tuple[int, bytes]:
    """流式 PUT 文件到对象存储（不把 300MB 读进内存；可并发上传多个资产）。"""
    parts = urllib.parse.urlsplit(url)
    target = parts.path + ("?" + parts.query if parts.query else "")
    cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    kwargs = {"context": ctx} if parts.scheme == "https" else {}
    conn = cls(parts.hostname, parts.port, timeout=timeout, **kwargs)
    try:
        conn.putrequest(method, target)
        for key, value in (headers or {}).items():
            if key.lower() in ("host", "content-length"):
                continue
            conn.putheader(key, str(value))
        conn.putheader("Content-Length", str(path.stat().st_size))
        conn.endheaders()
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(1 << 20)
                if not chunk:
                    break
                conn.send(chunk)
        resp = conn.getresponse()
        return resp.status, resp.read()
    except OSError as error:
        return 0, str(error).encode()
    finally:
        conn.close()


def current_version() -> str:
    return json.loads((APP / "app.json").read_text(encoding="utf-8-sig"))["current_version"]


def git_push(url: str, what: list[str], label: str) -> bool:
    proc = subprocess.run(["git", "push", url, *what], capture_output=True, text=True,
                          cwd=str(ROOT), env={**__import__("os").environ,
                                              "GIT_TERMINAL_PROMPT": "0"})
    ok = proc.returncode == 0
    print(f"  [{'OK' if ok else 'FAIL'}] {label}")
    if not ok:
        print("    " + (proc.stderr or proc.stdout).strip()[-400:])
    return ok


# ------------------------------- CNB ---------------------------------------


def cnb_release(token: str, tag: str) -> dict | None:
    status, body = request("GET", f"{CNB_API}/{CNB_REPO}/-/releases/tags/{tag}", token=token)
    return json.loads(body) if status == 200 else None


def cnb_upload_asset(token: str, release_id: str, path: Path) -> tuple[bool, str]:
    status, body = request(
        "POST", f"{CNB_API}/{CNB_REPO}/-/releases/{release_id}/asset-upload-url", token=token,
        payload={"asset_name": path.name, "overwrite": True, "size": path.stat().st_size, "ttl": 180})
    if status not in (200, 201):  # CNB 成功创建上传会话时返回 201
        return False, f"取上传地址 HTTP {status} {body[:150]!r}"
    info = json.loads(body)
    upload_url = info.get("upload_url") or info.get("url")
    verify_url = info.get("verify_url") or ""
    headers = {"Content-Type": mimetypes.guess_type(path.name)[0] or "application/octet-stream"}
    if info.get("headers"):
        headers.update(info["headers"])
    status, _ = stream_upload("PUT", upload_url, headers, path)
    if status not in (200, 201):
        return False, f"PUT HTTP {status}"
    if verify_url:
        s3, b3 = request("POST", verify_url, token=token)  # CNB 确认必须 POST，GET 404
        if s3 not in (200, 201):
            return False, f"确认 HTTP {s3} {b3[:150]!r}"
    return True, ""


def cnb_ensure_stable(token: str) -> str | None:
    release = cnb_release(token, STABLE_TAG)
    if release:
        return str(release["id"])
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                          cwd=str(ROOT)).stdout.strip()
    status, body = request("POST", f"{CNB_API}/{CNB_REPO}/-/releases", token=token,
                           payload={"tag_name": STABLE_TAG, "name": STABLE_TAG,
                                    "body": STABLE_BODY, "target_commitish": head})
    if status not in (200, 201):
        print(f"  [FAIL] CNB 创建 stable Release: HTTP {status} {body[:200]!r}")
        return None
    release = json.loads(body)
    return str(release["id"])


# ------------------------------ AtomGit ------------------------------------


def atomgit_release(token: str, tag: str) -> dict | None:
    status, body = request("GET", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{GITHUB_REPO.split('/')[-1]}"
                                  f"/releases/tags/{tag}?access_token={token}")
    return json.loads(body) if status == 200 else None


def _atomgit_assets(token: str, tag: str) -> dict[str, int]:
    repo = GITHUB_REPO.split("/")[-1]
    status, body = request("GET", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{repo}/releases/tags/{tag}"
                                  f"?access_token={token}")
    if status != 200:
        return {}
    return {a.get("name", ""): int(a.get("size") or 0)
            for a in json.loads(body).get("assets", []) if isinstance(a, dict)}


def atomgit_upload_asset(token: str, tag: str, path: Path, retries: int = 3) -> tuple[bool, str]:
    repo = GITHUB_REPO.split("/")[-1]
    # 幂等：同名且同大小的附件已在 → 跳过（AtomGit 对"覆盖已有附件"的 PUT 回调
    # 会返回 203，传是传上去了但状态码不可靠，不如直接不复传）
    assets = _atomgit_assets(token, tag)
    if assets.get(path.name) == path.stat().st_size:
        return True, ""
    if path.name in assets:
        # 同名不同内容：AtomGit 的覆盖上传回调会回 203 且内容可能没换，
        # 先删旧附件再当新附件传（DELETE /releases/{tag}/attach_files/{id}）
        s_del, b_del = request("GET", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{repo}"
                                      f"/releases/tags/{tag}?access_token={token}")
        if s_del == 200:
            for a in json.loads(b_del).get("assets", []):
                if a.get("name") == path.name and a.get("id"):
                    request("DELETE", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{repo}"
                                      f"/releases/{tag}/attach_files/{a['id']}?access_token={token}")
                    break
    detail = ""
    for attempt in range(1, retries + 1):
        status, body = request("GET", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{repo}/releases/{tag}/upload_url"
                                      f"?access_token={token}&file_name={path.name}")
        if status != 200:
            detail = f"取上传地址 HTTP {status} {body[:120]!r}"
            continue
        info = json.loads(body)
        headers = info.get("headers") or {}
        url = info.get("url")
        status, resp = stream_upload("PUT", url, headers, path)
        # 203 = OBS 已收到、平台回调确认失败：以资产列表实查为准
        if status in (200, 201, 203):
            if _atomgit_assets(token, tag).get(path.name) == path.stat().st_size:
                return True, ""
        detail = f"PUT HTTP {status} {resp[:120]!r}"
        if attempt < retries:
            time.sleep(2)
    return False, detail


def atomgit_ensure_stable(token: str) -> bool:
    repo = GITHUB_REPO.split("/")[-1]
    if atomgit_release(token, STABLE_TAG):
        return True
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                          cwd=str(ROOT)).stdout.strip()
    status, body = request("POST", f"{ATOMGIT_API}/repos/{ATOMGIT_NS}/{repo}/releases?access_token={token}",
                           payload={"tag_name": STABLE_TAG, "name": STABLE_TAG, "body": STABLE_BODY,
                                    "target_commitish": head, "release_status": "latest"})
    if status not in (200, 201):
        print(f"  [FAIL] AtomGit 创建 stable Release: HTTP {status} {body[:200]!r}")
        return False
    return True


# -------------------------------- main --------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="同步源码与更新产物到 CNB / AtomGit")
    parser.add_argument("--git-only", action="store_true")
    parser.add_argument("--assets-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    tokens = read_tokens()
    version = current_version()
    zip_path = ROOT / "dist" / f"OKWW-GB_{version}_share.zip"
    update_zip = ROOT / "dist" / f"OKWW-GB_{version}_update.zip"
    assets = [ROOT / "dist" / INDEX_NAME]
    if zip_path.is_file():
        assets.append(zip_path)
        sha = zip_path.with_suffix(zip_path.suffix + ".sha256")
        if sha.is_file():
            assets.append(sha)
    else:
        print(f"注意：{zip_path.name} 不存在，只同步索引文件")
    if update_zip.is_file():
        assets.append(update_zip)
    else:
        print(f"注意：{update_zip.name} 不存在，自动更新整包未同步")

    git_url_cnb = f"https://cnb:{tokens['CNB_TOKEN']}@cnb.cool/{CNB_REPO}.git"
    git_url_ag = (f"https://{ATOMGIT_NS}:{tokens['ATOMGIT_TOKEN']}"
                  f"@atomgit.com/{ATOMGIT_NS}/{GITHUB_REPO.split('/')[-1]}.git")
    tag = version
    plan_git = [f"push master 与 {tag} -> CNB {CNB_REPO}",
                f"push master 与 {tag} -> AtomGit {ATOMGIT_NS}/{GITHUB_REPO.split('/')[-1]}"]
    plan_assets = []
    if not args.git_only:
        plan_assets = [f"上传 {a.name} ({a.stat().st_size/1024/1024:.1f} MB) -> 两镜像 stable Release"
                       for a in assets if a.is_file()]
    print("计划：")
    for line in plan_git + plan_assets:
        print("  -", line)
    if args.dry_run:
        print("\n--dry-run：没有执行")
        return 0

    rc = 0
    if not args.assets_only:
        print("\n== 推送源码 ==")
        for url, label in [(git_url_cnb, "CNB"), (git_url_ag, "AtomGit")]:
            # master/tag 都允许强推：开发期会 squash/amend + 重打 tag（用户的一版本
            # 一提交原则），镜像只是本仓库的影子，GitHub 才是源头
            if not git_push(url, ["+master", f"+refs/tags/{tag}"], label):
                rc = 1

    if not args.git_only:
        print("\n== 上传更新产物到 stable（两镜像并行流式）==")
        release_id = cnb_ensure_stable(tokens["CNB_TOKEN"])
        ag_ok = atomgit_ensure_stable(tokens["ATOMGIT_TOKEN"])
        jobs: list[tuple[str, str, object]] = []
        if release_id:
            jobs += [("CNB", a.name, (lambda p=a: cnb_upload_asset(tokens["CNB_TOKEN"], release_id, p)))
                     for a in assets]
        else:
            rc = 1
        if ag_ok:
            jobs += [("AtomGit", a.name, (lambda p=a: atomgit_upload_asset(tokens["ATOMGIT_TOKEN"], STABLE_TAG, p)))
                     for a in assets]
        else:
            rc = 1
        results: dict[tuple[str, str], tuple[bool, str]] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(fn): (mirror, name) for mirror, name, fn in jobs}
            for fut in concurrent.futures.as_completed(futures):
                key = futures[fut]
                try:
                    results[key] = fut.result()
                except Exception as exc:  # noqa: BLE001 单资产失败不影响其余资产
                    results[key] = (False, repr(exc))
        for mirror in ("CNB", "AtomGit"):
            rows = [(name, results.get((mirror, name), (False, "未执行")))
                    for m, name, _ in jobs if m == mirror]
            if not rows:
                continue
            print(f"-- {mirror} --")
            for name, (ok, detail) in rows:
                extra = f"  {detail}" if not ok and detail else ""
                print(f"  [{'OK' if ok else 'FAIL'}] {name}{extra}")
                rc = rc or (0 if ok else 1)
    print("\n完成" if rc == 0 else "\n有失败项，请检查上面的 FAIL")
    return rc


if __name__ == "__main__":
    sys.exit(main())
