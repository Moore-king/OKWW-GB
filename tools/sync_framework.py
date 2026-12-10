"""把运行时里的 stealthfw 同步到部署源 stealth\\files（单向，运行时副本为准）。

为什么需要这个脚本
------------------
`stealth/files/data/apps/ok-ww/working/` 是「stealthfw 被删掉时用来补装」的部署源，
`ok-ww/data/apps/ok-ww/working/` 才是实际跑的副本。以前两份靠手抄，结果部署源停更：
少了 watchdog.py、shadow.py 还是修断链之前的老版本、stealth.json 里甚至留着作者的
seed（补装之后所有人用同一套伪装名）。这类「补装反而装回旧代码」的问题光看目录是
看不出来的，所以用脚本对齐，并在 CI 里用 `--check` 卡住。

用法
----
    python tools\\sync_framework.py           # 同步（运行时 -> 部署源）
    python tools\\sync_framework.py --check   # 只检查，有漂移时退出码 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
PACK = ROOT / "stealth" / "files" / "data" / "apps" / "ok-ww" / "working"


def expected() -> dict[str, bytes]:
    """部署源应有的全部内容（文件名 -> 字节）。"""
    items: dict[str, bytes] = {}
    for source in sorted((LIVE / "stealthfw").glob("*.py")):
        items[f"stealthfw/{source.name}"] = source.read_bytes()
    items["stealth_main.py"] = (LIVE / "stealth_main.py").read_bytes()

    settings = json.loads((LIVE / "stealth.json").read_text(encoding="utf-8-sig"))
    settings.pop("seed", None)  # 每台机器自己生成，不能随包分发
    items["stealth.json"] = (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 stealthfw 部署源")
    parser.add_argument("--check", action="store_true", help="只检查，不写文件")
    args = parser.parse_args()

    if not (LIVE / "stealthfw").is_dir():
        raise SystemExit(f"找不到运行时副本：{LIVE}")

    wanted = expected()
    stale, missing = [], []
    for rel, data in wanted.items():
        target = PACK / rel
        if not target.is_file():
            missing.append(rel)
        elif target.read_bytes() != data:
            stale.append(rel)

    extra = []
    for target in PACK.rglob("*"):
        if target.is_file():
            rel = target.relative_to(PACK).as_posix()
            if "__pycache__" in rel:
                continue
            if rel not in wanted and (rel.startswith("stealthfw/") or rel == "stealth_main.py"):
                extra.append(rel)

    print(f"运行时副本：{LIVE}")
    print(f"部署源    ：{PACK}")
    print(f"应同步 {len(wanted)} 个文件；缺失 {len(missing)}、过期 {len(stale)}、多余 {len(extra)}")
    for label, items in (("缺失", missing), ("过期", stale), ("多余", extra)):
        for rel in items:
            print(f"  {label}: {rel}")

    if args.check:
        if missing or stale or extra:
            print("部署源与运行时不一致：先跑 python tools\\sync_framework.py")
            return 1
        print("一致")
        return 0

    for rel, data in wanted.items():
        target = PACK / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for rel in extra:
        (PACK / rel).unlink()
    print("已同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
