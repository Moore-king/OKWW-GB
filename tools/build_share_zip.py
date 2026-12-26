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
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "ok-ww" / "data" / "apps" / "ok-ww"
WORK = APP / "working"

# ---- 自动更新（pyappify package_update）------------------------------------
# zip 内会带上 pyappify-package.json（全量文件清单 sha256），让用户的 zip 安装
# 能在「关于」页检查更新并增量升级。三处更新源：GitHub 为主，CNB/AtomGit 镜像。
# 清单只覆盖代码与运行时；用户数据（seed、configs、app.json、日志）一律不进清单，
# 更新器永远不碰。包根仍然只有唯一启动器，不会多出第二个可双击文件。
GITHUB_REPO = "Moore-king/OKWW-GB"
CNB_BASE = "https://cnb.cool/Moore-king/OKWW-GB/-/releases/download/stable/"
ATOMGIT_BASE = "https://atomgit.com/Moore-king/OKWW-GB/releases/download/stable/"
INDEX_NAME = "okww-gb-win32-update.json"
APP_PREFIX = "ok-ww/data/apps/ok-ww/"  # 清单相对此目录（= python/ 的上一层）
# 用户数据：更新器不清单、不覆盖（seed/个人设置/状态文件）
MANIFEST_EXCLUDE = {
    APP_PREFIX + "working/stealth.json",
    APP_PREFIX + "app.json",
    APP_PREFIX + "working/update-settings.json",
}

SKIP_DIRS = {
    "logs", "screenshots", "cache", "__pycache__", ".git", ".cache",
    ".workbuddy", "dist", "tools", "docs", ".github",
}
SKIP_NAMES = {"stealth_shadow.txt", "stealth_launch.cmd", "stealth_build.log", "stealth_build.log.last",
              "sf_report.json", "py-spy.exe", ".gitignore", ".gitattributes",
              "CONTRIBUTING.md", "README.md",
              # 官方裸启动器：不带隐蔽层直接跑 main.py，双击等于绕过整个隐蔽层，
              # 绝不进发行包（包根只保留「OKWW-GB 启动.cmd」一个入口）。
              "ok-ww.cmd",
              # 工具日志/临时文件（_ghzip_backfill.log 曾混进 .07/.08 发行包）
              "_ghzip_backfill.log", "_updtest", "_shadowtest", "_wtest", "_hist",
              # 串流方案已停用（2026-12-20，moonlight 模式=代码保留源码）：
              # 诊断入口不进发行包（维护者 2026-12-21 指示）
              "OKWW-GB 串流诊断.cmd", "streaming_diag.py",
              # Windows Defender 对 pip 自带的这两个启动器 exe 有长期误报、会实时隔离，
              # 留在包里会导致首装缺文件、更新校验回滚（verify 要求清单文件全部存在）。
              # 本应用运行时用不到它们（distlib 只在 pip 生成 exe 启动器时使用）。
              "t32.exe", "w32.exe"}
SKIP_SUFFIX = {".pyc", ".pyo", ".log"}  # 工具日志绝不进发行包（_ghzip_backfill.log 曾混入 .07/.08）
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
                # ok-ww.cmd 全局排除无例外（2026-12-20 维护者明确：官方原版启动器
                # 任何形态都不进发行包，stealth/restore/ 备份目录也不行——发行包里
                # 有且只有一个 okwwgb 启动器入口）。曾短暂放行 restore/ok-ww.cmd，
                # 当轮回滚（d3963dc）。
                continue
            if name.startswith("hang-") or name.startswith("OKWW-GB_backup"):
                continue
            full = path / name
            rel_str = (rel / name).as_posix()
            if rel_str.startswith("ok-ww/data/apps/ok-ww/working/configs/"):
                if name not in KEEP_CONFIGS:
                    continue
            # 插件自己的 settings.json 是用户数据：清单不收，包也不带（否则新装与
            # 自动更新后的目录会差这一个文件；插件没有它按默认处理）
            if rel_str.startswith("ok-ww/data/apps/ok-ww/working/ok_import/") and name == "settings.json":
                continue
            files.append(full)
    return files


def override(full: Path) -> bytes | None:
    rel = full.relative_to(ROOT).as_posix()
    if rel == "ok-ww/data/apps/ok-ww/working/configs/Basic Options.json":
        # 发行包只带干净默认：这台开发机跑过的个人设置（快捷键、悬浮按键框/位置、插件键等）不能进
        # share 包（2026-12-26 实证：开发机测试后 按键框位置=下方 被随包带出，隔离宿主 E2E 断言失败）。
        # 空对象即可——宿主读入 Basic Options 时由 Config/GlobalConfig 的默认值补齐并存活；
        # 插件键（悬浮按键框等）由插件加载时注册。
        return b"{}\n"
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


def in_manifest(rel_str: str) -> bool:
    """该文件是否进入更新清单（代码与运行时进，用户数据不进）。"""
    if not rel_str.startswith(APP_PREFIX):
        return False  # 启动器等包根文件不在 app 目录里，更新不覆盖
    rel = rel_str[len(APP_PREFIX):]
    if rel_str in MANIFEST_EXCLUDE:
        return False
    if rel.startswith(("working/configs/", "working/logs/", "working/screenshots/",
                       "working/cache/", "working/ok_tasks/", "working/ok_templates/",
                       "working/.update/")):
        return False
    # 内置插件随整包更新（2026-12-24 明文发行恢复后沿用：插件不能单独更新，
    # 也不再有加密构建器替 build_share_zip 补清单）；插件自己的 settings.json 视为用户数据。
    if rel.startswith("working/ok_import/") and rel.endswith("/settings.json"):
        return False
    return True


def changelog_notes(version: str) -> str:
    """更新索引 notes：优先用公开措辞的发行说明 docs/release-notes/<版本>.md（与 Release 正文同源，
    公开可读的更新索引不能带 CHANGELOG 的开发向内部词）；缺失时回退 CHANGELOG.md 本版小节。"""
    notes_path = ROOT / "docs" / "release-notes" / f"{version}.md"
    if notes_path.is_file():
        try:
            public = notes_path.read_text(encoding="utf-8").strip()
        except OSError:
            public = ""
        if public:
            return public[:2000]
    try:
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    marker = f"## {version}"
    start = text.find(marker)
    if start < 0:
        return ""
    nxt = text.find("\n## ", start + len(marker))
    section = text[start + len(marker):nxt if nxt >= 0 else len(text)]
    lines = [ln.strip() for ln in section.splitlines()]
    body = [ln for ln in lines if ln and not set(ln) == {"-"}]
    return "\n".join(body).strip()[:2000]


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
    # 软件内自动更新/全量兜底用「干净更新包」：只含清单声明的 app 文件 + 根级/stealth
    # 文件，不带 app.json、configs 默认值、working/stealth.json 等用户数据。原因：
    # pyappify.package_apply 全量包会拒绝清单外的 app 文件（Archive includes
    # undeclared app files），而 share 包为了手动新装必须带默认配置；旧版（如
    # v3.8.37.03）的 applier 改不了，只能靠发行物把两种包分开。
    update_out = (out.with_name(out.name[:-len("_share.zip")] + "_update.zip")
                  if out.name.endswith("_share.zip") else out.with_name(out.stem + "_update.zip"))
    for p in (out, update_out):
        if p.exists():
            p.unlink()

    files = collect()
    print(f"根目录 : {ROOT}")
    print(f"版本   : {version}")
    print(f"文件数 : {len(files)}")
    print(f"手动新装包 : {out}")
    print(f"更新整包   : {update_out}")

    total_in = 0
    manifest: dict[str, dict] = {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf, \
            zipfile.ZipFile(update_out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zfu:
        for rel_dir in EMPTY_DIRS:
            if (ROOT / rel_dir).is_dir():
                zf.write(ROOT / rel_dir, "OKWW-GB/" + rel_dir + "/")
        for index, full in enumerate(files, 1):
            data = override(full)
            rel_str = full.relative_to(ROOT).as_posix()
            arc = "OKWW-GB/" + rel_str
            in_update = (not rel_str.startswith(APP_PREFIX)) or in_manifest(rel_str)
            if data is None:
                zf.write(full, arc)
                if in_update:
                    zfu.write(full, arc)
                payload = full.read_bytes()
                total_in += full.stat().st_size
            else:
                zf.writestr(arc, data)
                if in_update:
                    zfu.writestr(arc, data)
                payload = data
                total_in += len(data)
            if in_manifest(rel_str):
                key = rel_str[len(APP_PREFIX):]
                manifest[key] = {"size": len(payload),
                                 "sha256": hashlib.sha256(payload).hexdigest()}
            if index % 500 == 0:
                print(f"  ... {index}/{len(files)}")
        # 更新清单：官方 package_update 依赖它做增量对比与校验
        # 根级文件（启动器/一键更新器/文档）单独登记为 root_files——它们在
        # app 目录之外，官方机制不覆盖；我们的 applier 补丁会把它们同步到
        # 安装根（v3.8.30.10，修群友 .06→.08 缺救急更新器的问题）。
        root_names = ("OKWW-GB 启动.cmd", "OKWW-GB一键更新.cmd",
                      "seed_rotator.py",
                      "首次使用.txt", "CHANGELOG.md", "NOTICE.md", "LICENSE",
                      "ok-ww/STEALTH.md")   # ok-ww 层合法文件也纳入对账（.16 清理误伤教训）
        # 串流诊断入口已停用不进包（2026-12-21 维护者指示），同步从 root_names 移除
        root_files = {}
        for rn in root_names:
            source = ROOT / rn
            if source.is_file():
                data_root = source.read_bytes()
                root_files[rn] = {"size": len(data_root),
                                  "sha256": hashlib.sha256(data_root).hexdigest()}
        # stealth/** 全部纳入 root_files（v3.8.30.14）：升级后 stealth 树与发行包
        # 完全一致——目录对齐发行包是用户要求的验收标准
        for dp, _, fs in os.walk(ROOT / "stealth"):
            for fn in sorted(fs):
                full_s = Path(dp) / fn
                rel = full_s.relative_to(ROOT).as_posix()   # stealth/...
                # 与 collect() 相同的剔除规则——root_files 必须与 zip 实际内容
                # 严格一致（ok-ww.cmd 裸启动器、README.md 等不进包，登记了也
                # 会对不上账；v3.8.30.14 首版实测踩过）
                if fn in SKIP_NAMES or Path(fn).suffix in SKIP_SUFFIX:
                    continue
                if "/__pycache__/" in "/" + rel:
                    continue
                data_s = full_s.read_bytes()
                root_files[rel] = {"size": len(data_s),
                                   "sha256": hashlib.sha256(data_s).hexdigest()}
        package = {
            "format": 1,
            "app": "ok-ww",
            "profile": "GB",
            "platform": "win32",
            "root_files": root_files,
            "version": version,
            "repository": GITHUB_REPO,
            "index_name": INDEX_NAME,
            "python": "",
            "update": {"sources": [
                {"type": "github", "repo": GITHUB_REPO},
                {"type": "http", "url": CNB_BASE},
                {"type": "http", "url": ATOMGIT_BASE},
            ]},
            "files": dict(sorted(manifest.items())),
        }
        pkg_json = (json.dumps(package, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        for target in (zf, zfu):
            target.writestr("OKWW-GB/" + APP_PREFIX + "pyappify-package.json", pkg_json)

    def sha256_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    size = out.stat().st_size
    update_size = update_out.stat().st_size
    print(f"完成：原始 {total_in/1024/1024:.0f} MB -> share 压缩 {size/1024/1024:.0f} MB / "
          f"update 压缩 {update_size/1024/1024:.0f} MB")
    print(f"更新清单: {len(manifest)} 个文件（用户数据已排除）")
    # 更新索引：发 Release 时作为附件上传（GitHub 按 tag；CNB/AtomGit 放 stable）。
    # full 指向 update 包：老版本 applier 做整包下载/兜底时才能过 plan_changes。
    index_path = out.parent / INDEX_NAME
    index_path.write_text(json.dumps({
        "version": version,
        "notes": changelog_notes(version),
        "deltas": [],
        "full": {"file": update_out.name, "sha256": sha256_file(update_out),
                 "size": update_size},
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"更新索引: {index_path}")
    for label, path, is_update in (("share", out, False), ("update", update_out, True)):
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            print(f"{label} 完整性检查:", "OK" if bad is None else f"损坏 {bad}")
            tops = {name.split("/")[1] for name in zf.namelist() if name.count("/") >= 1}
            print(f"{label} 顶层目录:", ", ".join(sorted(tops)))
            print(f"{label} 包含 stealth_shadow.txt:", any(n.endswith("stealth_shadow.txt") for n in zf.namelist()))
            print(f"{label} 包含 logs/*.log:", any("/logs/" in n and n.endswith(".log") for n in zf.namelist()))
            if is_update:
                app_root = "OKWW-GB/" + APP_PREFIX
                extra = [n[len(app_root):] for n in zf.namelist()
                         if n.startswith(app_root) and n != app_root + "pyappify-package.json"
                         and not n.endswith("/") and n[len(app_root):] not in manifest]
                print("update 清单外 app 文件:", len(extra), extra[:6])
                if extra or bad is not None:
                    raise SystemExit("update 包内容不符（清单外文件或损坏），已中止")
    return 0


if __name__ == "__main__":
    sys.exit(main())
