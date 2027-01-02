"""把 dist 里的发行包发到 GitHub Release（发布说明从 CHANGELOG.md 里取）。

用法
----

    python tools\\publish_release.py                      # 用当前 tag 与 dist 里对应的 zip
    python tools\\publish_release.py --tag v3.8.28.07 --zip dist\\OKWW-GB_v3.8.28.07_share.zip
    python tools\\publish_release.py --dry-run            # 只打印将要提交的内容
    python tools\\publish_release.py --insecure           # 公司/家用代理做 TLS 中间人时用

发布纪律
--------

**发 Release 是公开且难以收回的动作，必须由维护者明确同意。** 所以本脚本：

* 默认会停下来要求你**原样输入一次 tag** 才继续；自动化场景才用 `--yes` 跳过；
* 拒绝发布修订位不是两位的 tag（例如 `v3.8.28.7`），版本号规则见 `tools/version_rule.py`；
* `--dry-run` 不发任何请求，可以随便跑。

凭据
----

优先读环境变量 `GITHUB_TOKEN`；没有就向 git 的凭据助手要（`git credential fill`），
也就是你 `git push` 时用的那一份，不会落盘、不会打印。

做的事
------

1. 从 CHANGELOG.md 找 `## <tag>` 开头的那一节，作为 Release 说明；
2. 末尾追加固定的「下载与使用 / 关于 .sha256」提示（RELEASE_TIPS，{tag} 自动替换）；
3. 该 tag 没有 Release 就创建，已有就更新说明（可重复执行）；
4. 上传 zip 与 .sha256（同名资产已存在则跳过）。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import mimetypes
import os
import re
import ssl
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import version_rule  # noqa: E402  版本号规则的唯一实现

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"

# 每个 Release 正文末尾固定附上的使用提示；{tag} 会替换成本次版本号。
# 标题用加粗文本而非 ##——GitHub Releases 列表页会给 ## 标题画底边线（2026-12-18
# 维护者要求全文无横线，发行说明同步改加粗）。
RELEASE_TIPS = """**本页文件说明**

- `OKWW-GB_{tag}_share.zip`：**手动安装 / 覆盖安装用**的完整包（带默认配置）。新用户或想手动升级的用户下载这个。
- `OKWW-GB_{tag}_update.zip`：**软件内自动更新 / 整包兜底专用**的干净整包（只含更新清单声明的程序与资源文件，不含个人配置与日志）；手动安装不需要下载。
- `okww-gb-win32-update.json`：**软件内自动更新的索引文件**，记录最新版本号、更新说明、`update.zip` 文件名 / 大小 / SHA256；程序「关于」页据此发现新版本并校验下载，手动下载用户用不到。
- `OKWW-GB_{tag}_share.zip.sha256`：**`_share.zip` 的校验文件**，用来确认下载的压缩包完整、没损坏、没被掉包。

**下载与使用**

1. 在本页下载最新的 `OKWW-GB_{tag}_share.zip`，解压后**先仔细阅读 `首次使用.txt`**，再按里面的步骤启动（首次运行会自动提权、完成初始化并跑一遍预检）。
2. **软件内更新**：zip 安装的用户在「关于」页直接检查并更新，无需在本页手动下载任何文件；更新源依次尝试 GitHub → CNB → AtomGit，国内连不上会自动换下一个（「关于」页可手动指定优先源）。更新时先尝试只下载变化的文件（视改动量而定），服务器不支持分段下载时自动改为下载 `_update.zip` 整包；配置、日志与个人数据会保留。
3. 如果某个 release 只是文档修正（版本号最后两位变化，例如 `v3.8.28.06 → v3.8.28.07`），可以不用急着更新。

**关于 `.sha256` 文件**

`OKWW-GB_{tag}_share.zip.sha256` 是**校验文件**，里面记录着压缩包的标准 SHA256 值，用来确认你下载的文件完整、没损坏、也没被掉包。核对方法：在压缩包所在文件夹打开终端，执行

```
certutil -hashfile OKWW-GB_{tag}_share.zip SHA256
```

把输出的那串值和 `.sha256` 文件里的内容对比，一致就说明下载没问题。"""


def token() -> str:
    value = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if value:
        return value.strip()
    try:
        proc = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            capture_output=True, text=True, cwd=str(ROOT),
            env={**os.environ, "GCM_INTERACTIVE": "never", "GIT_TERMINAL_PROMPT": "0"},
        )
    except OSError as error:
        raise SystemExit(f"无法调用 git：{error}")
    for line in (proc.stdout or "").splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("拿不到 GitHub 凭据：先在仓库里 git push 一次，或设置 GITHUB_TOKEN")


def repo() -> str:
    proc = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True, cwd=str(ROOT))
    url = (proc.stdout or "").strip()
    found = re.search(r"github\.com[:/](.+?)(?:\.git)?$", url)
    if not found:
        raise SystemExit(f"看不懂远程地址：{url!r}")
    return found.group(1)


# 发布正文（notes + 固定提示拼接后）的内部词黑名单——v3.8.31.05/.06 事故后加：
# check_release_ready 只查发行说明文件，固定提示段 RELEASE_TIPS 的词不在其中，
# 曾让"隐蔽模式/stealth.json"漏到公开页（2026-12-17 维护者指出）。
BODY_BAD_WORDS = ("隐蔽", "stealth.json", "stealthfw", "宿主", "补丁",
                  "host_patches", "pyappify", "junction", "零宿主")


def check_body_words(body: str) -> None:
    hits = [w for w in BODY_BAD_WORDS if w in body]
    if hits:
        raise SystemExit(f"发布正文含内部词 {hits}——请先修正 RELEASE_TIPS / 发行说明")


def release_body(tag: str, slug: str = "") -> str:
    # 优先用公开措辞的发行说明文件（docs/release-notes/<tag>.md）——CHANGELOG
    # 是开发向文档，直接挂 Release 页会暴露内部实现（v3.8.31.01~.03 事故，
    # 2026-12-17 已修正三版 body）。文件缺失时 fallback 并强提示。
    notes = ROOT / "docs" / "release-notes" / f"{tag}.md"
    if notes.is_file():
        text = notes.read_text(encoding="utf-8")
        lines = text.splitlines()
        if lines and lines[0].startswith("# "):
            lines = lines[1:]  # 去掉 H1（Release 页已有标题）
        body = "\n".join(lines).strip()
        if not body:
            raise SystemExit(f"{notes} 是空文件")
        if slug:
            # Release 页面里的相对链接会 404，换成仓库里的绝对地址
            body = re.sub(r"\]\((?!https?://)([^)]+)\)",
                          lambda m: f"](https://github.com/{slug}/blob/{tag}/{m.group(1)})", body)
        # 发行说明自成一体，不走 CHANGELOG 的节解析（发行说明里没有 "## tag"
        # 标题——2026-12-17 曾因此误报"没有这一节"并整体漏发）
        return body + "\n\n" + RELEASE_TIPS.replace("{tag}", tag)
    print(f"!! 警告: 缺 {notes}（公开措辞的发行说明），将使用 CHANGELOG 小节——"
          f"CHANGELOG 是开发向文档，请先写好发行说明再发布")
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if re.match(rf"^##\s+{re.escape(tag)}\b", line):
            start = index + 1
            break
    if start is None:
        raise SystemExit(f"CHANGELOG.md 里没有 ## {tag} 这一节")
    body = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        body.append(line)
    text = "\n".join(body).strip() or tag
    if slug:
        # Release 页面里的相对链接会 404，换成仓库里的绝对地址
        text = re.sub(r"\]\((?!https?://)([^)]+)\)",
                      lambda m: f"](https://github.com/{slug}/blob/{tag}/{m.group(1)})", text)
    # 固定附上下载/使用提示，版本号按本次 tag 填
    return text + "\n\n" + RELEASE_TIPS.replace("{tag}", tag)


class Client:
    def __init__(self, token_value: str, insecure: bool = False):
        self.token = token_value
        self.context = ssl._create_unverified_context() if insecure else None

    def request(self, method: str, url: str, payload: dict | None = None,
                data: bytes | None = None, content_type: str = "application/json",
                allow: tuple[int, ...] = ()):
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "OKWW-GB-release",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        body = data
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if body is not None:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=900, context=self.context) as response:
                raw = response.read()
                return response.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as error:
            if error.code in allow:
                return error.code, {}
            detail = error.read().decode("utf-8", "replace")
            raise SystemExit(f"GitHub API {method} {url} -> {error.code}\n{detail}")


def upload_stream(client: Client, url: str, path: Path, mime: str) -> tuple[int, str]:
    """流式上传单个资产（不把 300MB 读进内存，可并发）。返回 (HTTP 状态码, 响应摘要)。"""
    parts = urllib.parse.urlsplit(url)
    target = parts.path + ("?" + parts.query if parts.query else "")
    size = path.stat().st_size
    cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    if parts.scheme == "https":
        conn = cls(parts.hostname, parts.port, timeout=1800, context=client.context)
    else:
        conn = cls(parts.hostname, parts.port, timeout=1800)
    try:
        conn.putrequest("POST", target)
        conn.putheader("Authorization", f"Bearer {client.token}")
        conn.putheader("Accept", "application/vnd.github+json")
        conn.putheader("User-Agent", "OKWW-GB-release")
        conn.putheader("X-GitHub-Api-Version", "2022-11-28")
        conn.putheader("Content-Type", mime)
        conn.putheader("Content-Length", str(size))
        conn.endheaders()
        sent = 0
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(1 << 20)
                if not chunk:
                    break
                conn.send(chunk)
                sent += len(chunk)
        resp = conn.getresponse()
        body = resp.read(400).decode("utf-8", "replace")
        return resp.status, body
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="发布 GitHub Release")
    parser.add_argument("--tag", default="")
    parser.add_argument("--zip", default="")
    parser.add_argument("--name", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace", action="store_true", help="同名资产已存在时先删再传")
    parser.add_argument("--insecure", action="store_true")
    parser.add_argument("--yes", action="store_true",
                        help="跳过交互确认（只在已经得到维护者同意的自动化场景用）")
    args = parser.parse_args()

    tag = args.tag or subprocess.run(
        ["git", "describe", "--tags", "--abbrev=0"], capture_output=True, text=True, cwd=str(ROOT)
    ).stdout.strip()
    if not tag:
        raise SystemExit("没有 tag：先 git tag vX.Y.Z.NN")

    if not version_rule.is_two_digit_revision(tag):
        raise SystemExit(
            f"tag {tag} 的修订位不是固定两位，按版本号规则不能发布。"
            f"正确写法：{version_rule.normalize(tag) if version_rule.is_valid(tag) else 'v<上游三段>.<两位修订位>'}")

    zip_path = Path(args.zip) if args.zip else ROOT / "dist" / f"OKWW-GB_{tag}_share.zip"
    if not zip_path.is_file():
        raise SystemExit(f"发行包不存在：{zip_path}（先跑 python tools\\build_share_zip.py）")
    assets = [zip_path]
    update_zip = zip_path.parent / f"OKWW-GB_{tag}_update.zip"
    if not update_zip.is_file():
        raise SystemExit(f"更新整包不存在：{update_zip}（先跑 python tools\\build_share_zip.py）")
    assets.append(update_zip)
    sha = zip_path.with_suffix(zip_path.suffix + ".sha256")
    if sha.is_file():
        assets.append(sha)
    index = ROOT / "dist" / "okww-gb-win32-update.json"
    if index.is_file():
        assets.append(index)

    slug = repo()
    name = args.name or f"OKWW-GB {tag}"
    body = release_body(tag, slug)
    check_body_words(body)
    print(f"仓库  ：{slug}")
    print(f"标签  ：{tag}")
    print(f"标题  ：{name}")
    print(f"资产  ：{', '.join(f'{p.name} ({p.stat().st_size/1024/1024:.0f} MB)' for p in assets)}")
    print("说明  ：")
    print("\n".join("        " + line for line in body.splitlines()[:12]))
    if args.dry_run:
        print("\n--dry-run：没有发送任何请求")
        return 0

    if not args.yes:
        print("\n发布 Release 会立刻对外公开，且很难干净地收回。")
        print("确认已经本地验证无误、并得到维护者同意后，原样输入下面的标签：")
        try:
            answer = input(f"  {tag} > ").strip()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer != tag:
            raise SystemExit("输入不一致，已取消发布（没有发送任何请求）。")

    client = Client(token(), args.insecure)
    endpoint = f"{API}/repos/{slug}/releases"
    payload = {"tag_name": tag, "name": name, "body": body, "draft": False, "prerelease": False}
    status, release = client.request("GET", f"{endpoint}/tags/{tag}", allow=(404,))
    if status == 404:
        client.request("POST", endpoint, payload, allow=(500,))
    else:
        client.request("PATCH", f"{endpoint}/{release['id']}", payload, allow=(500,))

    # 有些网络环境（TLS 中间人）会把**已经成功**的写请求也回成 500，所以一律以 GET 复核。
    status, release = client.request("GET", f"{endpoint}/tags/{tag}", allow=(404,))
    if status == 404 or not release:
        raise SystemExit("Release 没创建成功（GET 复核不到）")
    print(f"Release：{release.get('html_url')}")
    if (release.get("body") or "").strip() != body.strip():
        print("  注意：说明文字与 CHANGELOG 不完全一致，请到网页确认")

    todo: list[Path] = []
    same = {asset["name"]: asset for asset in release.get("assets", [])}
    for path in assets:
        if path.name in same:
            if not args.replace:
                print(f"跳过已存在的资产：{path.name}（要覆盖就加 --replace）")
                continue
            print(f"删除旧资产：{path.name}")
            client.request("DELETE", f"{API}/repos/{slug}/releases/assets/{same[path.name]['id']}", allow=(500,))
        todo.append(path)
    upload_base = f"https://uploads.github.com/repos/{slug}/releases/{release['id']}/assets?name="

    def do_upload(path: Path) -> tuple[Path, int, str]:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        print(f"上传 {path.name}（{path.stat().st_size / 1024 / 1024:.0f} MB）...")
        status, text = upload_stream(client, upload_base + urllib.parse.quote(path.name), path, mime)
        return path, status, text

    errors: list[str] = []
    if todo:
        # 并行流式上传：share/update 各 300MB，串行上传 3 分多钟；并行 + 不整读进内存（2027-01-03 优化）
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(todo))) as pool:
            for path, status, text in pool.map(do_upload, todo):
                if status in (200, 201):
                    print(f"  完成 {path.name}")
                else:
                    print(f"  失败 {path.name}：HTTP {status} {text[:160]!r}")
                    errors.append(path.name)
    status, release = client.request("GET", f"{endpoint}/tags/{tag}")
    names = {asset["name"] for asset in release.get("assets", [])}
    missing = [p.name for p in todo if p.name not in names]
    for name in missing:
        print(f"  上传未确认，请到网页核对：{name}")
    if missing or errors:
        print(f"\n发布未全部确认：{release.get('html_url')}")
        return 1
    print(f"\n发布完成：{release.get('html_url')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
