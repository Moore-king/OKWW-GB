"""Shadow runtime.

The process name and image path are the two cheapest things for a kernel
anti-cheat to check and the two most expensive for a user-mode tool to fake:
the kernel records the image path at creation time and nothing in user mode can
rewrite it afterwards.  So the runtime is *launched* from a neutral location
instead of being disguised after the fact:

    %LOCALAPPDATA%\\Programs\\<hex>\\<RandomName>.exe          <- pythonw.exe
    %LOCALAPPDATA%\\Programs\\<hex>\\python312.dll             <- private copy (see build())
    %LOCALAPPDATA%\\Programs\\<hex>\\Lib                       <- junction -> python\\Lib
    %LOCALAPPDATA%\\Programs\\<hex>\\app                       <- junction -> working dir
    %LOCALAPPDATA%\\Programs\\<hex>\\<boot>.py                 <- loader

Directory junctions cost no disk space, and make ``sys.prefix``, ``sys.executable``,
the PEB image path and the working directory all resolve inside an unremarkable
directory.  Runtime DLLs are private copies rather than hard links: a hard link
would share the file object with the install-root interpreter that runs the
launcher/cleanup (``seed_rotator``), and Windows refuses to delete a link to an
image-mapped file (v3.8.37.03 root cause of "old shadow never deletes").
"""

from __future__ import annotations

import logging
import json
import os
import urllib.parse
import re
import shutil
import subprocess
import sys

from stealthfw import naming

logger = logging.getLogger("stealthfw.shadow")

_RUNTIME_FILES = ("python312.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll")
_STATE_FILE = "stealth_shadow.txt"
_LAUNCH_FILE = "stealth_launch.cmd"
# 复制模式（建不出 junction）留下的标记：记录这份副本是谁的，下次启动才知道要不要重建。
_COPY_MARK = ".okwwgb-origin"
# FILE_ATTRIBUTE_REPARSE_POINT：junction / 符号链接都带这个属性。
_REPARSE_ATTR = 0x400
# 复制 app 目录时跳过可再生物，否则影子会跟着日志无限长大。
_COPY_SKIP = ("cache", "logs", "screenshots", "__pycache__", ".git")


def paths(app_dir: str | None = None) -> dict:
    app_dir = os.path.abspath(app_dir or os.getcwd())
    root = naming.get("shadow_dir")
    if not root:
        naming.install()
        root = naming.get("shadow_dir")
    exe = os.path.join(root, naming.get("exe_name") or "RuntimeHost.exe")
    loader = os.path.join(root, naming.get("loader_name") or "boot.py")
    return {
        "app_dir": app_dir,
        "runtime_dir": _runtime_dir(),
        "root": root,
        "exe": exe,
        "loader": loader,
        "lib_link": os.path.join(root, "Lib"),
        "app_link": os.path.join(root, "app"),
        "state": os.path.join(app_dir, _STATE_FILE),
    }


def _runtime_dir() -> str:
    """The bundled interpreter directory (``...\\python``)."""
    candidate = os.path.join(os.path.dirname(sys.executable))
    if os.path.isfile(os.path.join(candidate, "python312.dll")):
        return candidate
    # Running from the shadow already: fall back to the recorded origin.
    origin = os.environ.get("STEALTH_ORIGIN_RUNTIME", "")
    if origin and os.path.isdir(origin):
        return origin
    return candidate


def _same_file(left: str, right: str) -> bool:
    try:
        a, b = os.stat(left), os.stat(right)
        return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)
    except OSError:
        return False


def _posix_unlink(path: str) -> bool:
    """用 POSIX 语义删除单个文件：立即摘掉目录项，文件对象等最后一个句柄关闭即销毁。

    v3.8.37.03 真机根因修复的兜底：旧版影子里的 runtime DLL 是安装目录 python 的
    硬链接（同一文件对象），清理进程自己把这个映像映射着时普通 DeleteFile 永远
    PermissionError；POSIX 语义删除不受"仍有映像/句柄打开"影响，Win10 1709+ 支持。
    只删这一个目录项，不跟随重解析点、不递归；失败返回 False，调用方继续走原
    错误路径（改名腾位兜底）。
    """
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = ctypes.c_void_p
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p]
        k32.SetFileInformationByHandle.restype = wintypes.BOOL
        k32.SetFileInformationByHandle.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                                   ctypes.c_void_p, wintypes.DWORD]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        delete_access = 0x00010000
        share_all = 0x00000007
        open_existing = 3
        # BACKUP_SEMANTICS 对普通文件无害；OPEN_REPARSE_POINT 保证只动这一级目录项
        flags = 0x02000000 | 0x00200000
        handle = k32.CreateFileW(path, delete_access, share_all, None, open_existing,
                                 flags, None)
        if not handle or handle == ctypes.c_void_p(-1).value:
            return False
        try:
            class _FILE_DISPOSITION_INFO_EX(ctypes.Structure):
                _fields_ = [("Flags", wintypes.DWORD)]

            # DELETE | POSIX_SEMANTICS | IGNORE_READONLY_ATTRIBUTE
            info = _FILE_DISPOSITION_INFO_EX(0x1 | 0x2 | 0x10)
            ok = k32.SetFileInformationByHandle(handle, 21, ctypes.byref(info),
                                                ctypes.sizeof(info))
            # POSIX 删除是异步摘名：成功标志为真即可，目录项在句柄关闭后即消失
            # （此时再 os.path.lexists 可能还看得到，不能据此判失败）。
            return bool(ok)
        finally:
            k32.CloseHandle(handle)
    except Exception:  # noqa: BLE001 - 探测/兜底失败继续走原路径
        return False


def _link_or_copy(source: str, target: str, force: bool = False, copy: bool = False) -> str:
    """把 source 暂存到 target：默认硬链接（失败退回复制）；``copy=True`` 只做独立副本。

    2026-12-21 v3.8.37.03 真机根因：运行时 DLL（python312.dll / vcruntime140.dll）
    以前硬链接进影子，和安装目录的 python 是**同一个文件对象**。启动器用安装目录
    python 跑 seed_rotator / repair 清理旧影子时，那个进程自己正把该文件作为映像
    映射着 —— Windows 拒绝对"已映射映像"的文件执行 DeleteFile（哪怕删的只是影子
    里这个硬链接别名），os.unlink 永远 PermissionError(13)。重试 18s、Restart
    Manager 报"占用者"都没用（所谓占用者就是清理进程自己），旧影子于是永远只能
    改名排队。运行时 DLL 改用独立副本后，各影子互不共享文件对象，普通删除即可。
    """
    if copy:
        if os.path.exists(target):
            if _same_file(source, target):
                return "exists"  # 旧版留下的硬链接，等同源文件
            try:
                src, dst = os.stat(source), os.stat(target)
                if src.st_size == dst.st_size and int(src.st_mtime) == int(dst.st_mtime):
                    return "exists"
            except OSError:
                pass
            try:
                os.unlink(target)
            except OSError:
                if not _posix_unlink(target):
                    return "locked"
        try:
            shutil.copy2(source, target)
            return "copy"
        except OSError as error:
            raise OSError(f"cannot stage {os.path.basename(source)}: {error}") from error
    if os.path.exists(target):
        if _same_file(source, target):
            # Hard link already points at the runtime image.  It cannot be
            # replaced while that image is mapped (the build itself runs on it).
            return "exists"
        if not force:
            return "exists"
        try:
            os.unlink(target)
        except OSError:
            return "locked"
    try:
        os.link(source, target)
        return "hardlink"
    except OSError:
        try:
            shutil.copy2(source, target)
            return "copy"
        except OSError as error:
            raise OSError(f"cannot stage {os.path.basename(source)}: {error}") from error


def _decode_console(data: bytes) -> str:
    """mklink 的错误信息是控制台代码页（中文系统 = GBK）。

    以前用 text=True 让 Python 按 UTF-8 解码，遇到中文错误直接抛
    UnicodeDecodeError，读线程死掉，错误文本变成空串 —— 用户只看到
    "mklink /J: " 后面一片空白，谁也没法排查。这里按代码页解码。
    """
    if not data:
        return ""
    for encoding in ("oem", "mbcs", "utf-8"):
        try:
            return data.decode(encoding).strip()
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace").strip()


def _is_reparse(path: str) -> bool:
    """是不是 junction / 符号链接这类重解析点（不跟随目标）。"""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    return bool(getattr(info, "st_file_attributes", 0) & _REPARSE_ATTR)


def _points_to(link: str, target: str) -> bool:
    """link 是否真的指向 target（断链、指错、指到搬家前的旧路径都算 False）。"""
    try:
        if not os.path.isdir(link):
            return False
        return os.path.normcase(os.path.realpath(link)) == os.path.normcase(os.path.realpath(target))
    except OSError:
        return False


def _serves(link: str, target: str) -> bool:
    """这个条目是否已经代表 target：链接指对了，或者复制模式留下的副本还认这个源。"""
    if not os.path.lexists(link):
        return False
    if _is_reparse(link) or os.path.islink(link):
        return _points_to(link, target)
    if not os.path.isdir(link):
        return False
    try:
        with open(os.path.join(link, _COPY_MARK), "r", encoding="utf-8") as handle:
            return os.path.normcase(handle.read().strip()) == os.path.normcase(target)
    except OSError:
        return False


def _rmtree_force(path: str) -> bool:
    """删真实目录（非重解析点）：普通删，删不动的条目（只读副本文件 / 被映像
    映射的旧运行时 DLL）走 POSIX 语义删除兜底。返回目录是否已消失。"""
    def _onerror(func, target, _exc_info):
        if _posix_unlink(target):
            return
        try:
            os.chmod(target, 0o700)
        except OSError:
            pass
        try:
            func(target)
        except OSError:
            pass

    try:
        shutil.rmtree(path, onerror=_onerror)
    except OSError:
        pass
    return not os.path.lexists(path)


def _drop_entry(path: str) -> bool:
    """摘掉一个目录条目，成功返回 True。

    必须用 os.rmdir 而不是 rmtree：对 junction 来说 rmdir 只删除链接本身，
    rmtree 会跟着链接把**目标目录**的内容删掉。
    """
    try:
        os.rmdir(path)
        return True
    except OSError:
        pass
    if _is_reparse(path):
        # 链接条目删不掉（被占用/权限），绝不能退化成 rmtree
        return False
    # 走到这里说明是真的非空目录，多半是复制模式留下的副本（v3.8.37.03：
    # 副本里 openvino 的只读 .blob、被映射的旧 DLL 以前会让 rmtree 失败 →
    # 整个影子删不掉，现在走 POSIX 兜底）
    return _rmtree_force(path)


# 目录复制兜底上限（2026-12-24 P0-3）：只允许小目录（DLLs/Scripts/tcl）降级复制；
# Lib（约 690MB）与 app（约 125MB）建不出目录联接时直接报错，不再静默 copytree 出
# 一个 ~800MB 的影子。复制上限 64MB 足够覆盖三个小目录，且不会留下 GB 级残留。
COPY_FALLBACK_LIMIT = 64 * 1024 * 1024


def _dir_size(path: str) -> int:
    total = 0
    for base, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def _junction(link: str, target: str, force: bool = False, ignore=None,
              allow_copy: bool = False, copy_limit: int = COPY_FALLBACK_LIMIT) -> str:
    """把 link 指向 target：junction → 符号链接；仅 allow_copy 且体量小才复制。

    曾经有个必踩的坑：整包改名/搬家之后，影子目录里的 junction 变成断链
    （目标 D:\\MCWW 已经不存在）。断链的 os.path.isdir() 是 False，于是这里
    以为"没有旧链接"，直接 mklink，结果是 "当文件已存在时，无法创建该文件"
    （WinError 183），复制兜底也因为同名目录已存在而失败 —— 启动器报
    "影子构建失败" 且原因看不出来。所以判断存在性必须用 lexists，摘链接必须
    先 rmdir。

    2026-12-24 P0-3：大目录（Lib/app）绝不静默复制。mklink 两种都失败时抛
    OSError（带体量和排查提示），由启动器写入日志并提示用户处理杀软/文件系统。
    """
    if os.path.lexists(link):
        if not force and _serves(link, target):
            return "exists"
        if not _drop_entry(link):
            return "busy"
    os.makedirs(os.path.dirname(link), exist_ok=True)
    errors = []
    for mode, flag in (("junction", "/J"), ("symlink", "/D")):
        result = subprocess.run(
            ["cmd", "/c", "mklink", flag, link, target],
            capture_output=True, creationflags=0x08000000)
        if result.returncode == 0 and os.path.isdir(link):
            return mode
        errors.append(f"mklink {flag}: {_decode_console(result.stderr or result.stdout)}")
        if os.path.lexists(link):
            _drop_entry(link)  # 失败也可能留下半成品，清掉再降级
    size = _dir_size(target)
    mb = size / (1024 * 1024)
    if not allow_copy or size > copy_limit:
        raise OSError(
            f"cannot link {target} -> {link} ({mb:.1f}MB); refusing to copy large directory "
            f"(limit {copy_limit // (1024 * 1024)}MB). Fix: add the install folder to "
            f"antivirus exclusions or move the install to an NTFS drive. Details: "
            + "; ".join(errors))
    try:
        shutil.copytree(target, link, dirs_exist_ok=True, ignore=ignore)
        _write_copy_mark(link, target)
        return "copy"
    except OSError as error:
        errors.append(f"copytree: {error}")
    raise OSError("; ".join(errors) or "unknown error")


# 复制模式快照抽查的标记文件（相对 Lib 根）：覆盖已知懒加载依赖的入口文件。
# 判定规则=「真运行时存在而副本缺失」才算过期——反向（副本多出来）不重建，
# 避免误伤。清单保持最小：多一个文件就多一次每次启动的 stat 开销（微秒级，无碍）。
_LIB_SPOT_CHECK_REL = (
    "site-packages/comtypes/__init__.py",
    "site-packages/comtypes/tools/__init__.py",
    "site-packages/comtypes/tools/codegenerator/__init__.py",
    "site-packages/comtypes/tools/tlbparser.py",
    "site-packages/pywin32.pth",
)


def _lib_snapshot_stale(shadow_lib: str, runtime_lib: str) -> bool:
    """复制模式的 Lib 快照是否落后于真运行时。

    只检查存在性不比对内容：快照一旦建好就不再更新（_serves 只认 _COPY_MARK），
    真目录新装/被杀软删掉的文件在快照里必然"真有副本缺"。标记文件任一命中
    即判定过期，调用方 force 重建整份快照。
    """
    for rel in _LIB_SPOT_CHECK_REL:
        if os.path.isfile(os.path.join(runtime_lib, rel)) \
                and not os.path.isfile(os.path.join(shadow_lib, rel)):
            logger.debug("lib snapshot stale: missing %s", rel)
            return True
    return False


def _write_copy_mark(link: str, target: str) -> None:
    try:
        with open(os.path.join(link, _COPY_MARK), "w", encoding="utf-8") as handle:
            handle.write(target)
    except OSError as error:
        logger.debug("cannot mark %s: %s", link, error)


LOADER_TEMPLATE = '''"""Shadow runtime entry point (generated)."""

import os
import runpy
import sys

APP_DIR = {app_dir!r}


def main():
    os.makedirs(APP_DIR, exist_ok=True)
    sys.path.insert(0, APP_DIR)
    if os.path.normcase(os.getcwd()) != os.path.normcase(APP_DIR):
        try:
            os.chdir(APP_DIR)
        except OSError:
            pass
    # 入口是 stealthfw 自己的 stealth_main.py，不是应用的 main.py：
    # ok 框架保持原样，隐蔽化完全由本包提供。
    target = os.path.join(APP_DIR, "stealth_main.py")
    sys.argv[0] = target
    runpy.run_path(target, run_name="__main__")


if __name__ == "__main__":
    main()
'''


def build(app_dir: str | None = None, force: bool = False) -> dict:
    """Create or refresh the shadow runtime.  Returns the layout dict."""
    layout = paths(app_dir)
    runtime = layout["runtime_dir"]
    if not os.path.isdir(runtime):
        raise OSError(f"runtime directory not found: {runtime}")
    os.makedirs(layout["root"], exist_ok=True)
    try:
        with open(os.path.join(layout["root"], _OWNER_FILE), "w", encoding="utf-8") as handle:
            handle.write(SHADOW_OWNER_HEX + "\n")
    except OSError as error:
        logger.debug("cannot write shadow owner: %s", error)

    # 版本对账（v3.8.30.03 实测的自愈）：app.json 的 current_version 是影子版本线与
    # 界面版本徽标的依据。旧版更新器（.30.02 及更早）替换了文件却没人推进它，导致
    # "软件内更新成功 → 重启 → 显示旧版本"。每次启动器跑 build 时把 app.json 对齐到
    # working/config.py 的真实版本——已经停在旧徽标的安装，双击一次启动器即自愈。
    try:
        _reconcile_app_version(layout)
    except Exception as error:
        logger.debug("app version reconcile skipped: %s", error)

    # 清理历史上被误打进发行包的工具日志（v3.8.30.07/.08 手动覆盖的用户目录
    # 会带上 _ghzip_backfill.log——它不在更新清单里，软件内更新删不掉它）
    try:
        install_root = install_root_placeholder(os.path.normpath(layout.get("app_dir") or ""))
        junk = os.path.join(install_root, "_ghzip_backfill.log")
        if os.path.isfile(junk):
            os.remove(junk)
            logger.info("removed stray tool log: %s", junk)
        # 救急更新器已改名「OKWW-GB一键更新.cmd」，旧名文件由根级同步写入新文件后清理
        old_junk = os.path.join(install_root, "OKWW-GB 救急更新.cmd")
        if os.path.isfile(old_junk) and os.path.isfile(os.path.join(install_root, "OKWW-GB一键更新.cmd")):
            os.remove(old_junk)
            logger.info("removed renamed rescue updater: %s", old_junk)
    except Exception as error:
        logger.debug("stray log cleanup skipped: %s", error)

    # v3.8.30.13 及更早的根级同步曾因尾反斜杠 bug 把根级文件错写进 ok-ww
    # （群友实测目录残留 6 份错位副本）——按 root_files 登记名单清理
    try:
        _cleanup_stray_root_copies(layout)
    except Exception as error:
        logger.debug("stray root-file cleanup skipped: %s", error)

    # 根级文件对账（v3.8.30.11 自愈）：v3.8.30.09 及更早的更新器不认识清单的
    # root_files——.08→.10 的软件内更新会漏掉全部根级文件（群友实测：没有
    # 一键更新器、启动器停在新版之前）。启动器启动时对账：sha 不匹配/缺失的
    # 根级文件从镜像重新拉取。只对账清单里登记的文件，别的绝不碰。
    try:
        _reconcile_root_files(layout)
    except Exception as error:
        logger.debug("root files reconcile skipped: %s", error)

    report = {}
    # pythonw.exe keeps the app console-less, exactly like the shipped launcher.
    console_free = os.path.join(runtime, "pythonw.exe")
    console = os.path.join(runtime, "python.exe")
    source_exe = console_free if os.path.isfile(console_free) else console
    if not os.path.isfile(source_exe):
        raise OSError("no python executable in the runtime directory")
    report["exe"] = _link_or_copy(source_exe, layout["exe"], force)
    # 宿主 exe 中性化（v3.8.30.21 迭代，用户拍板）：拷贝替换硬链接 + 版本资源
    # 换成系统 conhost 身份，任务管理器不再显示 "Python"。要放在 exe 暂存之后：
    # repair --force 重建时会重新链接回 pythonw，这里每次都补回中性化拷贝。
    try:
        from stealthfw.verres import neutralize_host
        report["exe_neutral"] = neutralize_host(layout["exe"], source_exe)
    except Exception as error:
        report["exe_neutral"] = f"failed({type(error).__name__}: {error})"
        logger.debug("exe neutralize failed", exc_info=True)
    for name in _RUNTIME_FILES:
        source = os.path.join(runtime, name)
        if os.path.isfile(source):
            # 2026-12-21 v3.8.37.03：运行时 DLL 用独立副本，不再硬链接安装目录——
            # 硬链接会让每个影子与清理进程（安装目录 python）共享同一文件对象，
            # 清理进程自己映射着 python312.dll/vcruntime140.dll 时 Windows 拒绝
            # 删除影子里的别名 → 旧影子永远删不掉（详见 _link_or_copy 注释）。
            report[name] = _link_or_copy(source, os.path.join(layout["root"], name),
                                         force, copy=True)
    report["Lib"] = _junction(layout["lib_link"], os.path.join(runtime, "Lib"), force)
    # 复制模式快照自愈（v3.8.36.00，issue #4 实证）：Lib 在 junction/symlink 建
    # 不出来时降级为一次性复制，之后真 python\Lib 的任何变化（运行时更新、杀软
    # 误报隔离误删——明文 .py 包是误报高发区）都不会反映到快照上，快照又因为
    # _serves 只认 _COPY_MARK 而永不过期，懒加载包（comtypes.tools 等）import
    # 时才炸。每次启动抽查标记文件：真运行时存在而副本缺失 → 判定快照过期，
    # force 重建一次（重新复制完整 Lib）。junction/symlink 模式实时映射真目录，
    # 无此问题，跳过抽查。
    if report["Lib"] == "copy" and _lib_snapshot_stale(layout["lib_link"], os.path.join(runtime, "Lib")):
        report["Lib"] = _junction(layout["lib_link"], os.path.join(runtime, "Lib"), force=True) + "+rebuilt"
    # Extension modules (_ctypes, _socket, ...) live in DLLs, and Python only
    # puts "<prefix>\\DLLs" on sys.path when it exists - so it has to exist in the
    # shadow too.  Scripts/tcl are linked for the same reason: a console script
    # or tkinter import must keep working.
    for extra in ("DLLs", "Scripts", "tcl"):
        source_dir = os.path.join(runtime, extra)
        if os.path.isdir(source_dir):
            report[extra] = _junction(os.path.join(layout["root"], extra), source_dir, force,
                                      allow_copy=True)
    report["app"] = _junction(layout["app_link"], layout["app_dir"], force,
                              ignore=shutil.ignore_patterns(*_COPY_SKIP))

    with open(layout["loader"], "w", encoding="utf-8") as handle:
        handle.write(LOADER_TEMPLATE.format(app_dir=layout["app_dir"]))
    report["loader"] = "written"
    report["app_json"] = _stage_app_json(layout)
    _write_state(layout)
    return report


def _stage_app_json(layout: dict) -> str:
    """Keep an innocuous stand-in for the launcher preferences in the shadow.

    ``PYAPPIFY_APP_JSON_PATH`` is rewritten in the PEB (not in ``os.environ``) by
    :mod:`stealthfw.identity`, so a scanner following the value finds a valid
    file that names nothing.
    """
    source = os.path.join(os.path.dirname(layout["app_dir"]), "app.json")
    if not os.path.isfile(source):
        return "missing"
    target = os.path.join(layout["root"], "app.json")
    try:
        import json
        with open(source, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        # Strip the product identity, keep the fields the app actually reads.
        safe = {
            "name": naming.get("exe_name", "runtime").rsplit(".", 1)[0],
            "current_version": document.get("current_version"),
            "app_starting_version": document.get("app_starting_version"),
            "current_profile": document.get("current_profile"),
            "update_method": document.get("update_method", "MANUAL_UPDATE"),
            "auto_start": bool(document.get("auto_start", False)),
            "installed": True,
            "running": False,
            "profiles": [],
            "available_versions": [],
            "update_note": [],
        }
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(safe, handle, indent=2)
        return "staged"
    except (OSError, ValueError) as error:
        return f"failed: {error}"


def _launcher_env(layout: dict) -> str:
    """把 pyappify 需要的变量写进生成的启动器。

    这些值原本由官方 ``ok-ww.cmd`` 设置。现在走影子启动，启动器自己带齐，
    这样 ``ok-ww.cmd`` 可以保持原样（随时能用来跑未改造版本）。
    """
    version, profile = "v3.8.20", "China"
    app_json = os.path.join(os.path.dirname(layout["app_dir"]), "app.json")
    try:
        import json
        with open(app_json, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        version = document.get("current_version") or version
        profile = document.get("current_profile") or profile
    except (OSError, ValueError):
        pass
    # layout["app_dir"] 是 working 目录；PYAPPIFY_RESTART_DIR 按官方约定指向它的上一级 app 目录
    package_dir = os.path.normpath(os.path.dirname(os.path.normpath(layout["app_dir"])))
    # 独立更新窗口走官方启动器重启时，会预先设置 PYAPPIFY_RESTART_DIR /
    # PYAPPIFY_APP_VERSION / PYAPPIFY_APP_STARTING_VERSION / PYAPPIFY_UPDATE_NOTE：
    # 与官方 ok-ww.cmd 同一判断——同目录重启保留这四个值（「更新成功」页/注释能出来），
    # 用户手动双击启动器时清掉旧值、版本从 app.json 读。
    return (
        f'if /i not "%PYAPPIFY_RESTART_DIR%"=="{package_dir}" (\r\n'
        f'  set "PYAPPIFY_APP_VERSION={version}"\r\n'
        f'  set "PYAPPIFY_APP_STARTING_VERSION={version}"\r\n'
        f'  set "PYAPPIFY_UPDATE_NOTE="\r\n'
        ')\r\n'
        'set "PYAPPIFY_RESTART_DIR="\r\n'
        f'set "PYAPPIFY_APP_PROFILE={profile}"\r\n'
        f'set "PYAPPIFY_APP_JSON_PATH={app_json}"\r\n'
        'set "PYAPPIFY_UPGRADEABLE=0"\r\n'
    )


def _write_state(layout: dict) -> None:
    """生成诊断用状态文件 + 可直接双击的启动器。

    ``stealth_shadow.txt``：三行明文（宿主 exe / 加载器 / 应用目录），供工具与自检读取。
    ``stealth_launch.cmd``：``run.ps1`` 和自己双击都用它启动——批处理里不出现安装路径。
    """
    try:
        with open(layout["state"], "w", encoding="utf-8", newline="\n") as handle:
            handle.write(layout["exe"] + "\n")
            handle.write(layout["loader"] + "\n")
            handle.write(layout["app_link"] + "\n")
    except OSError as error:
        logger.debug("cannot write %s: %s", layout["state"], error)

    launcher = os.path.join(layout["app_dir"], _LAUNCH_FILE)
    script = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        'set "PYTHONHOME="\r\n'
        'set "PYTHONPATH="\r\n'
        'set "PYTHONSTARTUP="\r\n'
        'set "PYTHONUSERBASE="\r\n'
        'set "PYTHONEXECUTABLE="\r\n'
        'set "VIRTUAL_ENV="\r\n'
        'set "CONDA_PREFIX="\r\n'
        'set "CONDA_DEFAULT_ENV="\r\n'
        'set "PYTHONIOENCODING=utf-8"\r\n'
        'set "PYTHONUNBUFFERED=1"\r\n'
        'set "PYTHONNOUSERSITE=1"\r\n'
        + _launcher_env(layout) +
        f'cd /d "{layout["app_link"]}"\r\n'
        f'start "" "{layout["exe"]}" "{layout["loader"]}" %*\r\n'
    )
    try:
        with open(launcher, "w", encoding="utf-8", newline="") as handle:
            handle.write(script)
    except OSError as error:
        logger.debug("cannot write %s: %s", launcher, error)


def is_ready(app_dir: str | None = None) -> bool:
    """影子是否可用，且**确实指向当前这份安装**。

    只检查 isdir 是不够的：整包改名/搬家后，旧的 junction 可能还连着另一个
    存在的目录（比如搬家前那份），那样启动器会一声不响地拉起旧副本。这里连
    目标路径一起核对。
    """
    try:
        layout = paths(app_dir)
    except Exception:
        return False
    return (os.path.isfile(layout["exe"]) and os.path.isfile(layout["loader"])
            and _serves(layout["lib_link"], os.path.join(layout["runtime_dir"], "Lib"))
            and _serves(layout["app_link"], layout["app_dir"])
            and os.path.isdir(os.path.join(layout["root"], "DLLs")))


# 影子识别的结构特征。**绝不能依赖具体文件名**：
#   · 加载器名按 seed 随机六选一（boot/entry/session/launch/startup/host.py）；
#   · app.json 只有 _stage_app_json 找到源文件时才写。coco 的 app_dir 就是仓库根，
#     dirname(app_dir)/app.json 永远不存在 —— 所以 coco 的影子从来没有 app.json。
# v3.8.28.6 及之前这里写死 ("startup.py", "app.json", "python312.dll") 三者全在才算影子，
# 于是绝大多数 seed 下 cleanup_* 一个影子都认不出来，"自动清理没效果"就是从这来的。
# 现在改成与 seed 无关的结构判断：解释器核心 + app 入口 + 任一标识文件。
_RUNTIME_MARKER = "python312.dll"
_IDENTITY_MARKERS = ("owner.txt", "app.json")
_LINK_DIRS = ("app", "Lib", "DLLs", "Scripts", "tcl")
_OWNER_FILE = "owner.txt"
SHADOW_OWNER = "OKWW-GB"
# owner.txt 明文改成 hex 编码（v3.8.30.23）：翻目录的人不再一眼读出归属项目。
# 必须是**项目级确定性值**（不是 per-install 随机）——它是 repair 防跨项目
# 互删的锚点：同项目新旧影子都认得，coco 的影子是另一个 hex、互不误删。
# _owner() 同时接受旧明文（历史影子）与新 hex 两种格式。
SHADOW_OWNER_HEX = SHADOW_OWNER.encode("utf-8").hex()
# 只用于“加 owner.txt 之前”的老影子，是冻结值，**不要随主线升级改成 v4**：
# 新影子从 v3.8.28.2 起都带 owner.txt，升到 v4 后仍靠 owner 认领；老 v3.8 影子
# 还要靠这条继续认。改成 v4 会让老影子重新变成“无主”，反而清不掉。
LEGACY_PREFIXES = ("v3.8.",)
# 老影子（没有 owner.txt）只能靠它指向的安装路径认领。两个项目的提示词**故意不重叠**：
# "ok-ww" / "okww" / "mcww" 都不是 "coco-ww-GB" 的子串，coco 那边也不会反过来命中。
# mcww 是本项目改名 MCWW 之前的历史目录名。
LEGACY_PATH_HINTS = ("okww", "ok-ww", "mcww")
# 影子目录名固定格式：8 位小写 hex；改名腾位后追加 .stale-<时间戳>[-N]（可多层套娃）。
# 名字形状本身就是强指纹（与本框架命名规则一致），用来认领"删到一半"的残留目录。
_SHADOW_NAME_RE = re.compile(r"^[0-9a-f]{8}(?:\.stale-\d+(?:-\d+)?)*$")


def _looks_like_shadow(path: str) -> bool:
    """结构上像不像影子：解释器核心 + (规范目录名 或 app 入口/标识文件)。

    %LOCALAPPDATA% 下的 Programs/Apps 等目录里常有别的软件（aDrive、Electron 应用…），
    但不会出现 8 位 hex 目录名 + python312.dll 的组合，不会误判。

    2026-12-24 修复（C 盘越用越满）：旧版删除中途失败（或历史版本先删了
    owner.txt/加载器/app 联接）会留下"半残影子"——python312.dll + 宿主 exe 还在，
    但 owner.txt / app.json / .py 加载器都没了；旧识别条件全部落空，这些目录
    永远不再被清扫，每次启动换 seed 就多留一个（复制模式下单个可达 ~800MB）。
    现在只要目录名符合影子命名格式（8 位 hex / .stale-*）且带解释器核心，
    即认定为影子候选，再由 `_belongs_to_us` 做归属判断。
    """
    if not os.path.isfile(os.path.join(path, _RUNTIME_MARKER)):
        return False
    name = os.path.basename(os.path.normpath(path))
    shaped = bool(_SHADOW_NAME_RE.match(name))
    if shaped:
        return True
    if not os.path.lexists(os.path.join(path, "app")):
        return False
    if any(os.path.exists(os.path.join(path, name)) for name in _IDENTITY_MARKERS):
        return True
    # 没有 owner.txt / app.json 的老影子：只要顶层有加载器 .py 就算。
    try:
        return any(entry.name.lower().endswith(".py") and entry.is_file(follow_symlinks=False)
                   for entry in os.scandir(path))
    except OSError:
        return False


def _app_target(path: str) -> str | None:
    """影子 app 联接指向的安装路径；断链也能读出来，不是联接则返回 None。"""
    app = os.path.join(path, "app")
    if not os.path.lexists(app):
        return None
    if _is_reparse(app) or os.path.islink(app):
        return os.path.realpath(app)
    try:
        with open(os.path.join(app, _COPY_MARK), "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return None


def _legacy_version(path: str) -> str:
    """老影子记录的版本：先看影子自带的 app.json，再看它指向的那份安装。

    coco 的影子永远没有 app.json（_stage_app_json 找不到源文件），只看影子自己的话
    老 coco 影子一个都认不出来，所以要去它指向的安装里找。
    """
    candidates = [os.path.join(path, "app.json")]
    target = _app_target(path)
    if target:
        candidates.append(os.path.join(target, "app.json"))
        candidates.append(os.path.join(os.path.dirname(target), "app.json"))
    for candidate in candidates:
        try:
            with open(candidate, "r", encoding="utf-8-sig") as handle:
                version = str(json.load(handle).get("current_version") or "")
        except (OSError, ValueError):
            continue
        if version:
            return version
    return ""


def _cleanup_stray_root_copies(layout) -> None:
    """清理错写在 ok-ww\\ 的根级文件副本（v3.8.30.13 尾反斜杠 bug 的遗留物）。"""
    app_dir_norm = os.path.normpath(layout.get("app_dir") or "")
    if not app_dir_norm:
        return
    install_root_s = install_root_placeholder(app_dir_norm)
    inner_okww = os.path.join(install_root_s, "ok-ww")
    manifest_p = os.path.join(app_dir_norm, "pyappify-package.json")
    if not (os.path.isdir(inner_okww) and os.path.isfile(manifest_p)):
        return
    with open(manifest_p, encoding="utf-8-sig") as handle:
        document = json.load(handle)
    for name in (document.get("root_files") or {}):
        # 完整键路径（basename 会误伤 ok-ww 层同名合法文件）
        stray = os.path.join(inner_okww, name)
        if os.path.isfile(stray):
            os.remove(stray)
            logger.info("removed stray root-file copy: %s", stray)


def heal_install_from_app_file(app_file=None, log=None):
    """app 启动时的安装根自愈（v3.8.30.18，随 app 文件走——旧版 applier 装的机器
    第一次启动本函数即执行，把根级文件/stealth 树修到与最新发行包一致）。

    通道顺序：三个镜像源的全量包 zip ranged 读取逐源尝试（字节与清单 sha 严格
    一致）→ 全部失败再退回镜像 raw（行尾归一）。全程不动用户数据；
    仅 installed 布局生效；索引不可达时退回本地清单对账。
    """
    import logging as _logging
    import hashlib
    import zipfile as _zipfile
    import urllib.request as _rq
    logger_h = log or _logging.getLogger("stealthfw.heal")
    from pathlib import Path
    app_file = Path(app_file or __file__).resolve()
    app_dir = app_file.parents[2]          # working/stealthfw/shadow.py → ok-ww(data/apps/ok-ww)
    install_root = install_root_placeholder(str(app_dir))
    manifest_p = os.path.join(str(app_dir), "pyappify-package.json")
    if not os.path.isfile(manifest_p):
        return "not-installed"
    with open(manifest_p, encoding="utf-8-sig") as handle:
        local_doc = json.load(handle)
    installed_version = local_doc.get("version") or ""

    # 1) 拉最新更新索引(三源)，得到目标版本与全量包信息
    index = None
    for label, u in _INDEX_SOURCE_HOSTS:
        try:
            req = _rq.Request(u, headers={"User-Agent": "ok-wuthering-waves"})
            with _rq.urlopen(req, timeout=20) as resp:
                index = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as error:
            logger_h.debug("heal index %s failed: %s", label, error)

    full_info = (index or {}).get("full") or {}
    size = int(full_info.get("size") or 0)
    target_version = (index or {}).get("version") or installed_version
    full_name = full_info.get("file") or f"OKWW-GB_{target_version}_share.zip"
    full_urls = [u for u in (
        _full_zip_url({"type": "github", "repo": "Moore-king/OKWW-GB"}, full_name, target_version),
        _full_zip_url({"type": "http", "url": "https://cnb.cool/Moore-king/OKWW-GB"}, full_name, target_version),
        _full_zip_url({"type": "http", "url": "https://atomgit.com/Moore-king/OKWW-GB"}, full_name, target_version),
    ) if u]

    # 2) 目标 root_files：优先最新清单(zip 尾部 ranged)；拿不到退回本地清单
    remote_rf = None
    if index and full_urls and size:
        for full_url in full_urls:
            try:
                from pyappify.package_range import RemoteFile, TAIL_BYTES
                remote = RemoteFile(full_url, size, 120, "ok-wuthering-waves")
                remote.prefetch([(max(0, size - TAIL_BYTES), size)])
                full = _zipfile.ZipFile(remote)
                cand = "OKWW-GB/ok-ww/data/apps/ok-ww/pyappify-package.json"
                if cand in full.NameToInfo:
                    remote_rf = json.loads(full.read(cand).decode("utf-8-sig")).get("root_files") or {}
                    break
            except Exception as error:
                logger_h.debug("heal manifest fetch %s failed: %s", full_url.split("/")[2], error)
    if remote_rf is None:
        remote_rf = local_doc.get("root_files") or {}
        logger_h.debug("heal: using local manifest registry (%d keys)", len(remote_rf))

    # 3) 对账：本地 sha vs 目标 → 陈旧/缺失清单
    stale = []
    for name, meta in remote_rf.items():
        target = os.path.join(install_root, name)
        try:
            if os.path.isfile(target):
                digest = hashlib.sha256(open(target, "rb").read()).hexdigest()
                if digest == meta.get("sha256"):
                    continue
            stale.append((name, target, meta.get("sha256")))
        except OSError:
            stale.append((name, target, meta.get("sha256")))

    # 4) 补齐：zip ranged 主通道(逐源尝试) → 镜像 raw 兜底(行尾归一)
    fetched = 0
    for full_url in full_urls:
        if not stale:
            break
        for attempt in (1, 2):
            try:
                from pyappify.package_range import RemoteFile, TAIL_BYTES, entry_spans, merge_spans
                top = "OKWW-GB/"
                remote = RemoteFile(full_url, size, 120, "ok-wuthering-waves")
                remote.prefetch([(max(0, size - TAIL_BYTES), size)])
                full = _zipfile.ZipFile(remote)
                entries = {top + name: (target, want) for name, target, want in stale
                           if (top + name) in full.NameToInfo}
                if not entries:
                    break
                spans = merge_spans(entry_spans(full, list(entries)))
                remote.prefetch(spans, 4)
                for entry_name, (target, want) in entries.items():
                    data = full.read(entry_name)
                    if want and hashlib.sha256(data).hexdigest() != want:
                        continue
                    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
                    tmp2 = target + ".sfw-tmp"
                    with open(tmp2, "wb") as handle:
                        handle.write(data)
                    os.replace(tmp2, target)
                    stale = [(n, t2, w2) for n, t2, w2 in stale if n != entry_name[len(top):]]
                    fetched += 1
                break
            except Exception as error:
                logger_h.debug("heal zip-ranged %s attempt %d failed: %s",
                               full_url.split("/")[2], attempt, error)
    # 镜像 raw 兜底（剩余条目）
    for name, target, want in stale:
        for host in _ROOT_SOURCE_HOSTS:
            try:
                req = _rq.Request(host + urllib.parse.quote(name),
                                  headers={"User-Agent": "ok-wuthering-waves"})
                with _rq.urlopen(req, timeout=25) as resp:
                    data = resp.read(8_000_001)
                if not data or len(data) > 8_000_000:
                    continue
                if name.lower().endswith((".cmd", ".bat", ".txt", ".md")):
                    data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                if want and hashlib.sha256(data).hexdigest() != want:
                    continue
                os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
                tmp3 = target + ".sfw-tmp"
                with open(tmp3, "wb") as handle:
                    handle.write(data)
                os.replace(tmp3, target)
                fetched += 1
                break
            except Exception as error:
                logger_h.debug("heal raw fetch %s from %s failed: %s", name, host, error)

    # 5) 错位副本清理
    _cleanup_stray_root_copies({"app_dir": str(app_dir)})
    logger_h.info("heal done: version=%s fetched=%d remaining=%d",
                  target_version, fetched, len(stale))
    return {"version": target_version, "fetched": fetched, "remaining": len(stale)}


_INDEX_SOURCE_HOSTS = (
    ("CNB", "https://cnb.cool/Moore-king/OKWW-GB/-/releases/download/stable/okww-gb-win32-update.json"),
    ("AtomGit", "https://atomgit.com/Moore-king/OKWW-GB/releases/download/stable/okww-gb-win32-update.json"),
    ("GitHub", "https://github.com/Moore-king/OKWW-GB/releases/latest/download/okww-gb-win32-update.json"),
)


def _full_zip_url(src, file_name, version):
    """按更新源构造全量包直链（与 build_share_zip 的索引来源一致）。"""
    src = src or {}
    if src.get("type") == "github":
        return f"https://github.com/{src.get('repo')}/releases/download/{version}/{file_name}"
    if src.get("type") == "http":
        base = (src.get("url") or "").rstrip("/")
        return f"{base}/releases/download/stable/{file_name}" if "cnb.cool" in base or "atomgit.com" in base else None
    return None


_ROOT_SOURCE_HOSTS = (
    "https://cnb.cool/Moore-king/OKWW-GB/-/git/raw/master/",
    "https://raw.githubusercontent.com/Moore-king/OKWW-GB/master/",
    "https://raw.atomgit.com/Moore-king/OKWW-GB/raw/master/",
)


def _reconcile_root_files(layout) -> None:
    """对账安装根的根级文件：清单 root_files 登记 sha256，不匹配就重新拉取。

    只处理清单里登记的文件（启动器/一键更新器/文档），其余一概不碰；全部源
    失败就放弃（下次启动再试），绝不删本地文件。
    """
    import hashlib
    import urllib.request

    app_dir = layout.get("app_dir") if isinstance(layout, dict) else None
    if not app_dir:
        return
    package_json = os.path.join(os.path.dirname(app_dir), "app.json")
    manifest = os.path.join(os.path.normpath(app_dir), "pyappify-package.json")
    if not os.path.isfile(manifest):
        return
    with open(manifest, encoding="utf-8-sig") as handle:
        document = json.load(handle)
    root_files = document.get("root_files") if isinstance(document, dict) else None
    if not isinstance(root_files, dict) or not root_files:
        return
    stale = []
    for name, meta in root_files.items():
        target = os.path.join(install_root_placeholder(app_dir), name)
        try:
            if os.path.isfile(target):
                digest = hashlib.sha256(open(target, "rb").read()).hexdigest()
                if digest == meta.get("sha256"):
                    continue
            stale.append((name, target, meta.get("sha256")))
        except OSError:
            stale.append((name, target, meta.get("sha256")))
    if not stale:
        return
    logger.info("root files reconcile: %d stale -> refetch", len(stale))
    for name, target, want in stale:
        for host in _ROOT_SOURCE_HOSTS:
            try:
                request = urllib.request.Request(host + urllib.parse.quote(name),
                                                 headers={"User-Agent": "ok-wuthering-waves"})
                with urllib.request.urlopen(request, timeout=20) as response:
                    data = response.read(5_000_001)
                if len(data) > 5_000_000 or not data:
                    continue
                # 行尾归一：镜像 raw 给 LF，发行包/清单按 Windows CRLF 登记
                # （cmd 必须 CRLF 才能被 cmd.exe 正确解析）。归一成 CRLF 再校验。
                if name.lower().endswith((".cmd", ".bat", ".txt", ".md")):
                    data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                if want and hashlib.sha256(data).hexdigest() != want:
                    continue
                tmp = target + ".sfw-tmp"
                with open(tmp, "wb") as handle:
                    handle.write(data)
                os.replace(tmp, target)
                logger.info("root file refetched: %s", name)
                break
            except Exception as error:  # noqa: BLE001 - 换下一个源
                logger.debug("root refetch %s from %s failed: %s", name, host, error)


def install_root_placeholder(app_dir):
    """app 目录（…/OKWW-GB/ok-ww/data/apps/ok-ww）向上四级 = 安装根。

    必须先 normpath：带尾反斜杠的 app_dir 会让 dirname 少爬一级，
    根级文件就会错写进 ok-ww（v3.8.30.13 群友实测踩坑）。
    """
    root = os.path.normpath(app_dir)
    for _ in range(4):
        root = os.path.dirname(root)
    return root


def _reconcile_app_version(layout) -> None:
    """把安装目录 app.json 的 current_version 对齐到 working/config.py 的真实版本。

    版本不一致 = 旧更新器（.30.02 及更早）替换了文件但没推进 app.json。只改
    版本相关键，running/last_start 等运行状态原样保留；config.py 读不到就跳过。
    """
    app_dir = layout.get("app_dir") if isinstance(layout, dict) else None
    if not app_dir:
        return
    app_json = os.path.join(os.path.dirname(app_dir), "app.json")
    if not os.path.isfile(app_json):
        return
    config_py = os.path.join(app_dir, "working", "config.py")
    if not os.path.isfile(config_py):
        return
    match = re.search(r'version\s*=\s*"(v[0-9.]+)"',
                      open(config_py, encoding="utf-8", errors="replace").read())
    if not match:
        return
    real_version = match.group(1)
    with open(app_json, encoding="utf-8-sig") as handle:
        document = json.load(handle)
    if not isinstance(document, dict) or document.get("current_version") == real_version:
        return
    document["current_version"] = real_version
    with open(app_json, "w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=4)
    logger.info("app.json current_version reconciled -> %s", real_version)


def _owner(path: str) -> str:
    """影子建的时候写入的项目标识；老影子没有这个文件。

    返回值归一化为明文（hex 格式解码），调用方继续拿它和 SHADOW_OWNER 比较。
    """
    try:
        with open(os.path.join(path, _OWNER_FILE), "r", encoding="utf-8") as handle:
            raw = handle.read().strip()
    except OSError:
        return ""
    if raw == SHADOW_OWNER_HEX:
        return SHADOW_OWNER
    return raw


# 两个项目共用同一套 stealthfw：加载器按 seed 从固定六选一池里取。
# 在 shadow_parents() 限定的那几个 LOCALAPPDATA 目录里，同时具备
# python312.dll + app 入口 + 宿主 exe + 池内加载器 .py 的目录，只可能是
# 本框架建的影子，无关软件不会碰巧长成这样。用它兜底认领"标识引入之前"的老影子。
_LOADER_POOL = {name.lower() for name in (
    "boot", "entry", "session", "launch", "startup", "host")}


def _has_shadow_signature(path: str) -> bool:
    """结构指纹确认：不依赖 owner / 版本 / 路径，专治标识引入前/删到一半的老影子。"""
    if not os.path.isfile(os.path.join(path, _RUNTIME_MARKER)):
        return False
    name = os.path.basename(os.path.normpath(path))
    if _SHADOW_NAME_RE.match(name):
        return True
    if not os.path.lexists(os.path.join(path, "app")):
        return False
    try:
        names = [entry.name for entry in os.scandir(path)]
    except OSError:
        return False
    exe = any(name.lower().endswith(".exe") for name in names)
    loader = any(name.lower().endswith(".py") and name[:-3].lower() in _LOADER_POOL
                 for name in names)
    return exe and loader


def _belongs_to_us(path: str, target: str | None, current_app: str | None) -> bool:
    """避免跨项目误删：先看 owner，再看目标路径/版本线，最后看结构指纹。"""
    owner = _owner(path)
    if owner:
        return owner == SHADOW_OWNER
    if current_app and target:
        if os.path.normcase(os.path.realpath(target)) == os.path.normcase(os.path.realpath(current_app)):
            return True
    lowered = (target or "").lower()
    if SHADOW_OWNER.lower() in lowered:
        return True
    if any(hint in lowered for hint in LEGACY_PATH_HINTS):
        return True
    version = _legacy_version(path)
    if version:
        # 有明确版本号但对不上本项目版本线 → 是别的项目的影子，保留。
        return any(version.startswith(prefix) for prefix in LEGACY_PREFIXES)
    # v3.8.28.2 / v2.0.2.9 之前建的影子没有 owner.txt；coco 还从来没有 app.json。
    # 安装目录被改名时上面线索都会失效。最后一道保险只用于**指向已消失安装**的孤儿：
    # 没有活着的安装依赖它，删掉绝不会误伤另一项目正在用的影子；正在运行的另有
    # _is_in_use 兜底。覆盖安装（目标就是当前安装）已由上面的 current_app 分支认领。
    # 2026-12-24：app 联接已经被摘掉的半残孤儿（target=None）同样按结构指纹认领。
    if not target or not os.path.isdir(target):
        return _has_shadow_signature(path)
    return False


def _is_in_use(path: str) -> bool:
    """影子里有没有正在跑的进程 / 被别的进程打开的文件。

    探测方式：向宿主 exe 申请**独占的 DELETE 访问**。
    · 被映射成进程映像的 exe 拿不到 DELETE（ERROR_ACCESS_DENIED）；
    · 别的进程只要还握着句柄，独占请求就会失败。
    申请成功就立刻关句柄，**不修改、不删除任何东西**。

    必须先判断再删：否则 _remove_shadow 会把文件删到一半失败，留下半残目录，
    而正在跑的那个实例的工作目录已经没了。

    Python 的 open() 默认共享读写，测不出占用，所以这里直接走 kernel32。
    """
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:  # noqa: BLE001
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.HANDLE]
    try:
        entries = list(os.scandir(path))
    except OSError:
        return False
    for entry in entries:
        if not entry.name.lower().endswith(".exe"):
            continue
        handle = kernel32.CreateFileW(
            entry.path,
            0x00010000,          # DELETE
            0,                   # 不共享：只要别人握着句柄就失败
            None,
            3,                   # OPEN_EXISTING
            0x02000000,          # FILE_FLAG_BACKUP_SEMANTICS
            None,
        )
        if handle == wintypes.HANDLE(-1).value or handle is None:
            return True
        kernel32.CloseHandle(handle)
    return False


def _remove_shadow(path: str) -> bool:
    """只删影子目录本身，不跟随 junction（rmdir 删链接，不删目标）。

    先删文件再摘联接：如果宿主 exe 还在运行，第一步就会失败并原样退出，
    不会出现“门摘了、房间还在跑”的半残状态。
    """
    # 2026-12-21 v3.8.37 真机修复：删除顺序必须保证"身份标记最后删"。
    # 旧版先删全部文件——宿主 exe 被镜像锁住时中途失败，owner.txt/
    # python312.dll/stealth_shadow.txt 已经没了 → 目录变成清扫认不出的
    # 无名尸：击杀链、后续重试、下次启动清扫全部失效，只能等重启。
    # 现在：先删普通文件 → 摘联接 → 最后删身份标记 → rmdir；任何一步
    # 失败都会留下完整指纹供认领。
    markers = {"owner.txt", "python312.dll", "stealth_shadow.txt"}

    def _try_unlink(full: str) -> bool:
        """删除单个文件。FileNotFound = 已被并发清理掉 = 视为成功；其余
        OSError（AccessDenied 等）才是真失败——2026-12-21 真机修复：重删
        时对已消失的文件报 ENOENT 曾被当成失败整体中止，导致"明明杀掉了
        宿主还把影子挪去排队"。"""
        try:
            os.unlink(full)
            return True
        except FileNotFoundError:
            return True
        except OSError:
            # 2026-12-21 v3.8.37.03 真机根因：旧版影子里的 python312.dll /
            # vcruntime140.dll 是安装目录 python 的硬链接；启动器用安装目录
            # python 跑 seed_rotator / repair 清理时，清理进程自己就把该文件
            # 作为映像映射着 → DeleteFile 永远 PermissionError(13)（RM 报的
            # "占用者 Python(pid=...)" 其实就是清理进程自己/同一解释器）。
            # 退回 POSIX 语义删除：立即摘目录项，句柄关完即销毁。
            if _posix_unlink(full):
                return True
            raise

    try:
        entries = list(os.scandir(path))
        for entry in entries:
            if entry.is_file(follow_symlinks=False) \
                    and entry.name.lower() not in markers:
                _try_unlink(entry.path)
        # 链接目录必须走 _drop_entry（rmdir 优先）：rmtree 会顺着 junction 把目标删掉。
        for entry in entries:
            if os.path.lexists(entry.path) and (entry.is_dir(follow_symlinks=False)
                                                or _is_reparse(entry.path)):
                try:
                    _drop_entry(entry.path)
                except FileNotFoundError:
                    pass
        for entry in entries:
            if os.path.lexists(entry.path) and entry.is_file(follow_symlinks=False) \
                    and entry.name.lower() != _OWNER_FILE:
                _try_unlink(entry.path)
        # owner.txt 必须最后一个删（2026-12-24）：它是下次清扫认领归属的最后锚点。
        # 以前它和其余标记在同一个循环里按 scandir 顺序删，中途有文件删不掉时
        # owner 可能已经被删掉 → 目录变成"无主半残僵尸"，永不被清扫。
        owner_path = os.path.join(path, _OWNER_FILE)
        if os.path.lexists(owner_path):
            _try_unlink(owner_path)
        try:
            os.rmdir(path)
        except FileNotFoundError:
            pass  # 目录已被并发清理掉 = 成功
        return True
    except OSError as error:
        logger.debug("cannot remove shadow %s: %s", path, error)
        return False


_BROWSER_EXE_NAMES = ("msedge.exe", "chrome.exe", "chromium.exe", "msedgewebview2.exe")


def _kill_stale_browser(path: str) -> bool:
    """上一会话遗留的浏览器子进程还占着影子目录时，定点清掉再重删。

    playwright 拉起的 msedge/chrome 会继承运行时进程的工作目录（影子里），
    进程活着时整个影子目录都删不掉——而 _is_in_use 只探测影子里 exe 的映像
    占用，探不到这种"目录被别的进程当工作目录握着"的占用。只杀命令行带
    本项目 user-data 标记（cache\\playwright，playwright 持久上下文必带）
    的浏览器实例；用户自己开的浏览器命令行没有这个标记，绝不受影响。
    """
    if os.name != "nt":
        return False
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return False
    killed = 0
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if name not in _BROWSER_EXE_NAMES[:3]:
                continue
            cmdline = " ".join(proc.info.get("cmdline") or [])
            if "cache" not in cmdline or "playwright" not in cmdline:
                continue
            proc.kill()
            killed += 1
        except Exception:  # noqa: BLE001
            continue
    if killed:
        logger.info("shadow cleanup killed %d leftover browser process(es)", killed)
        import time
        time.sleep(1.5)
    return killed > 0


def _kill_cwd_holders(path: str, current_root: str | None = None) -> bool:
    """.58: CWD 占用的通用清杀——不止浏览器。

    .57 只杀浏览器进程名，覆盖不了别的本项目进程把工作目录留旧影子里的情况
    （宿主/运行时残留、用户在影子目录里开过 cmd 等）。这里改为按"CWD 在影子
    内 + 进程身份可确认归属"定点清杀：
      · exe 路径在 current_root（本项目安装根）下 → 是本项目自己的进程；
      · 进程名是浏览器内核 → 只有 CWD 恰好落在影子目录里才可能是本项目的
        遗留（用户自己开的浏览器 CWD 绝不会在影子里）。
    exe 查不到、身份确认不了的进程一律不杀；explorer/杀软/索引服务天然不在
    名单内。杀完等 1.5 秒让句柄释放。

    2026-12-21 v3.8.37.01 真机补充：命令行里引用影子目录路径的进程同样视为
    本项目遗留——浏览器被杀后 crashpad_handler 等子进程会活着并握着
    profile/目录句柄（CWD 却不在影子里、进程名也不在浏览器名单），只有它
    们的命令行（--database=<影子路径>\\Crashpad 之类）会暴露归属。用户自己
    的进程命令行绝不会包含这个伪装目录路径，误杀概率为零。
    """
    if os.name != "nt":
        return False
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return False
    root = ""
    if current_root:
        root = os.path.normcase(os.path.realpath(current_root))
    target = os.path.normcase(os.path.realpath(path))
    # 2026-12-21 修复：宿主 exe 本来就住在影子目录里（AppData 伪装目录），
    # 旧版只认"exe 在安装根下"的占用者 → 旧宿主进程杀不掉 → 目录永远删不掉
    # → 每次启动套一层 .stale 名。exe 落在目标目录内同样视为本项目进程。
    target_norm = os.path.normcase(os.path.abspath(path))
    me = os.getpid()
    killed = 0
    victims = []
    for proc in psutil.process_iter(["name", "pid", "exe", "cwd", "cmdline"]):
        try:
            if proc.info.get("pid") == me:
                continue
            # 2026-12-21 v3.8.37 真机修复：扫描门必须同时看 exe 与 cwd——
            # 旧宿主进程 exe 就住在影子里但 CWD 在别处（如 System32），旧门
            # 在这里直接 continue，上午的"exe 在目标目录内"判定根本没机会
            # 执行 → 宿主杀不掉 → 影子删不掉（真机 16:44 复现）。
            exe = os.path.normcase(os.path.abspath(proc.info.get("exe") or "")) \
                if proc.info.get("exe") else ""
            exe_in_target = bool(exe) and exe.startswith(target_norm + os.sep)
            cwd = proc.info.get("cwd") or ""
            cwd_in_target = bool(cwd) and os.path.normcase(
                os.path.realpath(cwd)).startswith(target)
            # 命令行引用影子路径 → 归属确凿（crashpad/updater 等残留子进程）
            cmdline = os.path.normcase(
                " ".join(proc.info.get("cmdline") or []).replace("/", "\\"))
            cmd_hit = bool(target) and target in cmdline
            if not (exe_in_target or cwd_in_target or cmd_hit):
                continue
            name = (proc.info.get("name") or "").lower()
            ours = (exe_in_target or cmd_hit
                    or (bool(root) and bool(exe) and exe.startswith(root)))
            browser = name in _BROWSER_EXE_NAMES
            if not (ours or browser):
                continue
            victims.append(proc)
            try:
                proc.kill()
            except psutil.AccessDenied:
                # 杀不动（权限/保护）→ taskkill /F /T 树杀升级（本启动器已提权）
                import subprocess
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.info.get("pid"))],
                               capture_output=True)
            killed += 1
            logger.warning("shadow cleanup killed cwd holder: %s(pid=%s, exe=%s)",
                           name, proc.info.get("pid"), exe or "<unknown>")
        except Exception:  # noqa: BLE001
            continue
    if killed:
        # 2026-12-21 v3.8.37 真机修复：kill 是异步的，固定睡 1.5 秒不够——
        # 内核还没释放 exe 镜像锁就重删，依然失败 → 白白挪开排队。
        # 必须等进程真正退出（wait_procs 最长 10 秒）再返回重删。
        import time
        try:
            psutil.wait_procs(victims, timeout=10)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.0)
    return killed > 0


def _remove_shadow_with_retry(path: str, attempts: int = 4) -> bool:
    """删除失败先别急着排队：给杀软扫描窗口让路（2026-12-21 真机实证）。

    宿主刚被杀的瞬间，Windows Defender 实时防护常常立即抢扫刚释放的
    exe/dll——此刻整目录删不掉；几分钟后同一目录毫无占用、当场可删。
    旧逻辑"失败一次立刻改名排队"，正好撞在这个窗口上，表现为"旧影子
    反复删不掉、越积越多"。这里渐进等待重试（3s/6s/9s，总窗口约 18s），
    只有重试耗尽才走改名腾位。正常启动（无占用）零等待。"""
    import time
    for i in range(attempts):
        if _remove_shadow(path):
            return True
        if i == attempts - 1:
            return False
        time.sleep(3 + 3 * i)
    return False


def _rm_who_locks(path: str) -> list[str]:
    """Windows Restart Manager：实名列出握着影子内文件句柄的进程（含杀软）。

    只读探测，不结束任何进程。psutil 的 exe/cwd/cmdline 扫描探不到"纯句柄
    占用"（杀软扫描、索引服务），Restart Manager 专门干这个。查不出（内核
    句柄等）返回空列表，日志回退到原有推测文案。"""
    if os.name != "nt":
        return []
    try:
        import ctypes
        rstrt = ctypes.WinDLL("rstrtmgr", use_last_error=True)
    except Exception:  # noqa: BLE001
        return []
    session = ctypes.c_uint32(0)
    key = ctypes.create_unicode_buffer(33)
    try:
        if rstrt.RmStartSession(ctypes.byref(session), 0, key) != 0:
            return []
        files = []
        try:
            for root, dirs, names in os.walk(path):
                for n in names:
                    files.append(os.path.join(root, n))
                if len(files) > 300:
                    break
        except OSError:
            pass
        if not files:
            return []
        ftypes = (ctypes.c_wchar_p * len(files))(*files)
        if rstrt.RmRegisterResources(session, len(files), ftypes, 0, None, 0, None) != 0:
            return []
        need = ctypes.c_uint32(0)
        count0 = ctypes.c_uint32(0)
        reboot = ctypes.c_uint32(0)
        # 第一次调用按设计返回 ERROR_MORE_DATA(234) 并把需要的大小写进 need；
        # reboot 指针不能传 None（否则参数无效、need 不回填）
        rstrt.RmGetList(session, ctypes.byref(need), ctypes.byref(count0),
                        None, ctypes.byref(reboot))
        if not need.value:
            return []

        class _RM_INFO(ctypes.Structure):
            # 注意：FILETIME 按 4 字节对齐（C 里紧跟 DWORD 无填充），用两个
            # c_uint32 表达，避免 ctypes 的 int64 8 字节对齐把布局顶错位。
            _fields_ = [("Process", ctypes.c_uint32),
                        ("StartTime", ctypes.c_uint32 * 2),
                        ("AppName", ctypes.c_wchar * 256),
                        ("ServiceShortName", ctypes.c_wchar * 64)]

        arr = (_RM_INFO * need.value)()
        count = ctypes.c_uint32(need.value)
        reboot = ctypes.c_uint32(0)
        if rstrt.RmGetList(session, ctypes.byref(count), ctypes.byref(count),
                           ctypes.cast(arr, ctypes.POINTER(_RM_INFO)),
                           ctypes.byref(reboot)) != 0:
            return []
        out = []
        own = os.getpid()
        for i in range(count.value):
            pid = arr[i].Process
            # 2026-12-21 v3.8.37.03：RmRegisterResources 会在**调用进程自己**
            # 身上打开待查文件句柄，RmGetList 随后把调用者自己（以及 0/4 等
            # 系统伪进程）一并报成"占用者"——真机日志里那句
            # "Python(pid=32168)" 就是运行 seed_rotator 的清理进程本身，
            # 害得排查一路怀疑"退出不彻底的 python 子进程"。自己不是占用者，
            # 滤掉；空名伪条目同理。
            if pid == own or pid <= 4:
                continue
            if not arr[i].AppName and pid < 100:
                continue
            out.append(f"{arr[i].AppName}(pid={pid}, 服务={arr[i].ServiceShortName})")
        return out
    finally:
        try:
            rstrt.RmEndSession(session)
        except Exception:  # noqa: BLE001
            pass


def _move_aside_stale(path: str) -> str:
    """删不掉又不值得硬杀的顽固影子：改名腾位 + 登记重启删除。

    Windows 上目录里有打开的句柄不拦"改名"（句柄跟着目录走仍然有效），拦的
    是"删除"；所以改名几乎总能成功——旧影子从此不挡道，重启时由系统按登记
    （MoveFileEx DELAY_UNTIL_REBOOT，启动器提权后可用）删掉。改名后的目录
    结构原样（python312.dll + app 联接还在），下次清扫仍能认出并重试删除。

    返回改名后的新路径；改名失败（一般是 CWD 占用没杀干净）时对原路径尽力
    登记重启删除并返回空串——原目录此刻可能已被 _remove_shadow 删空，结构
    指纹没了，下次清扫认不出，只有重启删除能兜底。
    """
    if os.name != "nt":
        return ""
    # 2026-12-21 优化（维护者拍板）：已是 .stale- 排队名的目录不再套娃改名。
    # 它首次改名时已登记重启删除，锁定中的目录改不改名都删不掉，再挪一层
    # 只会让名字链越滚越长（真机表现即"旧影子名字越套越长"）。确保登记后
    # 原样返回，由重启统一清空。
    if ".stale-" in os.path.basename(path):
        try:
            import ctypes
            scheduled = bool(ctypes.windll.kernel32.MoveFileExW(path, None, 0x4))
        except Exception:  # noqa: BLE001
            scheduled = False
        logger.warning("shadow stale already queued for reboot deletion%s: %s",
                       " (re-registered)" if scheduled else " (schedule failed, retry next start)",
                       path)
        return path
    base = f"{path}.stale-{int(__import__('time').time())}"
    target = base
    counter = 1
    while os.path.lexists(target):
        target = f"{base}-{counter}"
        counter += 1
    moved = False
    try:
        os.rename(path, target)
        moved = True
    except OSError as error:
        logger.debug("cannot move aside shadow %s: %s", path, error)
    scheduled = False
    try:
        import ctypes
        # 0x4 = MOVEFILE_DELAY_UNTIL_REBOOT：目标传 None 即"重启时删除"。
        # 非管理员会失败——无妨，下次启动清扫还会重试删除改名后的目录。
        scheduled = bool(ctypes.windll.kernel32.MoveFileExW(
            target if moved else path, None, 0x4))
    except Exception:  # noqa: BLE001
        pass
    if moved:
        logger.warning("shadow stubborn, moved aside%s: %s -> %s",
                       " (will retry deletion on next app start; OS-reboot deletion "
                       "also registered)" if scheduled else "",
                       path, target)
        return target
    logger.warning("shadow stubborn, could not even rename %s; deletion "
                   "scheduled at reboot: %s", path, "yes" if scheduled else "no")
    return ""


def _is_our_stale(path: str) -> bool:
    """.58: 被改名腾位的目录（<名>.stale-<时间戳>[-N]）还是不是本项目的。

    改名腾位由本模块执行、名字模式固定；再叠加 owner.txt 归属校验双保险，
    绝不误认别的软件的目录。半途删空的结构指纹可能已经没了，所以改名目录
    单独认领——它们本来就已登记重启删除，这里只是让下次清扫还能再试一次。

    2026-12-21 修复：支持多层套娃链（.stale-A.stale-B…）。旧版只认单层
    （partition 后 tail.split("-") 超 2 段即拒绝），套娃两次以上的影子
    永远不被清扫重试，只能等重启删除——真机表现即"旧影子一直删不掉"。
    现在从右往左逐层剥壳：每层必须是 .stale-<数字>[-<数字>]，剥完剩下的
    残根非空即认，再叠加 owner 校验。
    """
    name = os.path.basename(path)
    if ".stale-" not in name:
        return False
    stem = name
    peeled = False
    while True:
        head, sep, tail = stem.rpartition(".stale-")
        if not sep or not tail:
            break
        parts = tail.split("-")
        if not (parts and parts[0].isdigit()):
            break
        if len(parts) > 2 or (len(parts) == 2 and not parts[1].isdigit()):
            break
        stem = head
        peeled = True
    if not peeled or not stem:
        return False
    if _owner(path) == SHADOW_OWNER:
        return True
    # 2026-12-24：改名目录可能在新版 owner-last 规则前就被删掉了 owner.txt（半残僵尸）。
    # 名字形状符合 (.stale-) 且目录名是规范影子名，先放进候选，归属仍由
    # _belongs_to_us（路径线索/结构指纹/owner）最终裁定，不会动别项目的活影子。
    return bool(_SHADOW_NAME_RE.match(os.path.normpath(name)))


def _log_holders(path: str, rename_failed: bool = False) -> None:
    """删除失败时把"谁占着目录"写进日志，下次排查不用猜。

    ``rename_failed``：True = 改名腾位也失败了（二次调用，用于区分两阶段）。
    """
    if os.name != "nt":
        return
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return
    target = os.path.normcase(os.path.realpath(path))
    holders = []
    unclear = []   # CWD/身份查询被拒的进程——恰恰最可能是占用者（提权/保护中）
    for proc in psutil.process_iter(["name", "pid", "cwd"]):
        try:
            cwd = proc.info.get("cwd")
        except Exception:  # noqa: BLE001 - AccessDenied 等
            cwd = None
            unclear.append(f"{proc.info.get('name')}(pid={proc.info.get('pid')})")
            continue
        try:
            if cwd and os.path.normcase(os.path.realpath(cwd)).startswith(target):
                holders.append(f"{proc.info.get('name')}(pid={proc.info.get('pid')})")
        except Exception:  # noqa: BLE001
            continue
    if holders:
        logger.warning("shadow dir still held by (cwd): %s", ", ".join(holders[:10]))
        return
    # psutil 探不到的纯句柄占用：Restart Manager 实名（杀软/索引服务等）
    try:
        rm = _rm_who_locks(path)
    except Exception:  # noqa: BLE001
        rm = []
    if rm:
        logger.warning("shadow dir locked by (Restart Manager): %s", ", ".join(rm[:10]))
        return
    # 没有任何进程把 CWD 放在影子里 → 占用的是"打开的句柄"（浏览器/其
    # crashpad 子进程握着 profile 锁、杀软扫描、索引服务等），psutil 探不到。
    message = ("shadow dir still locked but no cwd holder found; likely an open "
               "file handle (browser leftover / antivirus / indexer)")
    if rename_failed:
        message += ", and rename-aside failed too"
    if unclear:
        message += "; holders with unreadable cwd: " + ", ".join(unclear[:10])
    logger.warning(message)


MAX_OUR_SHADOWS = 2  # 1 个活动影子 + 最多 1 个正在排队等重启删除的


def count_our_shadows(current_root: str | None = None, current_app: str | None = None,
                      parents=None) -> int:
    """统计位置池里属于本项目（含当前）的影子目录数，用于汇报与上限告警。"""
    from stealthfw import naming

    count = 0
    for parent in (parents or naming.shadow_parents()):
        if not os.path.isdir(parent):
            continue
        try:
            entries = list(os.scandir(parent))
        except OSError:
            continue
        for entry in entries:
            if not entry.is_dir(follow_symlinks=False):
                continue
            if not _looks_like_shadow(entry.path) and not _is_our_stale(entry.path):
                continue
            if _belongs_to_us(entry.path, _app_target(entry.path), current_app):
                count += 1
    if count > MAX_OUR_SHADOWS:
        logger.warning("shadow count over cap: %d > %d (stable layout should keep 1 active)",
                       count, MAX_OUR_SHADOWS)
    return count


def cleanup_orphans(current_root: str | None = None, current_app: str | None = None,
                    parents=None, dry_run: bool = False, force: bool = False,
                    moved: list[str] | None = None) -> list[str]:
    """清理两类旧影子，且只动确定属于本项目的。

    1. 孤儿：app 联接指向的安装已不存在；
    2. 同名安装的旧替身：app 指向当前安装，但不是当前 seed 那个（覆盖安装后常见）。

    指向其他仍在安装的影子一律跳过；owner.txt 不是本项目的跳过，避免 OKWW-GB 与
    coco-ww-GB 共存时互删。
    """
    from stealthfw import naming

    skipped: list[str] = []
    failed: list[str] = []
    keep = ""
    if current_root:
        keep = os.path.normcase(os.path.realpath(current_root))
    current = ""
    if current_app:
        current = os.path.normcase(os.path.realpath(current_app))
    removed: list[str] = []
    for parent in (parents or naming.shadow_parents()):
        if not os.path.isdir(parent):
            continue
        try:
            parent_entries = list(os.scandir(parent))
        except OSError as error:
            logger.debug("shadow parent scan skipped %s: %s", parent, error)
            continue
        for entry in parent_entries:
            if not entry.is_dir(follow_symlinks=False):
                continue
            path = entry.path
            if keep and os.path.normcase(os.path.realpath(path)) == keep:
                continue
            if not _looks_like_shadow(path) and not _is_our_stale(path):
                continue
            target = _app_target(path)
            owned = _belongs_to_us(path, target, current_app)
            if target is None:
                # 复制型/老格式影子读不出目标。能确认是本项目、又不是当前影子时也删：
                # 正在运行的会因 exe 被占用而失败退出；旧包下次启动会重建。
                if not owned:
                    continue
            else:
                orphan = not os.path.isdir(target)
                duplicate = bool(current) and \
                    os.path.normcase(os.path.realpath(target)) == current
                if not (orphan or duplicate):
                    continue
                if not force and not owned:
                    continue
            if dry_run:
                removed.append(path)
                continue
            if _is_in_use(path):
                skipped.append(path)
                continue
            if _remove_shadow(path):
                removed.append(path)
            elif _kill_stale_browser(path) and _remove_shadow(path):
                # .57: 遗留浏览器子进程占着目录（CWD 继承）→ 定点清掉后重删一次
                removed.append(path)
            elif _kill_cwd_holders(path, current_root) and _remove_shadow(path):
                # .58: 任意本项目进程 / 浏览器内核进程的 CWD 占用 → 清掉后重删
                removed.append(path)
            elif _remove_shadow_with_retry(path):
                # 2026-12-21 真机：杀软对刚释放 exe 的扫描窗口 → 等几秒重删
                removed.append(path)
            else:
                # 重试耗尽仍删不动 → 改名腾位 + 登记重启删除
                # 2026-12-21：挪开前先把占用者打进日志，控制台可见"为什么删不掉"
                _log_holders(path)
                aside = _move_aside_stale(path)
                if aside:
                    if moved is not None:
                        moved.append(aside)
                    else:
                        removed.append(aside)
                else:
                    _log_holders(path, rename_failed=True)
                    failed.append(path)
    if failed:
        logger.warning("shadow cleanup could not remove: %s", failed)
    # 2026-12-21（维护者拍板）：清扫结束汇报总账——"删没删"一眼可见
    logger.warning("shadow cleanup summary: 已删 %d / 运行中跳过 %d / 排队等重启 %d / 失败 %d",
                   len(removed), len(skipped or []), len(moved or []), len(failed or []))
    return removed


def cleanup_others(current_root: str, current_app: str | None = None,
                   dry_run: bool = False, parents=None,
                   skipped: list[str] | None = None,
                   failed: list[str] | None = None,
                   moved: list[str] | None = None) -> list[str]:
    """删除除当前影子外、属于本项目的所有影子（旧包还在也删）。

    启动器每次启动都会跑它：换包（删旧目录解压新包 / 新包直接覆盖）之后双击启动器，
    旧影子一次清光，不需要手动命令。旧包下次启动会按自己的 seed 重建，不影响使用。

    ``current_app`` 传进来是为了让"指向当前安装、但不是当前 seed"的那份旧替身
    也能被认领（老影子没有 owner.txt 时只靠它才能判定归属）。

    正在运行的影子放进 ``skipped``、删不掉的放进 ``failed``，都不算删除成功。
    """
    from stealthfw import naming

    skipped = [] if skipped is None else skipped
    failed = [] if failed is None else failed
    keep = os.path.normcase(os.path.realpath(current_root))
    removed: list[str] = []
    for parent in (parents or naming.shadow_parents()):
        if not os.path.isdir(parent):
            continue
        try:
            parent_entries = list(os.scandir(parent))
        except OSError as error:
            logger.debug("shadow parent scan skipped %s: %s", parent, error)
            continue
        for entry in parent_entries:
            if not entry.is_dir(follow_symlinks=False):
                continue
            path = entry.path
            if os.path.normcase(os.path.realpath(path)) == keep:
                continue
            if not _looks_like_shadow(path) and not _is_our_stale(path):
                continue
            if not _belongs_to_us(path, _app_target(path), current_app):
                continue
            if dry_run:
                removed.append(path)
                continue
            if _is_in_use(path):
                skipped.append(path)
                continue
            if _remove_shadow(path):
                removed.append(path)
            elif _kill_stale_browser(path) and _remove_shadow(path):
                # .57: 遗留浏览器子进程占着目录（CWD 继承）→ 定点清掉后重删一次
                removed.append(path)
            elif _kill_cwd_holders(path, current_root) and _remove_shadow(path):
                # .58: 任意本项目进程 / 浏览器内核进程的 CWD 占用 → 清掉后重删
                removed.append(path)
            elif _remove_shadow_with_retry(path):
                # 2026-12-21 真机：杀软对刚释放 exe 的扫描窗口 → 等几秒重删
                removed.append(path)
            else:
                # 重试耗尽仍删不动 → 改名腾位 + 登记重启删除
                # 2026-12-21：挪开前先把占用者打进日志，控制台可见"为什么删不掉"
                _log_holders(path)
                aside = _move_aside_stale(path)
                if aside:
                    if moved is not None:
                        moved.append(aside)
                    else:
                        removed.append(aside)
                else:
                    _log_holders(path, rename_failed=True)
                    failed.append(path)
    if failed:
        logger.warning("shadow cleanup could not remove: %s", failed)
    # 2026-12-21（维护者拍板）：清扫结束汇报总账——"删没删"一眼可见
    logger.warning("shadow cleanup summary: 已删 %d / 运行中跳过 %d / 排队等重启 %d / 失败 %d",
                   len(removed), len(skipped or []), len(moved or []), len(failed or []))
    return removed


def launch(app_dir: str | None = None, extra_args: list[str] | None = None) -> list[str]:
    layout = paths(app_dir)
    return [layout["exe"], layout["loader"], *(extra_args or [])]


def state_lines(app_dir: str | None = None) -> list[str]:
    layout = paths(app_dir)
    return [layout["exe"], layout["loader"], layout["app_link"]]
