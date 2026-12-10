"""Shadow runtime builder that never uses mklink (copy mode).

Why this exists
    stealthfw.shadow.build() links the runtime into %LOCALAPPDATA% with
    mklink /J.  On some machines that call fails (filesystem, security
    software, group policy, cloud-synced folders), and the original code
    raised immediately, so the whole stealth layer fell back to the raw
    pythonw.exe.  This builder copies instead of linking, so it always works;
    it costs about 700 MB of disk.

Behaviour
    * stable layout: derived from the seed in stealth.json (never from a
      stale stealth_shadow.txt, which used to point at an old install)
    * skips reparse points (broken/circular junctions) and locked files
    * skips regenerable folders (cache/logs/screenshots) inside the app dir
    * writes loader / app.json / stealth_shadow.txt / stealth_launch.cmd with
      stealthfw's own helpers, so runtime behaviour matches a real shadow

Usage (put next to OKWW-GB 启动.cmd or inside the working folder)
    python shadow_copybuild.py             build
    python shadow_copybuild.py --status    print ROOT= / READY=
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_RE = re.compile(r'"seed"\s*:\s*"([0-9a-fA-F]{32})"')
REPARSE_ATTR = 0x400
SKIP_IN_APP = {"cache", "logs", "screenshots", "__pycache__", ".git"}


def find_working_dir() -> str:
    for candidate in (
        os.path.join(HERE, "ok-ww", "data", "apps", "ok-ww", "working"),
        os.path.join(HERE, "data", "apps", "ok-ww", "working"),
        HERE,
    ):
        if os.path.isfile(os.path.join(candidate, "stealthfw", "__init__.py")):
            return os.path.abspath(candidate)
    raise SystemExit("working folder not found (need stealthfw/__init__.py)")


WORK = find_working_dir()
sys.path.insert(0, WORK)

from stealthfw import naming, shadow  # noqa: E402


# ---------------------------------------------------------------- seed
def read_seed() -> str:
    try:
        with open(os.path.join(WORK, "stealth.json"), "r", encoding="utf-8-sig") as handle:
            text = handle.read()
    except OSError:
        return ""
    found = SEED_RE.findall(text)
    return found[-1] if found else ""


def write_seed() -> str:
    path = os.path.join(WORK, "stealth.json")
    seed = hashlib.sha256(os.urandom(32)).hexdigest()[:32]
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            text = handle.read()
    except OSError:
        text = ""
    if not text.strip():
        text = "{\n}\n"
    brace = text.find("{")
    at = brace + 1 if brace >= 0 else 0
    text = text[:at] + '\n  "seed": "%s",' % seed + text[at:]
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
        print("[seed] generated and stored")
    except OSError as error:
        print("[seed] write failed: %s (using a temporary seed)" % error)
    return seed


def stable_seed() -> str:
    return read_seed() or write_seed()


# ---------------------------------------------------------------- layout
def resolve_layout() -> dict:
    try:
        naming.install(stable_seed())
    except Exception as error:  # noqa: BLE001
        print("[warn] naming init failed: %s" % error)
    layout = dict(shadow.paths(WORK))
    return layout


# ---------------------------------------------------------------- fs
def remove_path(path: str) -> str:
    if not os.path.lexists(path):
        return "absent"
    if os.path.islink(path):
        try:
            os.unlink(path)
            return "unlinked"
        except OSError:
            return "locked"
    if os.path.isdir(path):
        try:
            os.rmdir(path)
            return "removed"
        except OSError:
            try:
                shutil.rmtree(path, ignore_errors=True)
                return "removed"
            except OSError:
                return "locked"
    try:
        os.chmod(path, 0o666)
    except OSError:
        pass
    try:
        os.remove(path)
        return "removed"
    except PermissionError:
        alt = "%s.old%d" % (path, os.getpid())
        try:
            os.replace(path, alt)
            print("[warn] in use, moved aside: %s" % os.path.basename(alt))
            return "renamed"
        except OSError:
            return "locked"


def copy_file(src: str, dst: str) -> str:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        state = remove_path(dst)
        if state == "locked":
            try:
                same = os.path.getsize(dst) == os.path.getsize(src)
            except OSError:
                same = False
            if same:
                print("[warn] target in use but same size, keep it: %s" % os.path.basename(dst))
                return "kept"
            raise SystemExit("target locked and different, close ok-ww first: %s" % dst)
    shutil.copy2(src, dst)
    return "copy"


def _is_reparse(path: str) -> bool:
    try:
        stat = os.lstat(path)
    except OSError:
        return True
    return bool(getattr(stat, "st_file_attributes", 0) & REPARSE_ATTR)


def copy_tree(src: str, dst: str, skip: set[str] | None = None) -> list[str]:
    """Recursive copy that tolerates broken links and locked files."""
    skip = skip or set()
    skipped: list[str] = []
    os.makedirs(dst, exist_ok=True)
    try:
        entries = list(os.scandir(src))
    except OSError as error:
        return [str(error)]
    for entry in entries:
        if entry.name in skip:
            continue
        target = os.path.join(dst, entry.name)
        if _is_reparse(entry.path):
            skipped.append(entry.path)
            continue
        try:
            if entry.is_dir(follow_symlinks=False):
                skipped.extend(copy_tree(entry.path, target, skip))
            else:
                shutil.copy2(entry.path, target)
        except (OSError, shutil.Error):
            skipped.append(entry.path)
    return skipped


# ---------------------------------------------------------------- build
def build_copy() -> dict:
    layout = resolve_layout()
    runtime = layout["runtime_dir"]
    root = layout["root"]
    if not os.path.isdir(runtime):
        raise SystemExit("runtime folder missing: %s" % runtime)
    os.makedirs(root, exist_ok=True)
    report: dict[str, str] = {}

    console_free = os.path.join(runtime, "pythonw.exe")
    console = os.path.join(runtime, "python.exe")
    src_exe = console_free if os.path.isfile(console_free) else console
    if not os.path.isfile(src_exe):
        raise SystemExit("no pythonw.exe / python.exe in runtime")
    print("[copy] host: %s" % os.path.basename(src_exe))
    report["exe"] = copy_file(src_exe, layout["exe"])

    for name in shadow._RUNTIME_FILES:
        source = os.path.join(runtime, name)
        if os.path.isfile(source):
            report[name] = copy_file(source, os.path.join(root, name))

    for name, dest in (("Lib", layout["lib_link"]),
                       ("DLLs", os.path.join(root, "DLLs")),
                       ("Scripts", os.path.join(root, "Scripts")),
                       ("tcl", os.path.join(root, "tcl"))):
        source = os.path.join(runtime, name)
        if not os.path.isdir(source):
            continue
        skipped = copy_tree(source, dest)
        report[name] = "copy" + (" (skipped %d)" % len(skipped) if skipped else "")
        print("[copy] %s done%s" % (name, " (skipped %d)" % len(skipped) if skipped else ""))

    skipped = copy_tree(layout["app_dir"], layout["app_link"], SKIP_IN_APP)
    report["app"] = "copy" + (" (skipped %d)" % len(skipped) if skipped else "")
    print("[copy] app done%s" % (" (skipped %d)" % len(skipped) if skipped else ""))

    with open(layout["loader"], "w", encoding="utf-8") as handle:
        handle.write(shadow.LOADER_TEMPLATE.format(app_dir=layout["app_dir"]))
    report["loader"] = "written"
    report["app_json"] = shadow._stage_app_json(layout)
    shadow._write_state(layout)
    report["state"] = layout["state"]
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="shadow runtime copy builder")
    parser.add_argument("--status", action="store_true", help="print state only")
    args = parser.parse_args()
    layout = resolve_layout()
    ready = bool(shadow.is_ready(WORK))
    print("working=%s" % WORK)
    print("ROOT=%s" % layout["root"])
    print("READY=%s" % ready)
    if args.status:
        for key in ("exe", "loader", "lib_link", "app_link"):
            p = layout[key]
            print("  %-9s %s  %s" % (key, os.path.exists(p), p))
        return 0

    report = build_copy()
    ready = bool(shadow.is_ready(WORK))
    print("")
    for key, value in report.items():
        print("  %-14s %s" % (key, value))
    print("READY=%s" % ready)
    print("[ok] shadow ready (copy mode)" if ready else "[x] still not ready")
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
