"""版本号一致性检查（CI 与本地都能跑）。

    python tools/check_version.py

检查四件事，任何一条不过就 exit 1：

1. ``config.py`` 的 ``version`` 与 ``app.json`` 的 ``current_version`` 完全相同；
2. 版本号写法符合 ``tools/version_rule.py``：``v<上游三段>.<两位修订位>``，
   修订位必须是两位（``.07`` 合法，``.7`` 不合法）；
3. ``CHANGELOG.md`` 顶部“当前版本”与代码里的版本一致，且存在同名小节；
4. ``README.md`` 里写的“当前”版本与代码一致（没写就跳过，不算错）。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import version_rule  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "config.py"
APP_JSON = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "app.json"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"

problems: list[str] = []


def read_config_version() -> str:
    text = CONFIG.read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    if match is None:
        raise SystemExit(f"在 {CONFIG} 里找不到 version = \"...\"")
    return match.group(1)


def read_app_version() -> str:
    document = json.loads(APP_JSON.read_text(encoding="utf-8-sig"))
    return document.get("current_version") or ""


def main() -> int:
    config_version = read_config_version()
    app_version = read_app_version()
    print(f"config.py : {config_version}")
    print(f"app.json  : {app_version}")

    if config_version != app_version:
        problems.append("config.py 与 app.json 的版本号不一致")

    for label, value in (("config.py", config_version), ("app.json", app_version)):
        if not version_rule.is_valid(value):
            problems.append(f"{label} 的版本号格式不合法：{value!r}")
        elif not version_rule.is_two_digit_revision(value):
            problems.append(
                f"{label} 的修订位必须固定两位：{value!r} "
                f"应写成 {version_rule.normalize(value)}")

    changelog = CHANGELOG.read_text(encoding="utf-8")
    current = re.search(r"当前版本：\*\*(\S+?)\*\*", changelog)
    if current is None:
        problems.append("CHANGELOG.md 顶部找不到「当前版本：**vX**」")
    elif current.group(1) != config_version:
        problems.append(
            f"CHANGELOG.md 的当前版本 {current.group(1)} 与代码 {config_version} 不一致")
    if f"## {config_version} " not in changelog and f"## {config_version}\n" not in changelog:
        problems.append(f"CHANGELOG.md 里没有 {config_version} 的小节")

    if README.is_file():
        readme = README.read_text(encoding="utf-8")
        mentioned = re.search(r"当前：\*\*(\S+?)\*\*", readme)
        if mentioned is not None and mentioned.group(1) != config_version:
            problems.append(
                f"README.md 的当前版本 {mentioned.group(1)} 与代码 {config_version} 不一致")

    if problems:
        print("\n版本号检查未通过：")
        for item in problems:
            print(f"  - {item}")
        return 1
    print("\n版本号检查通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
