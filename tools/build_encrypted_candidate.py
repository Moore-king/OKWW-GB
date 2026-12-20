"""加密候选包构建：全部自有业务 .py 加密容器（候选形态，不发正式版）。

形态（v3.8.36.00 起，方案 B 的扩展候选）：
- 加密 3 棵自有代码树：ok/、src/、stealthfw/ 的全部 .py
  code objects 经 AES-GCM 打进**单容器** working/okww.enc（OKENC2 格式）；
  （ok_import 有意不加密，见 ENCRYPT_TREES 注释）
- 磁盘明文只剩：每棵树 1 行的 stub __init__.py（无秘密）+ working/_enc_boot.pyc
  （编译后源码删除，密钥派生碎片化，防 strings 静态提取）；
- 保持明文：config.py（shadow 对账正则解析版本）、main.py / main_debug.py /
  stealth_main.py（脚本入口胶水）、pyappify/（更新器自恢复路径不依赖容器）；
- 剥离 stealth/files/data/**（stealthfw 明文部署种子，防止扫描命中）；
  stealth/restore/ 保留（官方公开原版，-Restore 还原用）；
- pyappify-package.json 从加密后 zip 实际内容重新生成（root_files 同步重建）。

与 .07 实验的差异：范围 278→全自有树、单容器多树、stub 收缩编译、合成命名
空间回退（插件 _ok_plugin_<hash> 加载）、清单重建。

用法（**必须用发行包内置运行时**，marshal/pyc 跨版本不兼容）：
    ok-ww/data/apps/ok-ww/python/python.exe tools\\build_encrypted_candidate.py
产出：dist/OKWW-GB_v<版本>_encrypted_candidate.zip（**候选包，不发布**）
"""
import argparse
import hashlib
import json
import marshal
import os
import py_compile
import shutil
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_share_zip import APP_PREFIX, MANIFEST_EXCLUDE, SKIP_NAMES, SKIP_SUFFIX  # noqa: E402

APP_REL = "ok-ww/data/apps/ok-ww"
WORK_REL = APP_REL + "/working"
# 加密树（相对 working/）。pyappify/config.py/根级入口有意不加密（见模块 docstring）。
# ok_import 有意不加密（首轮验证实证）：插件桥接层（coco_src 别名 finder 用
# __file__ 推算镜像/宿主目录 + spec_from_file_location 直读磁盘；TeamCodeCompat
# 运行时注入）依赖文件系统与导入时序；且插件仓一致性红线要求内置副本与插件仓
# 逐文件一致，插件代码本就公开分发，加密收益最低。
ENCRYPT_TREES = ("ok", "src", "stealthfw")
MAGIC = b"OKENC2\n\0"
# 密钥派生：碎片逆序重组 + 盐（防 strings 直接提取，不防逆向；与 .07 口令不同）。
_FRAGS = (b"oken-c2|", b"okww|", b"cand|", b"12-20|", b"36.00")
_SALT = b"OKENC2/OKWW-GB/2026-12-20/v3.8.36.00"

STUB_SOURCE = "import _enc_boot\n_enc_boot.exec_package(__name__)\n"

# _enc_boot 以 pyc 进包；源码仅存在于本模板。顶层导入（find_spec 内禁止 import，
# 会自我递归——.07 教训）；cryptography 惰性导入放在 _decrypt_blob（boot 时调用）。
ENC_BOOT_SOURCE = '''"""加密容器引导模块（以 _enc_boot.pyc 进包，源码不落盘）。"""
import hashlib
import importlib.util
import json
import marshal
import os
import struct
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_container = _here / "okww.enc"
_frags = @@FRAGS@@
_salt = @@SALT@@
_trees = @@TREES@@
_state = None


def _key():
    return hashlib.sha256(_salt + b"".join(f[::-1] for f in _frags)).digest()


def _decrypt_blob(data):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce, body = data[:12], data[12:]
    return AESGCM(_key()).decrypt(nonce, body, None)


class _EncFinder:
    def __init__(self, entries, payload):
        self._entries = entries
        self._payload = payload

    def _synthetic_fallback(self, fullname, path):
        """插件加载器用 _ok_plugin_<hash> 合成命名空间（__path__ 指向插件目录），
        容器条目按真实包名登记——把 path[0] 映射回树内真实前缀后按末段查表。"""
        if not path:
            return None
        try:
            base = str(Path(list(path)[0]).resolve())
        except OSError:
            return None
        for tree in _trees:
            root = str((_here / tree).resolve())
            if base == root:
                prefix = tree
            elif base.startswith(root + os.sep):
                prefix = tree + "." + base[len(root) + 1:].replace(os.sep, ".")
            else:
                continue
            cand = prefix + "." + fullname.rsplit(".", 1)[-1]
            return self._entries.get(cand)
        return None

    def find_spec(self, fullname, path=None, target=None):
        if fullname in sys.modules:
            return None
        entry = self._entries.get(fullname)
        if entry is None:
            entry = self._synthetic_fallback(fullname, path)
        if entry is None:
            return None
        return importlib.util.spec_from_loader(fullname, _EncLoader(self, entry))


class _EncLoader:
    def __init__(self, finder, entry):
        self._finder = finder
        self._entry = entry

    def is_package(self, fullname):
        # spec_from_loader 依赖它设置 submodule_search_locations/parent——
        # 缺它时包的 __package__ 算成父包, 相对导入(from . import x)解析错位
        entry = self._finder._entries.get(fullname)
        return bool(entry and entry.get("is_pkg"))

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        e = self._entry
        blob = self._finder._payload[e["off"]:e["off"] + e["len"]]
        code = marshal.loads(blob)
        module.__file__ = "<okww.enc:%s>" % e["src"]
        module.__spec__.origin = module.__file__
        if e.get("is_pkg"):
            rel_dir = e["src"].rsplit("/", 1)[0] if "/" in e["src"] else e["src"]
            module.__path__ = [str(_here / rel_dir.replace("__init__.py", "").rstrip("/"))]
        exec(code, module.__dict__)


def _ensure():
    global _state
    if _state is not None:
        return _state
    raw = _container.read_bytes()
    assert raw[:8] == @@MAGIC@@, "okww.enc 容器头不对"
    (header_len,) = struct.unpack("<I", raw[8:12])
    header = json.loads(_decrypt_blob(raw[12:12 + header_len]))
    # marshal 数据跨 Python 版本不兼容：容器必须由与运行时同版本的 Python 构建
    want = "%d.%d" % sys.version_info[:2]
    if header.get("python") != want:
        raise SystemExit("okww.enc 由 Python %s 构建，当前运行时是 %s——marshal 不兼容"
                         % (header.get("python"), want))
    payload = _decrypt_blob(raw[12 + header_len:])
    state = {"entries": header["entries"], "payload": payload}
    sys.meta_path.insert(0, _EncFinder(header["entries"], payload))
    _state = state
    return state


def exec_package(name):
    """stub __init__ 调用：装 finder + 把真实包 __init__ 的 code 执行到 stub 模块上。"""
    state = _ensure()
    entry = state["entries"].get(name)
    if entry is None:
        raise ImportError("加密容器里没有 %s 的 __init__" % name)
    mod = sys.modules.get(name)
    if mod is None:
        import types
        mod = types.ModuleType(name)
        sys.modules[name] = mod
    e = state["entries"][name]
    blob = state["payload"][e["off"]:e["off"] + e["len"]]
    code = marshal.loads(blob)
    mod.__file__ = "<okww.enc:%s>" % e["src"]
    if e.get("is_pkg"):
        rel_dir = e["src"].rsplit("/", 1)[0] if "/" in e["src"] else e["src"]
        mod.__path__ = [str(_here / rel_dir.replace("__init__.py", "").rstrip("/"))]
    exec(code, mod.__dict__)
'''

ROOT_NAMES = ("OKWW-GB 启动.cmd", "OKWW-GB一键更新.cmd",
              "OKWW-GB 串流诊断.cmd", "streaming_diag.py",
              "seed_rotator.py",
              "首次使用.txt", "CHANGELOG.md", "NOTICE.md", "LICENSE",
              "ok-ww/STEALTH.md")


def key() -> bytes:
    return _derive(_FRAGS, _SALT)


def _derive(frags, salt):
    import hashlib
    return hashlib.sha256(salt + b"".join(f[::-1] for f in frags)).digest()


def collect_manifest(pkg_root: Path):
    """从加密后的实际内容重建 pyappify-package.json（files + root_files）。
    pkg_root = 解压后的 OKWW-GB/ 目录。"""
    manifest = {}
    skip_self = APP_PREFIX + "pyappify-package.json"   # 原版清单不含自身（zip 收尾写入）
    for full in sorted(pkg_root.rglob("*")):
        if not full.is_file() or full.as_posix().endswith(skip_self):
            continue
        rel_str = full.relative_to(pkg_root).as_posix()
        if not rel_str.startswith(APP_PREFIX):
            continue
        if rel_str in MANIFEST_EXCLUDE:
            continue
        rel = rel_str[len(APP_PREFIX):]
        if rel.startswith(("working/configs/", "working/logs/", "working/screenshots/",
                           "working/cache/", "working/ok_tasks/", "working/ok_templates/",
                           "working/ok_import/", "working/.update/")):
            continue
        data = full.read_bytes()
        manifest[rel] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    root_files = {}
    for rn in ROOT_NAMES:
        f = pkg_root / rn
        if f.is_file():
            data = f.read_bytes()
            root_files[rn] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    stealth = pkg_root / "stealth"
    if stealth.is_dir():
        for dp, _, fs in os.walk(stealth):
            for fn in sorted(fs):
                if fn in SKIP_NAMES or Path(fn).suffix in SKIP_SUFFIX:
                    continue
                rel = (Path(dp) / fn).relative_to(pkg_root).as_posix()
                if "/__pycache__/" in "/" + rel:
                    continue
                data = (Path(dp) / fn).read_bytes()
                root_files[rel] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return manifest, root_files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=None)
    args = ap.parse_args()
    src = Path(args.src) if args.src else max(
        ROOT.glob("dist/OKWW-GB_v*_share.zip"), key=lambda p: p.stat().st_mtime)
    out = src.with_name(src.stem.replace("_share", "_encrypted_candidate") + ".zip")
    work = ROOT / "dist" / "_enc_cand_tmp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    print("1. 解压", src.name)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(work)   # 绝对路径，cwd 无关（§14.1）
    pkg_root = work / "OKWW-GB"
    working = pkg_root / WORK_REL

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    aes_key = key()

    print("2. 编译 4 棵自有树的全部模块")
    compiled = []   # (name, rel, is_pkg, code)
    for tree in ENCRYPT_TREES:
        tdir = working / tree
        if not tdir.is_dir():
            raise SystemExit(f"加密树不存在: {tdir}")
        rel_set = set()
        for py in sorted(tdir.rglob("*.py")):
            rel = py.relative_to(tdir).as_posix()
            name = tree if rel == "__init__.py" else f"{tree}.{rel[:-3].replace('/', '.')}"
            if name.endswith(".__init__"):
                name = name[:-9]
            code = compile(py.read_text(encoding="utf-8"), f"<okww.enc:{tree}/{rel}>", "exec")
            compiled.append((name, f"{tree}/{rel}", rel.endswith("__init__.py"), code))
            rel_set.add(rel)
        # 有 .py 但没有 __init__.py 的目录：PEP 420 命名空间包在容器形态要补合成条目
        synthetic = 0
        seen = {r.rsplit("/", 1)[0] for r in rel_set if "/" in r}
        for d in sorted(seen):
            if f"{d}/__init__.py" not in rel_set:
                name = f"{tree}.{d.replace('/', '.')}"
                code = compile("", f"<okww.enc:{tree}/{d}/__init__.py(合成命名空间包)>", "exec")
                compiled.append((name, f"{tree}/{d}/__init__.py", True, code))
                synthetic += 1
        # 树根本身没有 __init__.py（ok_import 是命名空间目录）也要补树根条目，
        # 否则 stub exec_package(<tree>) 找不到顶层 __init__（首轮验证抓到）
        if "__init__.py" not in rel_set:
            code = compile("", f"<okww.enc:{tree}/__init__.py(合成树根包)>", "exec")
            compiled.append((tree, f"{tree}/__init__.py", True, code))
            synthetic += 1
        print(f"   {tree}: {sum(1 for c in compiled if c[1].startswith(tree + '/'))} 模块（含 {synthetic} 合成）")

    entries, blobs, offset = {}, [], 0
    for name, rel, is_pkg, code in compiled:
        blob = marshal.dumps(code)
        entries[name] = {"off": offset, "len": len(blob), "src": rel, "is_pkg": is_pkg}
        blobs.append(blob)
        offset += len(blob)

    print("3. AES-GCM 加密打容器")
    payload = b"".join(blobs)
    nonce = os.urandom(12)
    enc_payload = nonce + AESGCM(aes_key).encrypt(nonce, payload, None)
    header = json.dumps({"entries": entries,
                         "python": "%d.%d" % sys.version_info[:2],
                         "trees": list(ENCRYPT_TREES)}, ensure_ascii=False).encode("utf-8")
    nonce2 = os.urandom(12)
    enc_header = nonce2 + AESGCM(aes_key).encrypt(nonce2, header, None)
    container = MAGIC + struct.pack("<I", len(enc_header)) + enc_header + enc_payload
    (working / "okww.enc").write_bytes(container)
    print(f"   okww.enc: {len(container)/1024/1024:.1f} MB，{len(entries)} 模块")

    print("4. 写 stub / _enc_boot.pyc，删树内源码")
    for tree in ENCRYPT_TREES:
        (working / tree / "__init__.py").write_text(STUB_SOURCE, encoding="utf-8")
        for py in list((working / tree).rglob("*.py")):
            if py.name != "__init__.py" or py.parent != (working / tree):
                py.unlink()
        for cache in list((working / tree).rglob("__pycache__")):
            shutil.rmtree(cache)
    boot_py = working / "_enc_boot.py"
    boot_source = (ENC_BOOT_SOURCE
                   .replace("@@FRAGS@@", repr(_FRAGS))
                   .replace("@@SALT@@", repr(_SALT))
                   .replace("@@TREES@@", repr(list(ENCRYPT_TREES)))
                   .replace("@@MAGIC@@", repr(MAGIC)))
    boot_py.write_text(boot_source, encoding="utf-8")
    py_compile.compile(str(boot_py), cfile=str(working / "_enc_boot.pyc"), doraise=True)
    boot_py.unlink()
    left = [p.relative_to(working).as_posix() for p in working.rglob("*.py")]
    print(f"   working 剩余明文 .py: {len(left)} 个")

    print("5. 剥离 stealth/files/data（明文种子副本）")
    seed = pkg_root / "stealth/files/data"
    if seed.is_dir():
        shutil.rmtree(seed)
        print("   已剥离 stealth/files/data/**")
    else:
        print("   不存在（跳过）")

    print("6. 重建 pyappify-package.json（按加密后实际内容）")
    manifest, root_files = collect_manifest(pkg_root)
    old = json.loads((pkg_root / (APP_PREFIX + "pyappify-package.json")).read_text(encoding="utf-8-sig"))
    package = {"format": old.get("format", 1), "app": old.get("app"), "profile": old.get("profile"),
               "platform": old.get("platform"), "root_files": root_files,
               "version": old.get("version"), "repository": old.get("repository"),
               "index_name": old.get("index_name"), "python": "",
               "update": old.get("update"), "files": dict(sorted(manifest.items()))}
    (pkg_root / (APP_PREFIX + "pyappify-package.json")).write_text(
        json.dumps(package, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"   files {len(manifest)} 条 / root_files {len(root_files)} 条")

    print("7. 打候选包", out.name)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for d in ("ok-ww/data/apps/ok-ww/working/logs",
                  "ok-ww/data/apps/ok-ww/working/screenshots",
                  "ok-ww/data/apps/ok-ww/working/cache",
                  "ok-ww/data/apps/ok-ww/working/ok_tasks",
                  "ok-ww/data/apps/ok-ww/working/ok_templates"):
            if (pkg_root / d).is_dir():
                zf.write(pkg_root / d, "OKWW-GB/" + d + "/")
        for f in sorted(pkg_root.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(work))
    shutil.rmtree(work)
    print(f"完成: {out.name} ({out.stat().st_size/1024/1024:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
