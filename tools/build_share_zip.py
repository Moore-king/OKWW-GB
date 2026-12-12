"""把当前 OKWW-GB 打包成可以发给别人用的 zip（去掉本机痕迹与运行产物）。

用法：

    python tools\\build_share_zip.py                # 输出 dist\\OKWW-GB_v<版本>.zip
    python tools\\build_share_zip.py --out D:\\x.zip

会做三件事：
  1. 排除运行产物：logs、screenshots、cache、__pycache__、*.pyc、工坊 .cache、
     stealth_shadow.txt / stealth_launch.cmd（让对面包第一次启动时自己重建）、
     本机的 _backup_* 目录和 .workbuddy；
  2. 只保留两个配置：ui_config.json（中文界面）、Basic Options.json（已关掉
     桌面/开始菜单快捷方式）；
  3. 包内的 stealth.json 去掉 seed、app.json 清掉 last_start —— 对方第一次启动
     会生成他自己的一套中性名，不会和你的一模一样。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "ok-ww" / "data" / "apps" / "ok-ww"
WORK = APP / "working"

SKIP_DIRS = {
    "logs", "screenshots", "cache", "__pycache__", ".git", ".cache",
    ".workbuddy", "dist", "tools", "docs", ".github",
}
SKIP_NAMES = {"stealth_shadow.txt", "stealth_launch.cmd", "stealth_build.log",
              "sf_report.json", "py-spy.exe", ".gitignore", ".gitattributes",
              "CONTRIBUTING.md", "README.md"}
SKIP_SUFFIX = {".pyc", ".pyo"}
KEEP_CONFIGS = {"ui_config.json", "Basic Options.json"}
EMPTY_DIRS = ["ok-ww/data/apps/ok-ww/working/logs",
              "ok-ww/data/apps/ok-ww/working/screenshots",
              "ok-ww/data/apps/ok-ww/working/cache",
              "ok-ww/data/apps/ok-ww/working/ok_tasks",
              "ok-ww/data/apps/ok-ww/working/ok_templates"]


def collect() -> list[Path]:
    files = []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("_backup"))
        path = Path(base)
        rel = path.relative_to(ROOT)
        for name in sorted(names):
            if name in SKIP_NAMES or Path(name).suffix in SKIP_SUFFIX:
                continue
            if name.startswith("hang-") or name.startswith("OKWW-GB_backup"):
                continue
            full = path / name
            rel_str = (rel / name).as_posix()
            if rel_str.startswith("ok-ww/data/apps/ok-ww/working/configs/"):
                if name not in KEEP_CONFIGS:
                    continue
            files.append(full)
    return files


def override(full: Path) -> bytes | None:
    rel = full.relative_to(ROOT).as_posix()
    if rel.endswith("working/stealth.json"):
        data = json.loads(full.read_text(encoding="utf-8-sig"))
        data.pop("seed", None)
        return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if rel == "ok-ww/data/apps/ok-ww/app.json":
        data = json.loads(full.read_text(encoding="utf-8-sig"))
        data["running"] = False
        data["last_start"] = None
        data["update_method"] = "MANUAL_UPDATE"
        return (json.dumps(data, indent=4, ensure_ascii=False) + "\n").encode("utf-8")
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    if not (WORK / "stealthfw").is_dir():
        raise SystemExit("这不是 OKWW-GB 根目录")

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_runtime_deps import main as check_runtime_deps

    if check_runtime_deps() != 0:
        raise SystemExit("运行时依赖不全，已中止打包（见上方 [FAIL]）")

    version = json.loads((APP / "app.json").read_text(encoding="utf-8-sig")).get("current_version", "?")
    out = Path(args.out) if args.out else ROOT / "dist" / f"OKWW-GB_{version}_share.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()

    files = collect()
    print(f"根目录 : {ROOT}")
    print(f"版本   : {version}")
    print(f"文件数 : {len(files)}")
    print(f"输出   : {out}")

    total_in = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_dir in EMPTY_DIRS:
            if (ROOT / rel_dir).is_dir():
                zf.write(ROOT / rel_dir, "OKWW-GB/" + rel_dir + "/")
        for index, full in enumerate(files, 1):
            data = override(full)
            arc = "OKWW-GB/" + full.relative_to(ROOT).as_posix()
            if data is None:
                zf.write(full, arc)
                total_in += full.stat().st_size
            else:
                zf.writestr(arc, data)
                total_in += len(data)
            if index % 500 == 0:
                print(f"  ... {index}/{len(files)}")
    size = out.stat().st_size
    print(f"完成：原始 {total_in/1024/1024:.0f} MB -> 压缩 {size/1024/1024:.0f} MB")
    with zipfile.ZipFile(out) as zf:
        bad = zf.testzip()
        print("完整性检查:", "OK" if bad is None else f"损坏 {bad}")
        tops = {name.split("/")[1] for name in zf.namelist() if name.count("/") >= 1}
        print("顶层目录:", ", ".join(sorted(tops)))
        print("包含 stealth_shadow.txt:", any(n.endswith("stealth_shadow.txt") for n in zf.namelist()))
        print("包含 logs/*.log:", any("/logs/" in n and n.endswith(".log") for n in zf.namelist()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
