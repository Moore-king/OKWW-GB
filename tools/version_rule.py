"""OKWW-GB / coco-ww-GB 统一的版本号规则。

版本号 = ``v`` + 上游三段版本 + ``.`` + **固定两位修订位**。

    上游发新版（如 v3.8.28）      -> 本项目首次同步 v3.8.28.00（修订位归零）
    上游不变、本项目改了代码/文档  -> 修订位 +1：v3.8.28.01、v3.8.28.02 …… v3.8.28.99

为什么修订位必须固定两位：
GitHub 的 tag 列表、文件管理器、"按名称排序" 的任何地方都是**按字符串**排的。
单位数修订位下 ``v3.8.28.10`` 会被排到 ``v3.8.28.9`` 前面（字符 ``1`` < ``9``），看起来就像版本乱序。
两位之后 ``.09`` 排在 ``.10`` 前面，字符串序和数值序一致。

注意：修订位到 ``.99`` 就没有下一位了，**不允许**悄悄变成 ``.100``（那又回到三位、
字符串序再次错乱）。溢出时直接报错，由维护者决定是升上游版本还是重新规划。
"""

from __future__ import annotations

import re

# 上游版本固定三段（major.minor.patch）。第四段一定是本项目的修订位。
UPSTREAM_SEGMENTS = 3
REV_MAX = 99

_VERSION_RE = re.compile(r"^[vV]?(\d+(?:\.\d+)*)$")


class VersionError(ValueError):
    """版本号不符合规则。"""


def split(version: str) -> tuple[tuple[int, ...], int | None]:
    """拆成 (上游各段, 修订位)。没有修订位时修订位为 None。

    >>> split("v3.8.28.07")
    ((3, 8, 28), 7)
    >>> split("v3.8.28")
    ((3, 8, 28), None)
    """
    if not isinstance(version, str):
        raise VersionError(f"版本号必须是字符串: {version!r}")
    match = _VERSION_RE.match(version.strip())
    if match is None:
        raise VersionError(f"版本号格式不对: {version!r}")
    numbers = [int(part) for part in match.group(1).split(".")]
    if len(numbers) < UPSTREAM_SEGMENTS:
        raise VersionError(
            f"上游版本至少要 {UPSTREAM_SEGMENTS} 段: {version!r}")
    if len(numbers) == UPSTREAM_SEGMENTS:
        return tuple(numbers), None
    if len(numbers) > UPSTREAM_SEGMENTS + 1:
        raise VersionError(f"版本号段数过多（上游 {UPSTREAM_SEGMENTS} 段 + 1 位修订）: {version!r}")
    revision = numbers[UPSTREAM_SEGMENTS]
    if revision > REV_MAX:
        raise VersionError(f"修订位 {revision} 超过上限 {REV_MAX}: {version!r}")
    return tuple(numbers[:UPSTREAM_SEGMENTS]), revision


def upstream_of(version: str) -> tuple[int, ...]:
    """只取上游三段。"""
    return split(version)[0]


def format(upstream, revision: int) -> str:
    """拼回标准写法，修订位固定两位。"""
    if revision < 0 or revision > REV_MAX:
        raise VersionError(f"修订位 {revision} 超出 00~{REV_MAX:02d}")
    if len(upstream) != UPSTREAM_SEGMENTS:
        raise VersionError(f"上游版本必须是 {UPSTREAM_SEGMENTS} 段: {upstream!r}")
    return "v" + ".".join(str(part) for part in upstream) + f".{revision:02d}"


def normalize(version: str) -> str:
    """把任意合法写法规范成 ``v上游.两位修订位``；缺修订位时补 ``.00``。

    >>> normalize("v3.8.28.7")
    'v3.8.28.07'
    >>> normalize("3.8.28")
    'v3.8.28.00'
    """
    upstream, revision = split(version)
    return format(upstream, 0 if revision is None else revision)


def on_upstream_sync(current: str | None, new_upstream: str) -> str:
    """从上游新包同步时该用什么版本号。

    · 上游版本变了 -> 修订位归零，``.00``。
    · 上游版本没变 -> 保持当前修订位（重跑同一份官方包是幂等的，不该白白 +1）。
    """
    new_up, _ = split(normalize(new_upstream))
    if not current:
        return format(new_up, 0)
    old_up, old_rev = split(current)
    if old_up != new_up:
        return format(new_up, 0)
    return format(new_up, old_rev if old_rev is not None else 0)


def bump(version: str) -> str:
    """上游不变、本项目改了东西：修订位 +1。到 99 之后报错，不静默变三位。"""
    upstream, revision = split(version)
    nxt = (revision if revision is not None else 0) + 1
    if nxt > REV_MAX:
        raise VersionError(
            f"{normalize(version)} 的修订位已到上限 {REV_MAX}，"
            "不能变成三位修订位（字符串序会再次错乱）。请升上游版本或重新规划修订位。")
    return format(upstream, nxt)


def sort_key(version: str) -> tuple:
    """语义排序键。用它排序，不要用字符串排序。"""
    upstream, revision = split(version)
    return (upstream, revision if revision is not None else -1)


def compare(left: str, right: str) -> int:
    """-1 / 0 / 1。"""
    a, b = sort_key(left), sort_key(right)
    return (a > b) - (a < b)


def is_valid(version: str) -> bool:
    try:
        split(version)
        return True
    except VersionError:
        return False


def is_two_digit_revision(version: str) -> bool:
    """写法是否已经是固定两位修订位（``v3.8.28.07`` 而不是 ``v3.8.28.7``）。"""
    try:
        _, revision = split(version)
    except VersionError:
        return False
    if revision is None:
        return False
    return version.strip().rsplit(".", 1)[-1] == f"{revision:02d}"
