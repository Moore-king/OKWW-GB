"""方案 B 实验包构建：框架代码加密容器 + import hook（不发正式版）。

形态：发行包内 ok/ 278 个模块的 code objects 经 AES-GCM 加密打进单容器
ok.enc，磁盘上无源码、无字节码（连字符串常量都不可见）；明文只剩一个极小
的 stub ok/__init__.py（负责装 import hook + 解密执行原包初始化）。

与 A（字节码化）的关系：B 是 A 的完全体——code 容器形态下 strings 提取不
到任何源码内容。代价：traceback 定位弱化（行号仍在 code object 里但源文件
不存在）、密钥为固定口令混淆存储（防静态扫描定位，不防逆向）。

用法（内置运行时）：
    python tools\\build_encrypted_experiment.py [--src dist/OKWW-GB_v3.8.31.07_share.zip]
产出：dist/OKWW-GB_v3.8.31.07_encrypted_experiment.zip（**实验包，不发布**）
"""
import argparse
import hashlib
import json
import marshal
import shutil
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK_REL = "ok-ww/data/apps/ok-ww/working/ok"
MAGIC = b"OKENC1\n\0"
# 固定口令（分发场景不能用 DPAPI 用户作用域）。定位=防静态扫描，不防逆向。
_PASSPHRASE = b"okww-container-2026-12-17"


def _key() -> bytes:
    return hashlib.sha256(_PASSPHRASE).digest()


STUB_TEMPLATE = '''"""ok 包加载 stub：真实实现加密在 ok.enc 容器（方案 B 实验形态）。"""
import struct
import json
import json
import struct
import sys
import marshal
from pathlib import Path

_container = Path(__file__).resolve().parent / "ok.enc"
_passphrase = {passphrase!r}


def _decrypt_blob(data: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    import hashlib
    key = hashlib.sha256(_passphrase).digest()
    nonce, body = data[:12], data[12:]
    return AESGCM(key).decrypt(nonce, body, None)


class _EncFinder:
    def __init__(self, entries, payload):
        self._entries = entries
        self._payload = payload

    def find_spec(self, fullname, path=None, target=None):
        import importlib.util
        entry = self._entries.get(fullname)
        if entry is None or fullname in sys.modules:
            return None
        return importlib.util.spec_from_loader(fullname, _EncLoader(self, entry))


class _EncLoader:
    def __init__(self, finder, entry):
        self._finder = finder
        self._entry = entry

    def is_package(self, fullname):
        # spec_from_loader 依赖此方法设置 submodule_search_locations/parent——
        # 缺它时包的 __package__ 会算成父包, 相对导入(from . import x)解析错位
        entry = self._finder._entries.get(fullname)
        return bool(entry and entry.get("is_pkg"))

    def is_package(self, fullname):
        # spec_from_loader 依赖此方法设置 submodule_search_locations/parent——
        # 缺它时包的 __package__ 会算成父包, 相对导入(from . import x)解析错位
        entry = self._finder._entries.get(fullname)
        return bool(entry and entry.get("is_pkg"))

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        blob = self._finder._payload[self._entry["off"]:self._entry["off"] + self._entry["len"]]
        code = marshal.loads(blob)
        module.__file__ = "<ok.enc:%s>" % self._entry["src"]
        module.__spec__.origin = module.__file__
        if self._entry.get("is_pkg"):
            module.__path__ = [str(_container.parent / "ok")]
        exec(code, module.__dict__)


def _boot():
    raw = _container.read_bytes()
    assert raw[:8] == b"OKENC1\\n\\0", "ok.enc 容器头不对"
    (header_len,) = struct.unpack("<I", raw[8:12])
    header = json.loads(_decrypt_blob(raw[12:12 + header_len]))
    payload = _decrypt_blob(raw[12 + header_len:])
    sys.meta_path.insert(0, _EncFinder(header["entries"], payload))
    # 原始 ok/__init__ 的 code 在容器里, exec 到本 stub 的命名空间
    entry = header["entries"]["ok"]
    blob = payload[entry["off"]:entry["off"] + entry["len"]]
    code = marshal.loads(blob)
    mod = sys.modules["ok"]
    mod.__file__ = "<ok.enc:ok/__init__>"
    exec(code, mod.__dict__)


_boot()
'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=None)
    args = ap.parse_args()
    src = Path(args.src) if args.src else max(
        ROOT.glob("dist/OKWW-GB_v*_share.zip"), key=lambda p: p.stat().st_mtime)
    out = src.with_name(src.stem.replace("_share", "_encrypted_experiment") + ".zip")
    work = ROOT / "dist" / "_encrypt_tmp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    print("1. 解压", src.name)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(work)
    ok_dir = work / "OKWW-GB" / OK_REL
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = _key()

    print("2. 编译全部模块为 code objects")
    entries = {}   # name -> {off,len,src}
    blobs = []
    offset = 0
    for py in sorted(ok_dir.rglob("*.py")):
        rel = py.relative_to(ok_dir).as_posix()
        name = "ok" if rel == "__init__.py" else "ok." + rel[:-3].replace("/", ".")
        if name.endswith(".__init__"):
            name = name[:-9]
        code = compile(py.read_text(encoding="utf-8"), f"<ok.enc:{rel}>", "exec")
        blob = marshal.dumps(code)
        is_pkg = rel.endswith("__init__.py")
        entries[name] = {"off": offset, "len": len(blob), "src": rel, "is_pkg": is_pkg}
        blobs.append(blob)
        offset += len(blob)
    print(f"   {len(entries)} 个模块, 明文合计 {offset/1024/1024:.1f} MB")

    print("3. AES-GCM 加密打容器")
    payload = b"".join(blobs)
    import os as _os
    nonce = _os.urandom(12)
    enc_payload = nonce + AESGCM(key).encrypt(nonce, payload, None)
    header = json.dumps({"entries": entries}, ensure_ascii=False).encode("utf-8")
    nonce2 = _os.urandom(12)
    enc_header = nonce2 + AESGCM(key).encrypt(nonce2, header, None)
    container = MAGIC + struct.pack("<I", len(enc_header)) + enc_header + enc_payload
    (ok_dir / "ok.enc").write_bytes(container)
    print(f"   ok.enc: {len(container)/1024/1024:.1f} MB")

    print("4. 写 stub __init__.py, 删除源码")
    stub = STUB_TEMPLATE.format(passphrase=_PASSPHRASE)
    (ok_dir / "__init__.py").write_text(stub, encoding="utf-8")
    for py in list(ok_dir.rglob("*.py")):
        if py.name != "__init__.py" or py.parent != ok_dir:
            py.unlink()
    for cache in list(ok_dir.rglob("__pycache__")):
        shutil.rmtree(cache)
    left = [p.relative_to(ok_dir).as_posix() for p in ok_dir.rglob("*") if p.is_file()]
    print(f"   ok/ 剩余明文文件: {left}")

    print("5. 打实验包", out.name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(work.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(work))
    shutil.rmtree(work)
    print("完成:", out.name, f"({out.stat().st_size/1024/1024:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
