"""发布前自检：确认「仓库该有什么」「发行包该有什么」都没搞混（OKWW-GB 版）。

移植自 coco-ww-GB 的同名脚本，检查项对应本仓库《开发者工作流程.md》§5/§8 的手工清单。

用法：

    python tools\\check_release_ready.py
    python tools\\check_release_ready.py --allow-dirty   # 调试时跳过工作区干净检查

任何一条不过就以 1 退出。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "ok-ww" / "data" / "apps" / "ok-ww"
VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)
PREFIX = "OKWW-GB/"
WORK = PREFIX + "ok-ww/data/apps/ok-ww/working/"

# 包根一级目录/文件白名单（红线 2：包根只保留启动器 + 一键更新器 + 文档；
# 串流诊断入口已停用，2026-12-21 维护者指示不进包——与 build_share_zip.SKIP_NAMES 对齐）
ROOT_TOPS = {"CHANGELOG.md", "LICENSE", "NOTICE.md", "OKWW-GB 启动.cmd",
             "OKWW-GB一键更新.cmd",
             "ok-ww", "seed_rotator.py", "stealth", "首次使用.txt"}
# root_files 登记（§3）：更新后必须落地的根级文件，发行包里必须齐全
ROOT_FILES = ("OKWW-GB 启动.cmd", "OKWW-GB一键更新.cmd", "seed_rotator.py",
              "CHANGELOG.md", "NOTICE.md", "LICENSE", "首次使用.txt")

# 发行包里绝不能出现的开发文件/本机文件（按包根相对路径判断）
ZIP_BAD_TOP = ("tests/", "tools/", ".github/", ".git/", ".workbuddy/", "docs/")
ZIP_BAD_EXACT = ("docs/DEVLOG.md", "docs/KNOWN-ISSUES.md", "docs/PACKAGE.md")
EMPTY_RUNTIME_DIRS = ("logs/", "cache/", "screenshots/")
# pyappify-package.json 更新清单里绝不能出现的用户数据路径（红线 1）。
# 清单键相对 app 根（python/、working/、app.json），锚定 working/ 防误伤
# site-packages 里第三方包自带的 _logs/cache 等目录。
MANIFEST_BAD = ("working/logs/", "working/cache/", "working/screenshots/",
                "working/stealth.json", "working/configs/main_window.json",
                "working/configs/devices.json", "working/configs/tasks_page.json",
                "working/configs/log_window.json", "working/configs/Notification.json")
# 公开说明里的内部词（FAIL 级：v3.8.31.01~.03 把开发向 CHANGELOG 直接挂上
# Release 页暴露内部实现，2026-12-17 事故后升级为硬拦截）
PUBLIC_BAD_WORDS = ("stealthfw", "stealth.json", "stealth/", "宿主", "补丁",
                    "隐蔽层", "host_patches", "pyappify", "junction",
                    "上游基线", "修订位", "零宿主", "window_sweep", "MCWW",
                    "补装源")
# CHANGELOG（开发向文档）只做 warn 提示
PUBLIC_WARN_WORDS = ("stealthfw", "隐蔽层", "宿主", "补丁")


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((ok, name, detail))


def warn(name: str, detail: str) -> None:
    results.append((True, f"[warn] {name}", detail))


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout


def package_leak(rel: str) -> bool:
    if any(rel.startswith(part) for part in ZIP_BAD_TOP):
        return True
    if rel in ZIP_BAD_EXACT:
        return True
    if "__pycache__" in rel or rel.endswith(".pyc") or rel.endswith(".log"):
        return True
    if any(rel.startswith(WORK + d) for d in EMPTY_RUNTIME_DIRS):
        return not rel.endswith("/")
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args()

    # 1. 版本：working/config.py 与 app.json 一致
    text = (APP / "working" / "config.py").read_text(encoding="utf-8")
    found = VERSION_RE.search(text)
    if not found:
        print("[FAIL] working/config.py 里找不到 version")
        return 1
    version = found.group(1)
    app_version = json.loads((APP / "app.json").read_text(encoding="utf-8")).get("current_version")
    check("config.py 与 app.json 版本一致", app_version == version,
          f"config={version} app.json={app_version}")
    print(f"版本：{version}\n")

    if not args.allow_dirty:
        dirty = git("status", "--porcelain").strip()
        check("工作区干净", not dirty, dirty[:300] if dirty else "")

    # 2. 版本口径：CHANGELOG / README / DEVLOG
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(r"当前版本：\*\*(v[0-9.]+)\*\*", changelog)
    check("CHANGELOG 当前版本一致", bool(m) and m.group(1) == version,
          f"CHANGELOG={m.group(1) if m else '未找到'}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    m2 = re.search(r"当前：\*\*(v[0-9.]+)\*\*", readme)
    check("README 当前版本一致", bool(m2) and m2.group(1) == version,
          f"README={m2.group(1) if m2 else '未找到'}")
    devlog_head = (ROOT / "docs" / "DEVLOG.md").read_text(encoding="utf-8").splitlines()[0]
    check("DEVLOG 首行提及当前版本", version in devlog_head, devlog_head[:60])

    # 2b. 文档口径：预检项数 / 基线版本（2026-12-25 加：README/NOTICE/首次使用等
    #     长期没跟上，基线还写 v3.8.28/3.8.31、预检还写 12 项——改版必须同步）
    selfcheck_src = (APP / "working" / "stealthfw" / "selfcheck.py").read_text(encoding="utf-8")
    precheck_n = len(set(re.findall(r'add\("([a-z0-9_]+)"', selfcheck_src)))
    doc_stale = []
    for rel in ("README.md", "首次使用.txt", "docs/PACKAGE.md", "docs/MAINTENANCE.md"):
        doc_text = (ROOT / rel).read_text(encoding="utf-8-sig")
        if re.search(r"(?<!\d)12\s*项(?:预检|自检|全绿)", doc_text):
            doc_stale.append(f"{rel}:还写12项")
        if ("预检" in doc_text or "自检" in doc_text) and f"{precheck_n} 项" not in doc_text:
            doc_stale.append(f"{rel}:缺{precheck_n}项")
    base_version = "v" + ".".join(version.lstrip("v").split(".")[:3])
    notice_text = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    if f"基线版本 {base_version}" not in notice_text:
        doc_stale.append(f"NOTICE.md:基线不是{base_version}")
    check("文档口径一致（预检项数/基线版本）", not doc_stale, ", ".join(doc_stale[:6]))

    # 3. 仓库不该跟踪的东西
    tracked = git("ls-files").splitlines()
    bad_patterns = ("ok-ww/data/apps/ok-ww/python/", "logs/", "dist/", "__pycache__",
                    ".workbuddy/", "stealth_shadow.txt", "stealth_build.log")
    bad = [p for p in tracked if any(k in p for k in bad_patterns)]
    check("仓库未误跟踪本机/运行产物", not bad, ", ".join(bad[:8]))

    # 4. git 中 stealth.json 无 seed
    staged = subprocess.run(["git", "show", ":ok-ww/data/apps/ok-ww/working/stealth.json"],
                            cwd=ROOT, capture_output=True, text=True).stdout
    try:
        seed = json.loads(staged).get("seed")
    except Exception:
        seed = "解析失败"
    check("git 中 stealth.json 无 seed", seed is None, f"seed={seed!r}")

    # 5. 发行包与校验
    zip_path = ROOT / "dist" / f"OKWW-GB_{version}_share.zip"
    sha_path = Path(str(zip_path) + ".sha256")
    check("发行包存在", zip_path.is_file(), zip_path.name)
    if not zip_path.is_file():
        return report()
    digest = hashlib.sha256()
    with zip_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    expected = sha_path.read_text(encoding="ascii").split()[0] if sha_path.is_file() else ""
    check("sha256 文件存在且一致", actual == expected,
          f"zip={actual[:12]}… sha={expected[:12] or '无'}…")

    # 软件内自动更新用的干净整包（不含默认配置等用户数据；旧版 applier 只认这种整包）
    update_path = ROOT / "dist" / f"OKWW-GB_{version}_update.zip"
    check("更新整包存在", update_path.is_file(), update_path.name)
    update_actual = ""
    if update_path.is_file():
        digest = hashlib.sha256()
        with update_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        update_actual = digest.hexdigest()
        app_root = PREFIX + "ok-ww/data/apps/ok-ww/"
        with zipfile.ZipFile(update_path) as uz:
            check("更新整包 zip 完整性", uz.testzip() is None)
            unames = uz.namelist()
            try:
                umanifest = json.loads(uz.read(app_root + "pyappify-package.json"))
            except Exception as error:
                check("更新整包清单可读", False, str(error)[:60])
                umanifest = {}
            ufiles = set(umanifest.get("files") or {})
            app_entries = {n[len(app_root):] for n in unames
                           if n.startswith(app_root) and not n.endswith("/")}
            undeclared = sorted(app_entries - ufiles - {"pyappify-package.json"})
            missing = sorted(ufiles - app_entries)
            check("更新整包只含清单声明 app 文件", not undeclared, ", ".join(undeclared[:6]))
            check("更新整包清单文件齐全", not missing, ", ".join(missing[:6]))
            missing_root = [k for k in (umanifest.get("root_files") or {}) if PREFIX + k not in unames]
            check("更新整包含 root_files 条目", not missing_root, ", ".join(missing_root[:6]))
            enc_left = [n for n in unames if n.endswith(("okww.enc", "_enc_boot.pyc"))]
            check("更新整包无加密残留", not enc_left, ", ".join(enc_left[:4]))

    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        check("zip 完整性", zf.testzip() is None)
        # 2026-12-24 维护者定案：不再加密发行包，正常明文打包（§18 废止）。
        # 反向硬检查：不能残留加密容器/引导/明文基线改名包。
        enc_left = [n for n in names if n.endswith(("okww.enc", "_enc_boot.pyc"))]
        check("无加密容器/引导残留（明文发行形态）", not enc_left, ", ".join(enc_left[:4]))
        # 包根一级白名单（红线 2）
        tops = {n.split("/")[1] for n in names if n.startswith(PREFIX) and n.count("/") >= 1}
        tops.discard("")
        check("包根一级目录白名单", tops == ROOT_TOPS,
              f"多={sorted(tops - ROOT_TOPS)[:4]} 少={sorted(ROOT_TOPS - tops)[:4]}")
        # 根级 cmd 白名单（唯一启动器 + 已登记的一键更新器）
        root_cmds = sorted(n for n in names if n.startswith(PREFIX) and n.count("/") == 1
                           and n.endswith(".cmd"))
        check("根级 cmd 白名单（启动器/一键更新器）",
              root_cmds == [PREFIX + "OKWW-GB 启动.cmd", PREFIX + "OKWW-GB一键更新.cmd"],
              str(root_cmds))
        # root_files 登记文件齐全（§3）
        for need in ROOT_FILES:
            check(f"含 root_files {need}", PREFIX + need in names)
        # 开发文件/本机文件泄漏
        leaked = [n[len(PREFIX):] for n in names if n.startswith(PREFIX) and package_leak(n[len(PREFIX):])]
        check("包内无开发文件/本机文件", not leaked, ", ".join(leaked[:6]))
        # stealth.json 无 seed（工作副本 + stealth 部署副本）
        for s in ("OKWW-GB/ok-ww/data/apps/ok-ww/working/stealth.json",
                  "OKWW-GB/stealth/files/data/apps/ok-ww/working/stealth.json"):
            if s in names:
                try:
                    data = json.loads(zf.read(s))
                    label = "stealth 部署副本" if s.startswith("OKWW-GB/stealth/") else "working"
                    check(f"包内 stealth.json 无 seed（{label}）", data.get("seed") is None)
                except Exception as e:
                    check(f"包内 stealth.json 可解析（{s.split('/')[-3]}）", False, str(e)[:60])
        # 更新清单：用户数据排除（红线 1）
        mf_name = "OKWW-GB/ok-ww/data/apps/ok-ww/pyappify-package.json"
        if mf_name in names:
            manifest = json.loads(zf.read(mf_name))
            entries = manifest.get("files") or manifest.get("package") or {}
            keys = list(entries.keys()) if isinstance(entries, dict) else [e.get("path", "") for e in entries if isinstance(e, dict)]
            hit = [k for k in keys if any(b in k for b in MANIFEST_BAD)]
            check("更新清单不含用户数据路径", not hit, ", ".join(hit[:6]))
        # 内置插件与插件仓逐文件一致（§13b）
        plugin_prefix = WORK + "ok_import/ok_coco_battle/"
        plugin_names = [n for n in names if n.startswith(plugin_prefix) and not n.endswith("/")]
        plugin_repo = ROOT.parent / "ok_coco_battle"
        if plugin_repo.is_dir() and plugin_names:
            mism = []
            for n in plugin_names:
                rel = n[len(plugin_prefix):]
                if rel == "settings.json":
                    continue  # §13b 允许的差异
                head = subprocess.run(["git", "-C", str(plugin_repo), "show", f"HEAD:{rel}"],
                                      capture_output=True)
                if head.returncode != 0:
                    mism.append(f"{rel}(仓里没有)")
                    continue
                local = head.stdout
                inzip = zf.read(n)
                if inzip != local and inzip.replace(b"\r\n", b"\n") != local.replace(b"\r\n", b"\n"):
                    mism.append(rel)
            check(f"内置插件与插件仓一致（{len(plugin_names)} 文件）", not mism,
                  ", ".join(mism[:6]))
        # 发行说明（公开措辞）必须存在且无内部词——FAIL 级
        notes_path = ROOT / "docs" / "release-notes" / f"{version}.md"
        if notes_path.is_file():
            nbody = notes_path.read_text(encoding="utf-8")
            nhits = [w for w in PUBLIC_BAD_WORDS if w in nbody]
            check("发行说明无内部词", not nhits, ", ".join(nhits[:6]))
        else:
            check("发行说明文件存在", False,
                  f"缺 docs/release-notes/{version}.md（公开措辞，勿用 CHANGELOG）")

        # 内部词提示（warn 级，不打断发布）
        section = changelog.split("##", 2)[1] if changelog.count("##") >= 2 else ""
        hits = [w for w in PUBLIC_WARN_WORDS if w in section]
        if hits:
            warn("发行正文含内部词提示", ", ".join(hits))

    # 6. 更新索引三方一致
    idx_path = ROOT / "dist" / "okww-gb-win32-update.json"
    if idx_path.is_file():
        idx = json.loads(idx_path.read_text(encoding="utf-8-sig"))
        full = idx.get("full") or {}
        check("更新索引 version 一致", idx.get("version") == version,
              f"index={idx.get('version')}")
        check("更新索引指向更新整包", full.get("file") == update_path.name, str(full.get("file")))
        check("更新索引 sha256 一致", full.get("sha256") == update_actual,
              f"index={str(full.get('sha256'))[:12]}… update={update_actual[:12]}…")
        check("更新索引 size 一致", full.get("size") == update_path.stat().st_size,
              f"index={full.get('size')}")
        inotes = str(idx.get("notes") or "")
        ihits = [w for w in PUBLIC_BAD_WORDS if w in inotes]
        check("更新索引说明无内部词", not ihits, ", ".join(ihits[:6]))

    # 7. dist 保留最近 4 版发行包（维护者 2026-12-17 要求：旧版资源事故恢复用，
    #    不再"只留最新"删旧包——v3.8.31 头像事故靠 .27 旧包完成对账）。
    #    规则：当前版本必在；旧版 zip 必须配对 .sha256 sidecar；超过 4 版才提醒清理。
    import re as _re
    dist = ROOT / "dist"
    zips = sorted(
        (m.group(1), p)
        for p in dist.glob("OKWW-GB_v*_share.zip")
        if (m := _re.match(r"OKWW-GB_(v.+)_share\.zip", p.name))
    )
    KEEP_N = 4
    keep = {v for v, _ in zips[-KEEP_N:]}
    if version not in keep:
        check("dist 保留最近 4 版", False, f"当前版本 {version} 的 zip 不在 dist/")
    else:
        keep.add(version)
    unpaired = [p.name for v, p in zips if v in keep
                and not p.with_suffix(".zip.sha256").exists()]
    check("dist 旧版包 sha 配对", not unpaired, ", ".join(unpaired[:6]))
    stale = [p.name for v, p in zips if v not in keep]
    stale += [p.name for p in dist.glob("*.sha256")
              if not any(p.name.startswith(f"OKWW-GB_{v}_share.zip") for v in keep)]
    check("dist 保留最近 4 版（超期清理提醒）", not stale, ", ".join(stale[:6]))

    return report()


results: list[tuple[bool, str, str]] = []


def report() -> int:
    print()
    failed = 0
    for ok, name, detail in results:
        mark = "[ok  ]" if ok else "[FAIL]"
        print(f"{mark} {name}" + (f"  —— {detail}" if detail and not ok else ""))
        failed += 0 if ok else 1
    print(f"\n{len(results) - failed}/{len(results)} 通过")
    if failed:
        print("发布前请先修掉上面的 FAIL 项。")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
