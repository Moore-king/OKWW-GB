"""把官方 ok-ww release 包合进 OKWW-GB（保留 stealthfw / 队伍工坊 / 用户配置）。

用法（默认只预览，不改任何文件）：

    python tools\\upgrade_from_zip.py "C:\\Users\\user\\Downloads\\ok-ww-win32-China-full-v3.8.24.zip"
    python tools\\upgrade_from_zip.py "...zip" --apply

过程：
  1. 读 zip 里 data/apps/ok-ww/app.json 的 current_version；
  2. 对比 working 目录，列出要新增/替换/删除的文件（--apply 才执行）；
  3. 有 .git 时不再复制整目录备份（默认），改为只提交源码（**不打 tag、不推送、不发 Release**）；
     无 git 时才备份到 OKWW-GB 同级目录；
  4. 保留 stealthfw、stealth_main.py、stealth.json、stealth_shadow.txt、
     stealth_launch.cmd、ok_import、ok_tasks、ok_templates、configs、logs、
     cache、screenshots，其余全部换成官方新版；
  5. 重新打上 config.py 的 plugin=True、version=<新版本>，去掉 mirrorchyan_rid；
  6. app.json 换成新版 + update_method=MANUAL_UPDATE；
  7. 用新版 app.json 重新生成 stealth_launch.cmd / stealth_shadow.txt；
  8. 重打宿主补丁（tools/host_patches/manifest.json 登记的对上游 ok-ww 原文件的
     改动——这是用户红线：同步上游绝不能丢失。官方没动该文件就自动覆盖回我们的
     版本；官方动了就报错退出，人工移植后更新登记表，绝不静默覆盖）。

官方包没动 python 运行时（python312.dll 哈希一致）时不要替换 python 目录；
本脚本永远不碰 python 目录。
"""

from __future__ import annotations

import argparse
import hashlib
import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import version_rule  # noqa: E402  版本号规则的唯一实现

PRESERVE = {
    "stealthfw", "stealth_main.py", "stealth.json", "stealth_shadow.txt",
    "stealth_launch.cmd", "ok_import", "ok_tasks", "ok_templates",
    "configs", "logs", "cache", "screenshots", "__pycache__",
    # 测试若以后加回仓库，升级时不能被“官方没有就删”清掉
    "tests",
}
# 顶层目录内部的受保护子路径（前缀匹配）：上游删了、但我们的内置插件仍依赖的
# 资源。v3.8.31 上游整删 assets/char_heads（其原生界面不再用），ok_coco_battle
# 的自动打本/编队页头像全灰（v3.8.31.00/.01 发行包事故源）。加入这里后，
# “官方没有就删”的清理跳过这些前缀；新增/变更仍按官方 zip 走。
PROTECTED_SUBPATHS = (
    "assets/char_heads/",
    "assets/images/",             # 工坊角色特性参考图 51 张（自上游 coco-ww 补入；官方 ok-ww zip 不带）
    "assets/home_background.jpg",  # 我们的首页背景（§17.2 总账），官方 zip 不带
    "src/task/GalGameTask.py",  # 维护者 2026-12-24 要求保留 GalGame（上游 v3.8.39 已移除）
    "src/task/BossBook.py",     # 2026-12-24 自带：F2 书列表名字工具（Boss 传送修复依赖）
    "src/task/BookSelect.py",   # 2026-12-24 自带：按实际行扫描选择目标 Boss（修复传送错位）
)
# 本项目自带、上游 zip 里没有的文件。PROTECTED_SUBPATHS 只在“官方没有就删”的清理里
# 生效，重铺（copytree/copy2）仍会把官方将来出的同名文件盖上来——2026-12-25 复查发现
# 的静默覆盖缺口。列在这里的路径：预览阶段告警，apply 阶段保留本项目版本不覆盖，
# 由人工比对后决定是否合并（确认要跟官方版再从这里移除）。
OURS_ONLY_SUBPATHS = (
    "src/task/BossBook.py",
    "src/task/BookSelect.py",
)
ZIP_PREFIX = "ok-ww/data/apps/ok-ww/"
ROOT_PREFIX = "ok-ww/"
# 官方包根下的启动脚本也要跟着换。以前只换 working/，导致 ok-ww.cmd 一直停在
# v3.8.23 的 PYAPPIFY_APP_VERSION（2026-12-11 逐文件核对时才发现）。
ROOT_SYNC = ("ok-ww.cmd",)
# 这两个官方有、本包刻意不带：
#   pyappify-package.json 一放进去，pyappify 的整包更新链路就被激活
#   （find_app_dir 认的就是这个文件），跑一次就把 config.py 的 plugin=True 冲掉；
#   ok-ww-updater.cmd 正是这套更新的入口。本包是手动更新，所以两者都不带。
ROOT_SKIP = ("ok-ww-updater.cmd", "pyappify-package.json")
UI_CONFIG = {
    "language": "zh_CN",
    "theme": "auto",
    "backdrop": "acrylic",
    "mica": True,
}
HOST_PATCH_DIR = Path(__file__).resolve().parent / "host_patches"


def load_host_patches() -> list:
    """读宿主补丁登记表（tools/host_patches/manifest.json）。"""
    manifest = HOST_PATCH_DIR / "manifest.json"
    if not manifest.is_file():
        return []
    return json.loads(manifest.read_text(encoding="utf-8")).get("patches", [])


def norm_sha(data: bytes) -> str:
    """归一 CRLF -> LF 后再算 sha1。

    上游 zip 一律 CRLF（windows 打包），git 里一律 LF（.gitattributes eol=lf），
    登记表 base_sha1/patched_sha1 都是 LF 口径——不归一就会把行尾差异误判成
    "官方改动/状态异常"，人工移植完还会被二遍 apply 再次拦住（v3.8.31 同步实证）。
    二进制（.mo 等）不含 \\r\\n 概率极低且登记时同样按归一口径，统一处理。
    """
    return sha(data.replace(b"\r\n", b"\n"))


def preview_host_patch_conflicts(zf: zipfile.ZipFile) -> None:
    """预览阶段就报告：官方新版是否动了我们打过补丁的宿主文件（行尾归一口径）。"""
    names = set(zf.namelist())
    for entry in load_host_patches():
        member = ZIP_PREFIX + "working/" + entry["path"]
        if member in names and norm_sha(zf.read(member)) != entry["base_sha1"]:
            print(f"  [补丁警告] 官方新版改动了 {entry['path']}（apply 后需人工移植补丁，脚本不会静默覆盖）")


def ours_only_conflicts(zf: zipfile.ZipFile) -> list:
    """官方 zip 里出现了本项目自带文件的同名路径（重铺会覆盖，必须人工比对）。"""
    names = set(zf.namelist())
    return [rel for rel in OURS_ONLY_SUBPATHS if ZIP_PREFIX + "working/" + rel in names]


def report_ours_only_conflicts(zf: zipfile.ZipFile) -> list:
    hits = ours_only_conflicts(zf)
    for rel in hits:
        print(f"  [自带文件警告] 官方新版带同名文件 {rel}：apply 会保留本项目版本、不覆盖；"
              f"请人工比对后决定是否合并（确认要跟官方版再从 OURS_ONLY_SUBPATHS 移除）。")
    return hits


def make_ours_only_ignore(src_root: Path, kept: list):
    """copytree 的 ignore 回调：跳过自带文件，防止被官方同名文件静默覆盖。"""

    def _ignore(dirpath, names):
        base = Path(dirpath)
        skip = []
        for name in names:
            try:
                rel = (base / name).relative_to(src_root).as_posix()
            except ValueError:
                continue
            if rel in OURS_ONLY_SUBPATHS:
                skip.append(name)
                kept.append(rel)
        return skip

    return _ignore


def reapply_host_patches(working: Path) -> None:
    """同步上游后，把登记的宿主改动重打回去（用户红线：改动绝不能被上游覆盖）。

    官方文件与登记基线一致 -> 直接用 tools/host_patches/files/ 的版本覆盖（自动重打）；
    官方文件变了 -> 报错退出（exit 3），等人工移植后更新登记表，绝不静默覆盖。
    """
    pending = []
    for entry in load_host_patches():
        rel = entry["path"]
        target = working / rel
        patched = HOST_PATCH_DIR / "files" / rel
        if not patched.is_file():
            print(f"  [补丁错误] 登记的补丁副本缺失: tools/host_patches/files/{rel}，请先修复登记表")
            pending.append(rel)
            continue
        if not target.is_file():
            print(f"  [补丁警告] 新版 working 里没有 {rel}（官方删除？），需人工确认后处理登记表")
            pending.append(rel)
            continue
        current_sha = norm_sha(target.read_bytes())
        if current_sha == norm_sha(patched.read_bytes()):
            continue  # 已是打过补丁的版本（幂等重跑；行尾归一口径）
        if current_sha == entry["base_sha1"]:
            shutil.copy2(patched, target)
            print(f"  宿主补丁已重打: {rel} — {entry.get('note', '')}")
        else:
            pending.append(rel)
    if pending:
        print("\n!!! 以下宿主文件官方新版有改动/状态异常，宿主补丁未自动重打：")
        for rel in pending:
            print(f"  !!! {rel}")
        print("!!! 请人工把 tools/host_patches/files/ 里的改动移植到新版文件，")
        print("!!! 然后更新 manifest.json（base_sha1/patched_sha1）与 files/ 副本，再重新提交。")
        raise SystemExit(3)


def find_root() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here.parent, here, Path.cwd()):
        if (candidate / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "stealthfw").is_dir():
            return candidate
    raise SystemExit("找不到 OKWW-GB 根目录（需要 ok-ww\\data\\apps\\ok-ww\\working\\stealthfw）")


def read_zip_version(zf: zipfile.ZipFile) -> str:
    with zf.open(ZIP_PREFIX + "app.json") as handle:
        return json.load(handle).get("current_version") or "?"


def sha(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def build_plan(zf: zipfile.ZipFile, working: Path) -> tuple[list, list, list]:
    """返回 (新增, 变更, 删除)。删除 = 本地有、新版没有，且不在保留名单里。"""
    incoming = {}
    for info in zf.infolist():
        if info.is_dir() or not info.filename.startswith(ZIP_PREFIX):
            continue
        rel = info.filename[len(ZIP_PREFIX):]
        if rel.startswith("working/"):
            incoming[rel[len("working/"):]] = info

    added, changed = [], []
    for rel, info in sorted(incoming.items()):
        target = working / rel
        data = zf.read(info)
        if not target.exists():
            added.append(rel)
        elif sha(data) != sha(target.read_bytes()):
            changed.append(rel)

    removed = []
    for entry in working.iterdir():
        if entry.name in PRESERVE:
            continue
        if entry.is_dir():
            for sub in entry.rglob("*"):
                if sub.is_file():
                    rel = sub.relative_to(working).as_posix()
                    if rel not in incoming and not rel.startswith(PROTECTED_SUBPATHS):
                        removed.append(rel)
        else:
            if entry.name not in incoming:
                removed.append(entry.name)
    return added, changed, removed


def patch_config(path: Path, version: str) -> list:
    text = path.read_text(encoding="utf-8-sig")
    notes = []
    if re.search(r'^version\s*=\s*".*"', text, re.M):
        text = re.sub(r'^version\s*=\s*".*"', f'version = "{version}"', text, count=1, flags=re.M)
        notes.append(f'version = "{version}"')
    if re.search(r"^\s*'plugin'\s*:\s*False", text, re.M):
        text = re.sub(r"^(\s*)'plugin'\s*:\s*False", r"\1'plugin': True", text, count=1, flags=re.M)
        notes.append("plugin = True")
    text, count = re.subn(r"^.*'mirrorchyan_rid'.*\n", "", text, flags=re.M)
    if count:
        notes.append("mirrorchyan_rid removed")
    path.write_text(text, encoding="utf-8")
    return notes


def project_version(upstream: str, current: str | None = None) -> str:
    """OKWW-GB 的版本号 = 官方版本 + 两位修订位。

    上游版本变了 -> 修订位归零（v3.8.28 -> v3.8.28.00）；
    上游版本没变 -> 保持当前修订位（重跑同一份官方包不该白白 +1）。
    规则只有一份：tools/version_rule.py。
    """
    try:
        return version_rule.on_upstream_sync(current, upstream or "v0.0.0")
    except version_rule.VersionError as error:
        raise SystemExit(f"版本号不符合规则：{error}") from error


def patch_app_json(path: Path, current: str | None = None) -> str:
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    document["current_version"] = project_version(document.get("current_version"), current)
    document["update_method"] = "MANUAL_UPDATE"
    document["installed"] = True
    document["current_profile"] = "China"
    document["running"] = False
    path.write_text(json.dumps(document, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    return document.get("current_version", "?")


def sync_root_files(zf: zipfile.ZipFile, root: Path) -> list:
    """把官方包根下的启动脚本换成新版（内容相同就跳过）。"""
    done = []
    for rel in ROOT_SYNC:
        member = ROOT_PREFIX + rel
        if member not in zf.namelist():
            continue
        data = zf.read(member)
        target = root / rel
        if target.is_file() and target.read_bytes() == data:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        done.append(rel)
    return done


def copy_tree_safe(src: Path, dst: Path, skipped: list) -> None:
    """复制目录，遇到读不了的子项就跳过（工坊导入的队伍目录偶尔带拒绝访问 ACL）。"""
    dst.mkdir(parents=True, exist_ok=True)
    for entry in os.scandir(src):
        target = dst / entry.name
        try:
            if entry.is_dir(follow_symlinks=False):
                copy_tree_safe(Path(entry.path), target, skipped)
            elif entry.is_symlink():
                continue
            else:
                shutil.copy2(entry.path, target)
        except OSError as error:
            skipped.append(f"{entry.path}: {error.strerror or error}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_path")
    parser.add_argument("--apply", action="store_true", help="真正执行；不带就是预览")
    parser.add_argument("--no-backup", action="store_true")
    parser.add_argument("--no-git", action="store_true", help="升级后不自动提交")
    parser.add_argument("--allow-delete", action="store_true",
                        help="允许删除官方包里没有的非缓存文件（默认拦截）")
    args = parser.parse_args()

    root = find_root()
    app = root / "ok-ww" / "data" / "apps" / "ok-ww"
    working = app / "working"
    py = app / "python" / "python.exe"
    zip_path = Path(args.zip_path).expanduser().resolve()

    with zipfile.ZipFile(zip_path) as zf:
        target_version = read_zip_version(zf)
        old_version = json.loads((app / "app.json").read_text(encoding="utf-8-sig")).get("current_version")
        new_version = project_version(target_version, old_version)
        print(f"OKWW-GB : {root}")
        print(f"当前版本: {old_version}   包内版本: {target_version} -> {new_version}")
        if new_version == old_version:
            print("上游版本没变，保持当前修订位（重跑同一份官方包是幂等的）。")
        elif version_rule.upstream_of(new_version) != version_rule.upstream_of(old_version or "v0.0.0.00"):
            print("上游发了新版，修订位归零。")
        else:
            print("上游版本相同但修订位变化，请确认是否符合预期。")

        added, changed, removed = build_plan(zf, working)
        print(f"新增 {len(added)} / 变更 {len(changed)} / 删除 {len(removed)} 个文件")
        for label, items in (("新增", added), ("变更", changed), ("删除", removed)):
            for rel in items[:12]:
                print(f"  {label}: {rel}")
            if len(items) > 12:
                print(f"  {label}: ... 共 {len(items)} 个")
        preview_host_patch_conflicts(zf)
        report_ours_only_conflicts(zf)

        if not args.apply:
            print("\n预览模式，没有改动。确认无误后加 --apply 执行。")
            return 0

        has_git = (root / ".git").is_dir() and shutil.which("git") and not args.no_git
        backup = root.parent / f"OKWW-GB_backup_{time.strftime('%Y%m%d_%H%M%S')}_{old_version}"
        if not args.no_backup and not has_git:
            skipped: list = []
            copy_tree_safe(working, backup / "working", skipped)
            shutil.copy2(app / "app.json", backup / "app.json")
            print(f"已备份到 {backup}")
            if skipped:
                print(f"  备份跳过 {len(skipped)} 项（无法读取）：")
                for line in skipped[:5]:
                    print("   -", line)

        temp = Path(tempfile.mkdtemp(prefix="okww_upgrade_"))
        new_app_json = None
        try:
            zf.extractall(temp)
            fresh = temp / "ok-ww" / "data" / "apps" / "ok-ww"
            if (fresh / "app.json").is_file():
                new_app_json = (fresh / "app.json").read_bytes()
            fresh_working = fresh / "working"
            extras = [
                entry.name for entry in working.iterdir()
                if entry.name not in PRESERVE
                and entry.name != "__pycache__"
                and not (fresh_working / entry.name).exists()
            ]
            if extras and not args.allow_delete:
                print("以下文件/目录官方包里没有，默认不删除（避免误删本地文件）：")
                for name in extras:
                    print("  -", name)
                print("确认要删请重跑并加 --allow-delete。")
                raise SystemExit(2)
            for entry in list(working.iterdir()):
                if entry.name in PRESERVE:
                    continue
                if entry.is_dir() and any(
                        p.startswith(entry.name + "/") for p in PROTECTED_SUBPATHS):
                    # 目录内含受保护子路径（如 assets/char_heads）：逐文件删除、
                    # 跳过受保护前缀——整目录 rmtree 会把插件仍依赖的官方已删
                    # 资源一起带走（v3.8.31.00/.01 头像全灰事故源）。残壳无碍，
                    # 下面的重铺会填回官方内容。
                    for sub in list(entry.rglob("*")):
                        if not sub.is_file():
                            continue
                        rel = sub.relative_to(working).as_posix()
                        if rel.startswith(PROTECTED_SUBPATHS):
                            continue
                        try:
                            sub.unlink()
                        except OSError as error:
                            raise SystemExit(f"无法删除 {sub}: {error}（文件被占用？关掉软件后重跑）")
                else:
                    shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
            kept_ours_only: list = []
            ignore_ours_only = make_ours_only_ignore(fresh_working, kept_ours_only)
            for entry in fresh.joinpath("working").iterdir():
                if entry.name in PRESERVE:
                    continue
                target = working / entry.name
                # dirs_exist_ok：PROTECTED_SUBPATHS 残壳目录（assets）已存在，
                # 保护功能引入后 copytree 必须允许落进现有目录（2026-12-20 崩溃修复）
                if entry.is_dir():
                    shutil.copytree(entry, target, dirs_exist_ok=True, ignore=ignore_ours_only)
                else:
                    rel = entry.relative_to(fresh_working).as_posix()
                    if rel in OURS_ONLY_SUBPATHS:
                        kept_ours_only.append(rel)
                        continue
                    shutil.copy2(entry, target)
            if kept_ours_only:
                print("  已保留自带文件（官方同名文件未覆盖）："
                      + ", ".join(sorted(set(kept_ours_only))))
            print("应用代码已替换（stealth / 工坊 / configs / logs 未动）")
            reapply_host_patches(working)
        finally:
            shutil.rmtree(temp, ignore_errors=True)
        if new_app_json:
            (app / "app.json").write_bytes(new_app_json)
        synced = sync_root_files(zf, root)
        print("包根同步：" + (", ".join(synced) if synced else "无需修改")
              + "；刻意不带 " + " / ".join(ROOT_SKIP) + "（整包更新链路，本包手动更新）")

    version = patch_app_json(app / "app.json", old_version)
    notes = patch_config(working / "config.py", version)
    print("config.py: " + (", ".join(notes) if notes else "无需修改"))

    ui_config = working / "configs" / "ui_config.json"
    if not ui_config.exists():
        ui_config.write_text(json.dumps(UI_CONFIG, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"已写 {ui_config}（language=zh_CN）")

    if py.is_file():
        result = subprocess.run([str(py), "-m", "stealthfw", "prepare"], cwd=str(working),
                                capture_output=True, text=True)
        print("影子启动器已重新生成" if result.returncode == 0 else f"stealthfw prepare 失败: {result.stderr[-400:]}")
    if has_git:
        try:
            subprocess.run(["git", "add", "-A"], cwd=str(root), check=True)
            staged = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(root))
            if staged.returncode != 0:
                subprocess.run(["git",
                                "commit", "-m", f"upgrade: {old_version} -> {version}"],
                               cwd=str(root), check=True)
                print("已提交到 git（只提交源码，未推送、未打 tag）。")
            else:
                print("git 无改动可提交。")
        except Exception as error:  # noqa: BLE001
            print(f"git 提交失败（不影响文件）：{error}")

    print(f"\n完成：{old_version} -> {version}。请用管理员运行 OKWW-GB 启动.cmd 复验预检。")
    print("注意：本脚本**不会**打 tag、不会发 Release。验证通过并得到维护者同意后，")
    print(f"      再手动执行 git tag {version} && python tools\\publish_release.py --tag {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
