"""把工坊的网络请求切到 WorkshopNet（镜像竞速 + 缓存）。幂等：可重复运行。"""

import io
import sys
from pathlib import Path

TARGET = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"C:\Users\30343\Desktop\MCWW\ok-ww\data\apps\ok-ww\working\ok_import\ok_team_workshop\WorkshopTab.py")
text = TARGET.read_text(encoding="utf-8")
original = text

LOAD_ANCHOR = "# <<< ok-workshop compatibility\n"
LOAD_BLOCK = """try:
    WORKSHOP_NET = _load_workshop_local_module('WorkshopNet')
except Exception as net_error:  # 网络加速层不可用也不该让页面打不开
    WORKSHOP_NET = None
    Logger.get_logger(__name__).error('workshop network helper load failed', net_error)
"""

OLD_FETCH = '''def fetch_workshop_json(urls, limit):
    """Return the first JSON object that any of the mirror URLs serves."""
    failures = []
    for url in urls:
        logger.info(f"char code workshop request: {url}")
        try:
            with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=15) as response:
                content = response.read(limit + 1)
        except HTTPError as error:
            failures.append(f"{url}: HTTP {error.code}")
            continue
        except OSError as error:
            failures.append(f"{url}: {error}")
            continue
        if len(content) > limit:
            raise ValueError(translate_ui("Workshop response is too large."))
        try:
            return json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            failures.append(f"{url}: invalid JSON")
            continue
    logger.warning(f"char code workshop sources failed: {failures}")
    raise ValueError(translate_ui(
        "Workshop data source is unavailable. The original repository is offline and no mirror responded."))
'''

NEW_FETCH = '''def fetch_workshop_json(urls, limit):
    """并发竞速所有镜像（原始 + 加速前缀 + jsDelivr），命中本地缓存直接返回。

    旧实现是逐个源串行请求、单源超时 15 秒：国内直连 GitHub 时点开工坊要干等半分钟。
    现在把每个源展开成多个候选并发抢答，谁先给出有效 JSON 用谁；结果缓存 12 小时，
    第二次点开是毫秒级；全部失败时退回过期缓存，页面不会空。
    """
    urls = [str(url) for url in urls]
    if WORKSHOP_NET is not None:
        try:
            return WORKSHOP_NET.fetch_json(urls, limit)
        except Exception as net_error:
            logger.warning(f"char code workshop mirror race failed: {net_error}")
            raise ValueError(translate_ui(
                "Workshop data source is unavailable. The original repository is offline and no mirror responded."))
    failures = []
    for url in urls:
        logger.info(f"char code workshop request: {url}")
        try:
            with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=15) as response:
                content = response.read(limit + 1)
        except HTTPError as error:
            failures.append(f"{url}: HTTP {error.code}")
            continue
        except OSError as error:
            failures.append(f"{url}: {error}")
            continue
        if len(content) > limit:
            raise ValueError(translate_ui("Workshop response is too large."))
        try:
            return json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            failures.append(f"{url}: invalid JSON")
            continue
    logger.warning(f"char code workshop sources failed: {failures}")
    raise ValueError(translate_ui(
        "Workshop data source is unavailable. The original repository is offline and no mirror responded."))
'''

OLD_DOWNLOAD = '''        if parsed.scheme != "https" or parsed.hostname not in WORKSHOP_ARCHIVE_HOSTS:
            show_info_bar(parent, self.tr("Workshop download URL is invalid."), title=self.tr("Error"), error=True)
            return
        try:
            with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=30) as response:
                content = response.read(20_000_001)
            if len(content) > 20_000_000:
                raise ValueError(self.tr("Workshop archive is too large."))
'''

NEW_DOWNLOAD = '''        allowed = (WORKSHOP_NET.is_allowed(url) if WORKSHOP_NET is not None
                   else (parsed.scheme == "https" and parsed.hostname in WORKSHOP_ARCHIVE_HOSTS))
        if not allowed:
            show_info_bar(parent, self.tr("Workshop download URL is invalid."), title=self.tr("Error"), error=True)
            return
        try:
            if WORKSHOP_NET is not None:
                # 索引里的 rawUrl 指向已下线仓库：WorkshopNet 会换仓库/换镜像并发取第一个成功的
                content = WORKSHOP_NET.fetch_bytes([url], 20_000_000)
            else:
                with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=30) as response:
                    content = response.read(20_000_001)
            if len(content) > 20_000_000:
                raise ValueError(self.tr("Workshop archive is too large."))
'''

OLD_HOSTS = 'WORKSHOP_ARCHIVE_HOSTS = {"cfokwwchar.ok-script.com", "raw.githubusercontent.com"}'
NEW_HOSTS = ('WORKSHOP_ARCHIVE_HOSTS = {\n'
             '    "cfokwwchar.ok-script.com", "raw.githubusercontent.com",\n'
             '    "ghfast.top", "gh-proxy.com", "cdn.jsdelivr.net",\n'
             '}')

steps = [
    ("加载 WorkshopNet", LOAD_ANCHOR, LOAD_ANCHOR + LOAD_BLOCK),
    ("替换索引/队伍 JSON 抓取", OLD_FETCH, NEW_FETCH),
    ("替换 ZIP 下载", OLD_DOWNLOAD, NEW_DOWNLOAD),
    ("放宽 ZIP 域名白名单", OLD_HOSTS, NEW_HOSTS),
]

for name, old, new in steps:
    if new in text:
        print("skipped (already applied):", name)
        continue
    if old not in text:
        print("MISSING ANCHOR:", name)
        continue
    text = text.replace(old, new, 1)
    print("applied:", name)

if text != original:
    TARGET.write_text(text, encoding="utf-8")
    print("written:", TARGET)
else:
    print("no change")
