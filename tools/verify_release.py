"""发布后三源独立复核（GitHub / CNB / AtomGit），并行流式校验，一条命令出 PASS/FAIL。

用法
----

    python tools\\verify_release.py                 # 校验当前版本（app.json）
    python tools\\verify_release.py --tag v4.0.7.01
    python tools\\verify_release.py --skip-stream   # 只验 index/HEAD/API/refs，不下载 zip
    python tools\\verify_release.py --dry-run       # 只打印将校验的对象，不发请求

校验内容（2027-01-03 起，替代每次临时拼的内联脚本）：

1. 本地自洽：share sidecar == share sha256；index 的 full 文件/size/sha256 == update 包；
2. GitHub API：latest == 本版本，四资产 size + digest == 本地 sha256；
3. 三源 index：GitHub release / CNB stable / AtomGit stable 下载，sha256 == 本地；
4. 三源四资产 HEAD Content-Length == 本地 size；
5. CNB / AtomGit 四资产全量流式 sha256 == 本地（并行下载，--skip-stream 可跳过）；
6. 三源 git refs：master 与 v<版本> 指向一致，tag 指向本地 tag 提交。

返回码 0 = 全部通过；1 = 有 FAIL 或异常。输出只含 ASCII 标记 [OK]/[FAIL] + 中文说明。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
REPO = "Moore-king/OKWW-GB"
API = "https://api.github.com"
INDEX = "okww-gb-win32-update.json"


def current_version() -> str:
    return json.loads((ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "app.json")
                      .read_text(encoding="utf-8-sig"))["current_version"]


def github_token() -> str:
    value = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if value:
        return value.strip()
    proc = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                          capture_output=True, text=True, cwd=str(ROOT),
                          env={**os.environ, "GCM_INTERACTIVE": "never", "GIT_TERMINAL_PROMPT": "0"})
    for line in (proc.stdout or "").splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("拿不到 GitHub 凭据")


def gh_json(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
        "User-Agent": "OKWW-GB-verify", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def fetch_bytes(url: str, tries: int = 3) -> tuple[int, bytes, str]:
    last = ""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.status, resp.read(), ""
        except Exception as exc:  # noqa: BLE001 网络抖动重试
            last = str(exc)[:120]
            if attempt + 1 < tries:
                time.sleep(2)
    return 0, b"", last


def head_length(url: str, tries: int = 3) -> tuple[int, int | None, str]:
    last = ""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                cl = resp.headers.get("Content-Length")
                return resp.status, (int(cl) if cl is not None else None), ""
        except Exception as exc:  # noqa: BLE001
            last = str(exc)[:120]
            if attempt + 1 < tries:
                time.sleep(2)
    return 0, None, last


def stream_sha(url: str, tries: int = 3) -> tuple[int, str, str, float]:
    last = ""
    for attempt in range(tries):
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            digest = hashlib.sha256()
            total = 0
            with urllib.request.urlopen(req, timeout=300) as resp:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    digest.update(chunk)
                    total += len(chunk)
            return total, digest.hexdigest(), "", time.time() - t0
        except Exception as exc:  # noqa: BLE001
            last = str(exc)[:120]
            if attempt + 1 < tries:
                time.sleep(2)
    return 0, "", last, 0.0


def local_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="发布后三源独立复核")
    parser.add_argument("--tag", default="")
    parser.add_argument("--skip-stream", action="store_true", help="跳过 CNB/AtomGit 全量流式 sha256")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    tag = args.tag or current_version()
    files = {
        "share": DIST / f"OKWW-GB_{tag}_share.zip",
        "update": DIST / f"OKWW-GB_{tag}_update.zip",
        "sidecar": DIST / f"OKWW-GB_{tag}_share.zip.sha256",
        "index": DIST / INDEX,
    }
    missing = [p.name for p in files.values() if not p.is_file()]
    if missing:
        raise SystemExit(f"dist 缺文件：{missing}")

    bases = {
        "GitHub": f"https://github.com/{REPO}/releases/download/{tag}/",
        "CNB": f"https://cnb.cool/{REPO}/-/releases/download/stable/",
        "AtomGit": f"https://atomgit.com/{REPO}/releases/download/stable/",
    }
    print(f"版本：{tag}")
    print("本地：" + "，".join(f"{k}={p.name}({p.stat().st_size} B)" for k, p in files.items()))
    print("源  ：" + " / ".join(f"{k}={v}" for k, v in bases.items()))
    if args.dry_run:
        print("\n--dry-run：没有发送任何请求")
        return 0

    results: list[tuple[bool, str, str]] = []

    def record(ok: bool, name: str, detail: str = "") -> None:
        results.append((ok, name, detail))

    # 1) 本地自洽
    sha = {k: local_sha(p) for k, p in files.items()}
    size = {k: p.stat().st_size for k, p in files.items()}
    side_tokens = files["sidecar"].read_text(encoding="utf-8").split()
    record(len(side_tokens) >= 1 and side_tokens[0] == sha["share"],
           "本地 sidecar 与 share 一致", "" if side_tokens and side_tokens[0] == sha["share"] else f"{side_tokens[:1]}")
    idx = json.loads(files["index"].read_text(encoding="utf-8"))
    full = idx.get("full", {})
    idx_ok = (idx.get("version") == tag and full.get("file") == files["update"].name
              and full.get("size") == size["update"] and full.get("sha256") == sha["update"])
    record(idx_ok, "本地 index 指向本版 update 且 sha256/size 一致",
           "" if idx_ok else f"version={idx.get('version')} file={full.get('file')}")

    # 2) GitHub API
    try:
        token = github_token()
        rel = gh_json(f"https://api.github.com/repos/{REPO}/releases/latest", token)
        record(rel.get("tag_name") == tag, "GitHub latest == 本版本", f"latest={rel.get('tag_name')}")
        gh_assets = {a["name"]: a for a in rel.get("assets", [])}
        for key, path in files.items():
            a = gh_assets.get(path.name)
            ok = bool(a) and a.get("size") == size[key] and a.get("digest") == "sha256:" + sha[key]
            record(ok, f"GitHub API {path.name} size+digest",
                   "" if ok else (f"存在={bool(a)}" if not a else f"size={a.get('size')} digest={a.get('digest')}"))
        extra = sorted(set(gh_assets) - {p.name for p in files.values()})
        record(not extra, "GitHub 四资产无多余", ", ".join(extra))
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        record(False, "GitHub API 查询", str(exc)[:160])

    # 3) 三源 index
    def check_index(mirror: str) -> None:
        status, body, err = fetch_bytes(bases[mirror] + INDEX)
        if status == 200:
            got = hashlib.sha256(body).hexdigest()
            record(got == sha["index"], f"{mirror} index sha256 == 本地",
                   "" if got == sha["index"] else f"{len(body)} B {got[:16]} != {sha['index'][:16]}")
        else:
            record(False, f"{mirror} index 下载", f"HTTP {status or err}")

    # 4) 三源四资产 HEAD
    head_jobs = []
    for mirror, base in bases.items():
        for key, path in files.items():
            head_jobs.append((mirror, key, path, base + path.name))

    def check_head(mirror: str, key: str, path: Path, url: str) -> None:
        status, length, err = head_length(url)
        ok = status == 200 and length == size[key]
        record(ok, f"{mirror} HEAD {path.name} == {size[key]}",
               "" if ok else f"HTTP {status} len={length} {err}")

    # 5) 镜像全量流式 sha256（CNB / AtomGit）
    stream_jobs = []
    if not args.skip_stream:
        for mirror in ("CNB", "AtomGit"):
            for key, path in files.items():
                stream_jobs.append((mirror, key, path, bases[mirror] + path.name))

    def check_stream(mirror: str, key: str, path: Path, url: str) -> None:
        total, digest, err, secs = stream_sha(url)
        ok = total == size[key] and digest == sha[key]
        record(ok, f"{mirror} 全量流式 {path.name} sha256 == 本地",
               "" if ok else f"{total} B {digest[:16]} {err}")

    # 6) refs
    def refs_of(url: str) -> dict[str, str]:
        proc = subprocess.run(["git", "ls-remote", url, "refs/heads/master", f"refs/tags/{tag}"],
                              capture_output=True, text=True, timeout=60)
        out: dict[str, str] = {}
        for line in (proc.stdout or "").splitlines():
            parts = line.split()
            if len(parts) == 2:
                out[parts[1].replace("refs/heads/master", "master").replace(f"refs/tags/{tag}", "tag")] = parts[0]
        return out

    def check_refs() -> None:
        urls = {
            "GitHub": f"https://github.com/{REPO}.git",
            "CNB": f"https://cnb.cool/{REPO}.git",
            "AtomGit": f"https://atomgit.com/{REPO}.git",
        }
        seen = {}
        for name, url in urls.items():
            seen[name] = refs_of(url)
        masters = {seen[n].get("master") for n in seen}
        tags = {seen[n].get("tag") for n in seen}
        record(len(masters) == 1 and None not in masters, "三源 master 指向一致", str(sorted(str(x) for x in masters)))
        local_tag = subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"{tag}^{{commit}}"],
                                   capture_output=True, text=True).stdout.strip()
        tag_ok = len(tags) == 1 and None not in tags and local_tag in tags
        record(tag_ok, f"三源 tag {tag} 一致且等于本地 tag 提交",
               "" if tag_ok else f"remote={sorted(str(x) for x in tags)} local={local_tag[:12]}")

    t0 = time.time()
    # 网络任务并行：index 3 + HEAD 12 共 15 个轻请求；随后流式 8 个重下载
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(check_index, m) for m in bases]
        futs += [pool.submit(check_head, m, k, p, u) for m, k, p, u in head_jobs]
        futs.append(pool.submit(check_refs))
        for fut in concurrent.futures.as_completed(futs):
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001
                record(False, "并行轻请求异常", str(exc)[:160])

    if stream_jobs:
        print(f"开始全量流式校验（{len(stream_jobs)} 个文件，{time.strftime('%H:%M:%S')}）...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(check_stream, m, k, p, u) for m, k, p, u in stream_jobs]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    fut.result()
                except Exception as exc:  # noqa: BLE001
                    record(False, "流式校验异常", str(exc)[:160])

    passed = sum(1 for ok, _, _ in results if ok)
    total = len(results)
    for ok, name, detail in results:
        print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not ok else ""))
    print(f"\n{passed}/{total} 通过  {'PASS' if passed == total else 'FAIL'}（耗时 {time.time() - t0:.1f}s）")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
