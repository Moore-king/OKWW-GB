"""Applies a downloaded update package after the app exits.

Started by :func:`pyappify.package_update.update_to_version` as::

    python -I <app>/.update/package_apply.py <app>/.update/package-job.json

from a copy of this file, in its own console window. It uses only the
standard library and imports nothing from the app or from ``pyappify``, so it
keeps working while it replaces the bundled Python's site-packages.

An update package is a zip laid out like the portable install: the app's
files under ``data/apps/<name>/``, next to whatever the install root holds
(the launcher cmds), which updates leave alone. All of it may sit in one top
folder (``<name>/data/apps/<name>/``), as in the portable archive:

- a **full** package holds every file of the version plus
  ``data/apps/<name>/pyappify-package.json`` (the version and the size and
  sha256 of each file, relative to the app folder);
- an **incremental** package holds the added and modified files, the new
  ``pyappify-package.json`` and a ``changes.json`` with ``added``,
  ``modified``, ``deleted``, ``added_dir`` and ``deleted_dir``, in the format
  of MirrorChyan's incremental packages, so theirs apply the same way. It sits
  at the zip's root or in the top folder; its paths start at either.

Steps: wait for the app to exit (stopping it after a grace period), move every
file the update replaces or deletes into a backup folder, write the new files,
check their sha256 against the new ``pyappify-package.json``, then restart the
app. On any failure the backup is moved back; a failed incremental update is
retried once with the full package. Files that are in neither version's file
list (user data, settings, logs) are never touched.

Files Windows keeps locked (the running ``python.exe`` and loaded DLLs) can
still be renamed, so they are moved aside like any other file. Whatever
cannot be deleted right away is listed in ``.update/leftovers.json`` and
removed on a later start.
"""
import ctypes
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

PACKAGE_FILE = "pyappify-package.json"
CHANGES_FILE = "changes.json"
# 2: packages may wrap everything in one top folder. Build tools check this to
# know the app can apply their packages.
PACKAGE_LAYOUT = 2
UPDATE_DIR = ".update"
LEFTOVERS_FILE = "leftovers.json"
LOG_FILE = "update.log"
APP_STOP_TIMEOUT_SECONDS = 15
SUCCESS_CLOSE_DELAY_SECONDS = 3
DOWNLOAD_CHUNK = 1024 * 256
# Never written or deleted by an update, whatever a package lists.
PROTECTED_TOP_LEVEL = {UPDATE_DIR, "repo", "app.json", "update-settings.json"}


class ApplyError(RuntimeError):
    pass


class RecoveryRequired(ApplyError):
    """The previous installation couldn't be restored completely."""


PORTABLE_LAUNCHER = "pyappify-launcher.exe"


def launcher_path(app_dir, package=None):
    """Derive the only permitted root target from the installed folder layout."""
    directory = os.path.realpath(app_dir)
    apps, name = os.path.split(directory)
    data = os.path.dirname(apps)
    if os.path.basename(apps).lower() != "apps" or os.path.basename(data).lower() != "data":
        return None
    if package is not None and (package.get("platform") != "win32" or package.get("app") != name):
        return None
    root = os.path.dirname(data)
    if not os.path.isfile(os.path.join(root, name + ".cmd")):
        return None
    return os.path.join(root, name + ".exe")


def sync_launcher(app_dir, package, previous_hashes=()):
    """Last step of a verified update. Never replace an unrecognized root file."""
    target = launcher_path(app_dir, package)
    if not target:
        return False
    record = manifest_files(package).get(PORTABLE_LAUNCHER)
    exists = os.path.lexists(target)
    if exists:
        if not previous_hashes:
            return False
        if os.path.islink(target) or not os.path.isfile(target) or sha256_file(target) not in previous_hashes:
            if not record:
                raise ApplyError("Cannot downgrade with a custom launcher. Move it out of the app folder first.")
            return False
    if not record:
        if exists:
            os.remove(target)
        return exists
    fd, staged = tempfile.mkstemp(dir=os.path.dirname(target))
    try:
        with os.fdopen(fd, "wb") as dest, open(os.path.join(app_dir, PORTABLE_LAUNCHER), "rb") as src:
            shutil.copyfileobj(src, dest, DOWNLOAD_CHUNK)
        if sha256_file(staged) != record.get("sha256"):
            raise ApplyError("Portable launcher checksum mismatch")
        if exists:
            if os.path.islink(target) or sha256_file(target) not in previous_hashes:
                raise ApplyError("Launcher changed during update")
            os.replace(staged, target)
        else:
            try:
                if os.name == "nt":
                    os.rename(staged, target)
                else:
                    os.link(staged, target)
            except FileExistsError:
                return False
    finally:
        try:
            os.remove(staged)
        except FileNotFoundError:
            pass
    return True


# --- helpers ------------------------------------------------------------------


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_relative_path(rel):
    """``rel`` as a normalized relative path, or ApplyError if it leaves its folder."""
    rel = str(rel).replace("\\", "/").strip("/")
    parts = [part for part in rel.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts) or ":" in parts[0]:
        raise ApplyError("Unsafe path in update package: {!r}".format(rel))
    return "/".join(parts)


def safe_relative(rel):
    """``rel`` as a normalized path in the app folder that an update may change."""
    rel = safe_relative_path(rel)
    if rel.split("/")[0] in PROTECTED_TOP_LEVEL:
        raise ApplyError("Update package may not change {!r}".format(rel))
    return rel


def native(app_dir, rel):
    return os.path.join(app_dir, *rel.split("/"))


def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as source:
        return json.load(source)


def manifest_files(package):
    files = package.get("files") if isinstance(package, dict) else None
    return files if isinstance(files, dict) else {}


def is_cache_only(directory):
    """Whether ``directory`` holds nothing but ``__pycache__`` folders and empty folders."""
    for _root, dirs, files in os.walk(directory):
        dirs[:] = [name for name in dirs if name != "__pycache__"]
        if files:
            return False
    return True


# --- process control ----------------------------------------------------------


def _is_running(pid):
    if os.name == "nt":
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x00100000 | 0x1000, False, int(pid))  # SYNCHRONIZE | QUERY_LIMITED
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    return True


def _wait_exit(pid, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not _is_running(pid):
            return True
        time.sleep(0.2)
    return not _is_running(pid)


def stop_app(pid, grace_seconds, log):
    if not pid or not _is_running(pid):
        return True
    log.info("Waiting up to %s seconds for the app (PID %s) to exit...", grace_seconds, pid)
    if _wait_exit(pid, grace_seconds):
        return True
    log.info("The app is still running. Stopping it.")
    try:
        os.kill(int(pid), 15)
    except OSError as error:
        log.warning("Could not stop PID %s: %s", pid, error)
    if _wait_exit(pid, APP_STOP_TIMEOUT_SECONDS):
        return True
    log.error("The app (PID %s) did not exit. Close it and update again.", pid)
    return False


# --- leftovers of locked files ------------------------------------------------


def _leftovers_path(app_dir):
    return os.path.join(app_dir, UPDATE_DIR, LEFTOVERS_FILE)


def remove_leftovers(app_dir):
    """Delete files an earlier update could not; keep listing those still locked."""
    path = _leftovers_path(app_dir)
    try:
        leftovers = read_json(path)
    except (OSError, ValueError):
        return
    remaining = []
    for item in leftovers if isinstance(leftovers, list) else []:
        try:
            if os.path.isdir(item):
                shutil.rmtree(item)
            elif os.path.exists(item):
                os.remove(item)
        except OSError:
            remaining.append(item)
    try:
        if remaining:
            with open(path, "w", encoding="utf-8") as target:
                json.dump(remaining, target)
        else:
            os.remove(path)
    except OSError:
        pass


def _add_leftover(app_dir, item):
    path = _leftovers_path(app_dir)
    try:
        leftovers = read_json(path)
    except (OSError, ValueError):
        leftovers = []
    if item not in leftovers:
        leftovers.append(item)
    with open(path, "w", encoding="utf-8") as target:
        json.dump(leftovers, target)


# --- applying -----------------------------------------------------------------


class Transaction:
    """Moves replaced and deleted files into a backup folder so they can be restored."""

    def __init__(self, app_dir, backup_dir, log):
        self.app_dir = app_dir
        self.backup_dir = backup_dir
        self.log = log
        self.moved = []     # (rel, backup path)
        self.written = []   # rel of files written that did not exist before

    def move_aside(self, rel):
        path = native(self.app_dir, rel)
        if not os.path.lexists(path):
            return False
        backup = native(self.backup_dir, rel)
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        os.replace(path, backup)
        self.moved.append((rel, backup))
        return True

    def write(self, rel, zip_file, info):
        path = native(self.app_dir, rel)
        existed = self.move_aside(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "wb") as target, zip_file.open(info) as source:
                shutil.copyfileobj(source, target, DOWNLOAD_CHUNK)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)
        if not existed:
            self.written.append(rel)

    def rollback(self):
        failed = 0
        for rel in reversed(self.written):
            try:
                os.remove(native(self.app_dir, rel))
            except FileNotFoundError:
                pass
            except OSError as error:
                failed += 1
                self.log.error("Could not remove new file %s: %s", rel, error)
        for rel, backup in reversed(self.moved):
            path = native(self.app_dir, rel)
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                os.replace(backup, path)
            except OSError as error:
                failed += 1
                self.log.error("Could not restore %s: %s", rel, error)
        return failed == 0

    def discard_backup(self):
        # Delete what can be deleted; the renamed python.exe and DLLs of this
        # running updater stay locked until it exits, so a later start removes them.
        shutil.rmtree(self.backup_dir, ignore_errors=True)
        if os.path.exists(self.backup_dir):
            _add_leftover(self.app_dir, self.backup_dir)


def _zip_name(name):
    return str(name).replace("\\", "/").strip("/")


def _is_package_file(name):
    parts = name.split("/")
    # data/apps/<name>/pyappify-package.json, optionally in one top folder.
    # OKWW-GB 发行包顶层是两级（OKWW-GB/ok-ww/...），所以 6 级也认——
    # 6 级时 parts[-4:-2] 仍是 [data, apps]（v3.8.30.06 实测修复增量更新报错）。
    return parts[-1] == PACKAGE_FILE and len(parts) in (4, 5, 6) and parts[-4:-2] == ["data", "apps"]


def app_prefix(names):
    """``data/apps/<name>/``、``<top>/data/apps/<name>/`` 或 ``<top>/<top2>/data/apps/<name>/``:
    the folder of the package's ``pyappify-package.json``."""
    prefixes = {name[:-len(PACKAGE_FILE)] for name in map(_zip_name, names) if _is_package_file(name)}
    if len(prefixes) != 1:
        raise ApplyError("The update package has no data/apps/<name>/{}".format(PACKAGE_FILE))
    return prefixes.pop()


def _top_folder(prefix):
    """The top folder(s) of ``prefix`` with their slash, or ''.

    官方布局 prefix 含 4 个斜杠（可选 1 级顶层）；OKWW-GB 是 5 个（两级顶层
    OKWW-GB/ok-ww/），两级都剥掉，增量包里的路径才能对齐 app 目录。
    """
    count = prefix.count("/")
    if count == 4:
        return ""
    if count == 5:
        return prefix.split("/", 2)[0] + "/" + prefix.split("/", 2)[1] + "/"
    return prefix


def app_relative(name, prefix):
    """``name`` (from the zip's root, or from its top folder) relative to the app
    folder, or None for a file outside it or one an update never changes."""
    name = _zip_name(name)
    top = _top_folder(prefix)
    if not name.startswith(prefix) and top and (top + name).startswith(prefix):
        name = top + name
    if not name.startswith(prefix):
        return None
    rel = safe_relative_path(name[len(prefix):])
    return None if rel.split("/")[0] in PROTECTED_TOP_LEVEL else rel


def _changes_name(names, prefix):
    """Where the package's changes.json is: the zip's root or its top folder, else None."""
    for name in (CHANGES_FILE, _top_folder(prefix) + CHANGES_FILE):
        if name in names:
            return name
    return None


def _zip_members(zip_file):
    """{path relative to the app folder: ZipInfo} of the app files in the package."""
    prefix = app_prefix(info.filename for info in zip_file.infolist())
    changes = (CHANGES_FILE, _top_folder(prefix) + CHANGES_FILE)
    members = {}
    for info in zip_file.infolist():
        if info.is_dir() or _zip_name(info.filename) in changes:
            continue
        rel = app_relative(info.filename, prefix)
        if rel is not None:
            if rel in members:
                raise ApplyError("Duplicate file in package: {}".format(rel))
            members[rel] = info
    return members


def validate_identity(old_package, package, expected_version=None):
    if not isinstance(package, dict) or package.get("format") != 1:
        raise ApplyError("Unsupported package format")
    for field in ("app", "profile", "platform"):
        if not old_package.get(field) or package.get(field) != old_package[field]:
            raise ApplyError("Update package has a different {}".format(field))
    if not package.get("version") or (expected_version is not None and package["version"] != expected_version):
        raise ApplyError("Unexpected package version")


def plan_changes(zip_file, old_package, expected_version=None):
    """(writes, deletes, deleted_dirs, new_package, incremental) for a package."""
    members = _zip_members(zip_file)
    if PACKAGE_FILE not in members:
        raise ApplyError("The update package has no {}".format(PACKAGE_FILE))
    new_package = json.loads(zip_file.read(members[PACKAGE_FILE]).decode("utf-8-sig"))
    validate_identity(old_package, new_package, expected_version)
    files = new_package.get("files")
    if not isinstance(files, dict) or not files:
        raise ApplyError("Missing package file list")
    for rel, record in files.items():
        if (safe_relative(rel) != rel or rel == PACKAGE_FILE or not isinstance(record, dict)
                or not isinstance(record.get("size"), int) or not isinstance(record.get("sha256"), str)):
            raise ApplyError("Invalid manifest entry: {}".format(rel))
    old_files = manifest_files(old_package)
    names = {_zip_name(info.filename): info for info in zip_file.infolist()}
    prefix = app_prefix(names)
    if prefix.rstrip("/").split("/")[-1] != new_package["app"]:
        raise ApplyError("Unexpected package folder")
    declared = set(files) | {PACKAGE_FILE}
    if not set(members) <= declared:
        raise ApplyError("Archive includes undeclared app files")
    removed = {safe_relative(rel) for rel in old_files if rel not in files}
    changes_name = _changes_name(names, prefix)
    if changes_name:
        changes = json.loads(zip_file.read(names[changes_name]).decode("utf-8-sig"))

        def rels(key):
            found = (app_relative(name, prefix) for name in changes.get(key) or [])
            return [rel for rel in found if rel is not None]

        writes = set(rels("added") + rels("modified")) | {PACKAGE_FILE}
        changed = {rel for rel in files if files[rel] != old_files.get(rel)}
        if not changed <= writes or writes != set(members) or set(rels("deleted")) != removed:
            raise ApplyError("Incremental contents do not match the manifest")
        return sorted(writes), sorted(removed), rels("deleted_dir"), new_package, True
    if set(members) != declared:
        raise ApplyError("Full archive is missing declared files")
    return list(members), [safe_relative(rel) for rel in removed], [], new_package, False


def _root_writes(zip_file, names, prefix, new_package, old_package):
    """(zip_entry, disk_name) 列表：发行包根级文件的写入计划（OKWW-GB 补丁）。

    根级文件（启动器/一键更新器/文档）在 app 目录之外，官方机制不覆盖；
    v3.8.30.06→.08 的群友目录缺「一键更新器」就是根级文件无法随更到达。
    清单的 ``root_files`` 登记 sha256：与包内字节校验一致才写，写不进不回滚
    app 目录（根级写入独立进行，失败只记日志）。
    """
    root_files = new_package.get("root_files") or {}
    if not root_files:
        return []
    top = prefix.split("/", 1)[0] + "/" if prefix.count("/") >= 4 else ""
    if not top:
        return []
    out = []
    for name, meta in root_files.items():
        entry = top + name
        if entry not in names:
            continue
        if old_package:
            old_meta = (old_package.get("root_files") or {}).get(name)
            if old_meta and old_meta.get("sha256") == meta.get("sha256"):
                continue  # 根级文件没变，不重写
        out.append((entry, name))
    return out


def unchanged_files(app_dir, new_package, writes, old_package=None):
    """The files of ``writes`` already on disk as the new version has them.

    A file both versions list with the same sha256 counts as unchanged when its
    size on disk matches: hashing thousands of files the update does not change
    is slow (virus scanners inspect every DLL read). The others are hashed.
    """
    files = manifest_files(new_package)
    old_files = manifest_files(old_package or {})
    same = set()
    for rel in writes:
        expected = files.get(rel)
        path = native(app_dir, rel)
        if not expected or not os.path.isfile(path) or os.path.getsize(path) != expected.get("size"):
            continue
        old = old_files.get(rel)
        if (old and old.get("sha256") == expected.get("sha256")) or sha256_file(path) == expected.get("sha256"):
            same.add(rel)
    return same


def check_base(app_dir, old_package, writes, deletes, log):
    """An incremental package only fits files still as the installed version has them."""
    old_files = manifest_files(old_package)
    for rel in deletes + [rel for rel in writes if rel in old_files]:
        expected = old_files.get(rel)
        path = native(app_dir, rel)
        if not expected:
            continue
        if not os.path.isfile(path) or os.path.getsize(path) != expected.get("size") \
                or sha256_file(path) != expected.get("sha256"):
            raise ApplyError("{} differs from the installed version's copy".format(rel))


def verify(app_dir, new_package, writes):
    """Check the written files' sha256 and that every other file of the version exists."""
    files = manifest_files(new_package)
    written = set(writes)
    for rel, expected in files.items():
        path = native(app_dir, rel)
        if not os.path.isfile(path):
            raise ApplyError("{} is missing after the update".format(rel))
        if os.path.getsize(path) != expected.get("size"):
            raise ApplyError("{} has the wrong size after the update".format(rel))
        if rel in written and sha256_file(path) != expected.get("sha256"):
            raise ApplyError("{} has the wrong sha256 after the update".format(rel))


def _remove_cache_only_dirs(app_dir, rels, log):
    for rel in sorted(set(rels), key=lambda item: item.count("/"), reverse=True):
        directory = native(app_dir, rel)
        if os.path.isdir(directory) and is_cache_only(directory):
            try:
                shutil.rmtree(directory)
            except OSError as error:
                log.warning("Could not remove folder %s: %s", rel, error)


def apply_package(app_dir, package_path, log, check_incremental_base=True, expected_version=None, repair=False,
                  progress=None):
    """Apply the package at ``package_path``; return the new package metadata.

    ``progress(stage, done, total, message)``（可选）用于向独立更新窗口报告
    备份/替换/校验进度；缺省不回调。
    """
    app_dir = os.path.normpath(app_dir)   # 尾反斜杠会让安装根少爬一级(.14 实测群友踩坑)
    old_package = read_json(os.path.join(app_dir, PACKAGE_FILE))
    backup_dir = os.path.join(app_dir, UPDATE_DIR, "backup-{}".format(int(time.time() * 1000)))
    with zipfile.ZipFile(package_path) as zip_file:
        writes, deletes, deleted_dirs, new_package, incremental = plan_changes(zip_file, old_package, expected_version)
        if incremental and repair:
            raise ApplyError("Repair requires a full package")
        log.info("%s package for %s: %d files to write, %d to delete.",
                 "Incremental" if incremental else "Full", new_package.get("version"),
                 len(writes), len(deletes))
        if incremental and check_incremental_base:
            check_base(app_dir, old_package, writes, deletes, log)
        if not incremental:
            # A full package repairs: files already right are not rewritten.
            same = unchanged_files(app_dir, new_package, writes, None if repair else old_package)
            writes = [rel for rel in writes if rel not in same]
            log.info("%d files are already up to date; writing %d.", len(same), len(writes))
        members = _zip_members(zip_file)
        raw_names = {_zip_name(i.filename): i for i in zip_file.infolist() if not i.is_dir()}
        prefix = app_prefix(raw_names)
        transaction = Transaction(app_dir, backup_dir, log)
        root_writes = _root_writes(zip_file, raw_names, prefix, new_package, old_package)
        total_steps = max(1, len(deletes) + len(writes) + len(root_writes))
        progress_state = {"done": 0, "last": 0.0}

        def advance(message):
            progress_state["done"] += 1
            if progress is None:
                return
            now = time.monotonic()
            if progress_state["done"] >= total_steps or now - progress_state["last"] >= 0.1:
                progress_state["last"] = now
                try:
                    progress("apply", progress_state["done"], total_steps, message)
                except Exception:
                    pass

        if progress is not None:
            try:
                progress("apply", 0, total_steps, "Preparing files")
            except Exception:
                pass
        try:
            for rel in deletes:
                transaction.move_aside(rel)
                advance("Removing old files")
            for rel in writes:
                transaction.write(rel, zip_file, members[rel])
                advance("Replacing files")
            if progress is not None:
                try:
                    progress("verify", None, None, "Verifying files")
                except Exception:
                    pass
            verify(app_dir, new_package, writes)
            # 根级文件：写到安装根（app 目录外，独立于事务；先校验 sha 再原子替换）
            import hashlib as _hashlib
            install_root = app_dir
            for _ in range(4):
                install_root = os.path.dirname(install_root)
            for entry, name in root_writes:
                data = zip_file.read(entry)
                meta = (new_package.get("root_files") or {}).get(name) or {}
                if meta.get("sha256") and _hashlib.sha256(data).hexdigest() != meta["sha256"]:
                    log.info("root file %s sha mismatch; skipped", name)
                    advance("Updating launcher files")
                    continue
                target = os.path.join(install_root, name)
                os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
                tmp = target + ".sfw-tmp"
                with open(tmp, "wb") as handle:
                    handle.write(data)
                os.replace(tmp, target)
                log.info("root file updated: %s", name)
                advance("Updating launcher files")
            # 旧清单里有、新清单没有的根级文件 = 上游删除 → 同步删除
            # （仅当本地字节与旧 sha 一致才删，防止误删用户改过的同名文件）
            old_rf = (old_package or {}).get("root_files") or {}
            new_rf = new_package.get("root_files") or {}
            for name, meta in old_rf.items():
                if name in new_rf:
                    continue
                target = os.path.join(install_root, name)
                if os.path.isfile(target):
                    try:
                        digest = _hashlib.sha256(open(target, "rb").read()).hexdigest()
                        if not meta.get("sha256") or digest == meta["sha256"]:
                            os.remove(target)
                            log.info("root file removed: %s", name)
                    except OSError:
                        log.info("root file %s removal skipped", name)
            # 清理错位副本：尾反斜杠 bug 时代曾把根级文件写进 <安装根>\ok-ww\
            # （v3.8.30.13 群友实测 6 份）——按新清单名单把 ok-ww\ 下的同名散副本清掉
            inner_okww = os.path.join(install_root, "ok-ww")
            if os.path.isdir(inner_okww):
                for name in new_rf:
                    # 按“完整键路径”清理——basename 会误伤 ok-ww 层同名合法文件
                    # （stealth/STEALTH.md 与 ok-ww/STEALTH.md 同名，.16 实测误删）
                    stray = os.path.join(inner_okww, name)
                    if os.path.isfile(stray):
                        try:
                            os.remove(stray)
                            log.info("removed stray root-file copy: %s", stray)
                        except OSError:
                            log.info("stray %s removal skipped", stray)
            old_hash = manifest_files(old_package).get(PORTABLE_LAUNCHER, {}).get("sha256")
            new_hash = manifest_files(new_package).get(PORTABLE_LAUNCHER, {}).get("sha256")
            if old_hash != new_hash or (repair and new_hash):
                sync_launcher(app_dir, new_package, (old_hash,) if old_hash else ())
        except Exception:
            if progress is not None:
                try:
                    progress("rollback", None, None, "Restoring previous files")
                except Exception:
                    pass
            log.info("Restoring the previous version's files...")
            if not transaction.rollback():
                raise RecoveryRequired("Restore failed. Recovery files retained at {}".format(backup_dir))
            log.info("Restored.")
            transaction.discard_backup()
            raise
    parents = ["/".join(rel.split("/")[:-1]) for rel in deletes if "/" in rel]
    _remove_cache_only_dirs(app_dir, deleted_dirs + parents, log)
    transaction.discard_backup()
    return new_package


def download(url, target, sha256, log, timeout=60):
    log.info("Downloading the full package...")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "pyappify"})
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=timeout) as response, open(target, "wb") as output:
        for chunk in iter(lambda: response.read(DOWNLOAD_CHUNK), b""):
            output.write(chunk)
            digest.update(chunk)
    if sha256 and digest.hexdigest().lower() != sha256.lower():
        raise ApplyError("The full package's sha256 does not match")
    return target


# --- job ----------------------------------------------------------------------


def relaunch(job, log, env_updates):
    info = job.get("relaunch") or {}
    argv = info.get("argv")
    if not argv:
        log.info("No restart command was recorded; start the app yourself.")
        return None
    env = os.environ.copy()
    pythonpath = info.get("pythonpath")
    if pythonpath is None:
        env.pop("PYTHONPATH", None)
    else:
        env["PYTHONPATH"] = pythonpath
    for name, value in env_updates.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    kwargs = {"cwd": info.get("cwd") or None, "env": env, "close_fds": True}
    if os.name == "nt":
        gui = os.path.basename(argv[0]).lower() == "pythonw.exe"
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | (
            subprocess.DETACHED_PROCESS if gui else subprocess.CREATE_NEW_CONSOLE
        )
    else:
        kwargs["start_new_session"] = True
    try:
        process = subprocess.Popen(argv, **kwargs)
    except OSError as error:
        log.error("Could not restart the app: %s", error)
        return None
    log.info("Restarted the app (PID %s).", process.pid)
    return process


def _report(job, stage, done=None, total=None, message=None, result=None, rolled_back=None):
    """Write job progress for the independent updater window (best effort)."""
    path = job.get("progress_file") if isinstance(job, dict) else None
    if not path:
        return
    data = {
        "stage": stage,
        "done": done,
        "total": total,
        "message": message or "",
        "version": job.get("version"),
        "previous_version": job.get("previous_version"),
        "updated_at": time.time(),
    }
    if result is not None:
        data["result"] = result
    if rolled_back is not None:
        data["rolled_back"] = bool(rolled_back)
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass


def run_job(job, log):
    """Apply ``job``; return whether the app is now on the new version."""
    app_dir = job["app_dir"]
    version = job["version"]
    log.info("Updating %s from %s to %s", app_dir, job.get("previous_version"), version)
    _report(job, "stopping", message="Waiting for the app to exit")
    remove_leftovers(app_dir)
    if not stop_app(job.get("pid"), job.get("exit_timeout", 10), log):
        _report(job, "failed", result="failed", rolled_back=True, message="The app did not exit")
        return False

    def _apply_progress(stage, done=None, total=None, message=None):
        _report(job, stage, done=done, total=total, message=message)

    updated = False
    rolled_back = True
    try:
        apply_package(app_dir, job["package_path"], log, expected_version=version,
                      repair=job.get("repair", False), progress=_apply_progress)
        updated = True
    except RecoveryRequired as error:
        log.error("%s", error)
        rolled_back = False
        _report(job, "failed", result="failed", rolled_back=False, message=str(error))
        return False
    except Exception as error:
        log.error("Update failed: %s", error)
        fallback = job.get("full_fallback")
        if fallback:
            log.info("Retrying with the full package.")
            try:
                path = fallback.get("path")
                if not path or not os.path.isfile(path):
                    path = download(fallback["url"], os.path.join(
                        os.path.dirname(job["package_path"]), "full.zip"), fallback.get("sha256"), log)
                apply_package(app_dir, path, log, expected_version=version,
                              repair=job.get("repair", False), progress=_apply_progress)
                updated = True
            except RecoveryRequired as error:
                log.error("%s", error)
                rolled_back = False
                _report(job, "failed", result="failed", rolled_back=False, message=str(error))
                return False
            except Exception as full_error:
                log.error("The full package failed too: %s", full_error)
                rolled_back = True
        else:
            rolled_back = True

    if updated:
        notes = job.get("update_note") or []
        env = {
            "PYAPPIFY_APP_VERSION": version,
            "PYAPPIFY_APP_STARTING_VERSION": job.get("previous_version") or version,
            "PYAPPIFY_RESTART_DIR": os.path.abspath(app_dir),
            "PYAPPIFY_UPDATE_NOTE": json.dumps(notes, ensure_ascii=False) if notes else "",
        }
        # app.json 的 current_version 是影子版本线与界面版本徽标的依据。
        # relaunch 带的 PYAPPIFY_APP_VERSION 只在"由 applier 拉起"的那次启动生效；
        # 用户手动退出再双击启动器时没人写回，版本徽标会退回旧版（v3.8.30.02 实测）。
        # 所以在应用成功后立刻把 app.json 推进到新版本。app.json 同时持有运行状态
        # （running/last_start/update_state），只改版本相关三个键，其余原样保留。
        try:
            app_json_path = os.path.join(app_dir, "app.json")
            if os.path.isfile(app_json_path):
                with open(app_json_path, encoding="utf-8") as handle:
                    document = json.load(handle)
                if isinstance(document, dict):
                    document["current_version"] = version
                    document["app_starting_version"] = job.get("previous_version") or version
                    document["update_note"] = notes if notes else []
                    document["update_state"] = "idle"
                    document["update_target_version"] = None
                    document["update_error"] = None
                    with open(app_json_path, "w", encoding="utf-8") as handle:
                        json.dump(document, handle, ensure_ascii=False, indent=4)
                    log.info("app.json current_version -> %s", version)
        except Exception as error:
            log.info("app.json version bump failed: %s", error)
        log.info("Updated to %s.", version)
    else:
        env = {}
        log.info("The app stays on %s.", job.get("previous_version"))
    for path in job.get("cleanup") or []:
        try:
            os.remove(path)
        except OSError:
            pass
    if updated:
        _report(job, "done", result="success", rolled_back=False, message="Updated")
    else:
        _report(job, "failed", result="failed", rolled_back=rolled_back,
                message="Update failed" if not rolled_back else "Update failed, previous version restored")
    relaunch(job, log, env)
    return updated


def _setup_logging(log_path):
    log = logging.getLogger("pyappify.package_apply")
    log.setLevel(logging.INFO)
    log.propagate = False
    if sys.stdout is not None:
        stream = logging.StreamHandler(sys.stdout)
        stream.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", "%H:%M:%S"))
        log.addHandler(stream)
    try:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
    except OSError:
        pass
    return log


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -I package_apply.py <package-job.json>")
        return 2
    job_path = os.path.abspath(argv[0])
    job = read_json(job_path)
    log = _setup_logging(os.path.join(os.path.dirname(job_path), LOG_FILE))
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW("Updating to {}".format(job.get("version")))
        except Exception:
            pass
    try:
        succeeded = run_job(job, log)
    except Exception as error:
        log.exception("Update failed unexpectedly.")
        try:
            _report(job, "failed", result="failed", rolled_back=False, message=str(error))
        except Exception:
            pass
        succeeded = False
    finally:
        try:
            os.remove(job_path)
        except OSError:
            pass
    if succeeded:
        if not job.get("no_close_delay"):
            time.sleep(SUCCESS_CLOSE_DELAY_SECONDS)
        return 0
    if sys.stdin and sys.stdin.isatty():
        try:
            input("Update failed. Press Enter to close this window.")
        except (EOFError, KeyboardInterrupt):
            pass
    return 1


if __name__ == "__main__":
    sys.exit(main())
