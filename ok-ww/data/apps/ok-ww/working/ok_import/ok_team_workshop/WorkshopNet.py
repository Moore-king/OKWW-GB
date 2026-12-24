"""工坊网络层：主源优先的镜像竞速 + 本地缓存（纯标准库，不依赖 Qt）。

数据源（2026-12-24 核对）
  主源 wk321425/coco-ww-char-code 是 coco-ww 官方工坊数据源，持续随 PR 更新
  （实测 56 队伍 / 80 配队条目，GitHub Actions 自动重建 teams.json 与 teams/<slug>.json）；
  derek3411888 / yamadafz 的 ok-ww-char-code 是社区快照，仅作主源失败时的备源。
  每次加载实时拉取主源（12 小时本地缓存），新队伍/新配队随上游自动出现。
  如果"谁先答用谁"，在国内往往先命中备源，界面就不完整。
  所以这里按**源**分组：主源（urls[0]）的任意镜像一旦返回就采用；主源全失败才退备源，
  且备源结果只缓存 3 分钟，主源恢复后立刻覆盖。

性能
  · 每个源展开成 原始 GitHub / ghfast.top / gh-proxy.com / jsDelivr 四路并发
  · 单请求 6s 超时，整体预算 12s，主源等待上限 10s
  · 命中缓存直接返回（毫秒级），TTL 12 小时；全部失败退回过期缓存，页面不会空
"""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

USER_AGENT = "ok-wuthering-waves"
# 空串 = 原始 GitHub；其余是国内可用的加速前缀（2026-12 实测可用）
MIRROR_PREFIXES = ("", "https://ghfast.top/", "https://gh-proxy.com/")
ALLOWED_HOSTS = {
    "cfokwwchar.ok-script.com", "raw.githubusercontent.com",
    "ghfast.top", "gh-proxy.com", "cdn.jsdelivr.net",
}
# 索引里的 rawUrl 指向已下线的 ok-oldking 仓库（404），ZIP 实际在社区快照仓库里
LIVE_REPOS = (
    "derek3411888/ok-ww-char-code",
    "yamadafz/ok-ww-char-code",
    "ok-oldking/ok-ww-char-code",
)
CACHE_DIR = Path(__file__).resolve().parent / ".cache"
CACHE_TTL = 12 * 3600
CACHE_VERSION = 3          # 改数据源优先级后作废旧缓存（曾缓存过"10 条"的残缺快照）
FALLBACK_TTL = 180         # 次源结果只留 3 分钟


# ---------------------------------------------------------------- URL 展开
def _jsdelivr(url):
    """raw.githubusercontent.com/u/r/branch/path -> cdn.jsdelivr.net/gh/u/r@branch/path"""
    marker = "raw.githubusercontent.com/"
    if marker not in url:
        return None
    parts = url.split(marker, 1)[1].split("/", 3)
    if len(parts) < 4:
        return None
    user, repo, branch, path = parts
    return "https://cdn.jsdelivr.net/gh/%s/%s@%s/%s" % (user, repo, branch, path)


def expand(urls):
    """一个源展开成多条候选（原始 + 加速前缀 + jsDelivr），去重保序。"""
    out = []
    for url in urls:
        url = str(url or "").strip()
        if not url:
            continue
        for prefix in MIRROR_PREFIXES:
            candidate = (prefix + url) if prefix else url
            if candidate not in out:
                out.append(candidate)
        alt = _jsdelivr(url)
        if alt and alt not in out:
            out.append(alt)
    return out


def repo_variants(url):
    """raw.githubusercontent.com/<user>/<repo>/<branch>/<path> 换仓库，保留 branch/path。"""
    marker = "raw.githubusercontent.com/"
    if marker not in str(url or ""):
        return []
    parts = str(url).split(marker, 1)[1].split("/", 3)
    if len(parts) < 4:
        return []
    _user, _repo, branch, path = parts
    return ["https://raw.githubusercontent.com/%s/%s/%s" % (repo, branch, path) for repo in LIVE_REPOS]


def is_allowed(url):
    parsed = urlparse(str(url or ""))
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS


def _origin_index(url, urls):
    """判断候选 URL 属于第几个原始源（0 = 主源）。"""
    text = str(url)
    for index, source in enumerate(urls):
        source = str(source)
        if text == source or (source and source in text):
            return index
        stripped = source.replace("https://raw.githubusercontent.com/", "")
        if stripped and stripped in text:
            return index
    return len(urls)


def _richness(data):
    """用"队伍数 + 配队条目数"衡量内容完整度，用来在多个兜底结果里挑最好的。"""
    if not isinstance(data, dict):
        return 0
    teams = data.get("teams")
    if isinstance(teams, list):
        total = len(teams)
        for team in teams:
            if isinstance(team, dict) and isinstance(team.get("codes"), list):
                total += len(team["codes"])
        return total
    codes = data.get("codes")
    return len(codes) if isinstance(codes, list) else 0


# ---------------------------------------------------------------- 缓存
def _cache_path(url):
    key = ("v%d|%s" % (CACHE_VERSION, url)).encode("utf-8")
    return CACHE_DIR / (hashlib.sha1(key).hexdigest() + ".json")


def _cache_read(url, allow_stale=False):
    try:
        doc = json.loads(_cache_path(url).read_text("utf-8"))
    except Exception:
        return None
    if not isinstance(doc, dict) or "data" not in doc:
        return None
    age = time.time() - float(doc.get("ts") or 0)
    ttl = float(doc.get("ttl") or CACHE_TTL)
    if allow_stale or age <= ttl:
        return doc["data"]
    return None


def _cache_write(url, data, ttl=None):
    try:
        path = _cache_path(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ts": time.time(), "ttl": int(ttl or CACHE_TTL), "data": data},
                                  ensure_ascii=False), "utf-8")
        tmp.replace(path)
    except Exception:
        pass


def _request(url, limit, timeout):
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("response too large")
    return content


# ---------------------------------------------------------------- JSON
def fetch_json(urls, limit, timeout=6.0, budget=12.0, primary_wait=10.0, use_cache=True):
    """抓 JSON：主源优先，镜像只当通道；缓存命中毫秒级返回。"""
    urls = [str(url) for url in urls]
    canonical = urls[0] if urls else ""
    if use_cache and canonical:
        cached = _cache_read(canonical)
        if cached is not None:
            return cached

    candidates = []
    for url in urls:
        for candidate in expand([url]):
            if candidate not in candidates:
                candidates.append(candidate)
    if not candidates:
        raise ValueError("workshop data source is unavailable")

    failures = []
    best_fallback = None
    started = time.monotonic()
    pool = ThreadPoolExecutor(max_workers=min(8, len(candidates)), thread_name_prefix="workshop")
    futures = {pool.submit(_request, url, limit, timeout): url for url in candidates}
    try:
        for future in as_completed(futures, timeout=budget):
            url = futures[future]
            origin = _origin_index(url, urls)
            try:
                content = future.result()
            except HTTPError as error:
                failures.append("%s: HTTP %s" % (url, error.code))
                continue
            except (URLError, OSError, ValueError) as error:
                failures.append("%s: %s" % (url, error))
                continue
            try:
                data = json.loads(content.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                failures.append("%s: invalid JSON" % url)
                continue
            if origin == 0:
                if canonical:
                    _cache_write(canonical, data)
                return data
            if best_fallback is None or _richness(data) > _richness(best_fallback):
                best_fallback = data
            if time.monotonic() - started >= primary_wait:
                break
    except TimeoutError:
        failures.append("race timeout")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if best_fallback is not None:
        if canonical:
            _cache_write(canonical, best_fallback, ttl=FALLBACK_TTL)
        return best_fallback
    if canonical:
        stale = _cache_read(canonical, allow_stale=True)
        if stale is not None:
            return stale
    raise ValueError("workshop data source is unavailable: %s" % "; ".join(failures[:4]))


# ---------------------------------------------------------------- 字节（ZIP）
def fetch_bytes(urls, limit, timeout=12.0, budget=16.0):
    """下载 ZIP：仓库变体在前，并发抢答，返回第一个成功的字节串。"""
    for url in urls:
        if not is_allowed(url):
            raise ValueError("workshop download URL is invalid: %s" % url)
    bases = []
    for url in urls:
        for variant in repo_variants(url):
            if variant not in bases:
                bases.append(variant)
    candidates = expand(bases + list(urls))
    failures = []
    pool = ThreadPoolExecutor(max_workers=min(8, len(candidates)), thread_name_prefix="workshop")
    futures = {pool.submit(_request, url, limit, timeout): url for url in candidates}
    try:
        for future in as_completed(futures, timeout=budget):
            url = futures[future]
            try:
                return future.result()
            except Exception as error:
                failures.append("%s: %s" % (url, error))
    except TimeoutError:
        failures.append("race timeout")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    raise ValueError("workshop download failed: %s" % "; ".join(failures[:4]))
