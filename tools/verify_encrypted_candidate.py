"""加密候选包验证：差分导入 + strings 扫描 + 插件加载模拟（可复跑正式工具）。

继承 verify_encrypted_experiment.py 的纪律（2026-12-17 教训）：
1. 解压候选包，读容器 header 得模块清单（以容器为准）；
2. 用**发行包内置运行时**逐模块 import；差分基线 = 同版本 share 包同条件对比，
   只把"容器失败但源码成功"判为容器回归（adbutils 等可选依赖本来就没有）；
3. 每模块可恢复批处理进程：进度落盘 jsonl，崩溃记 CRASH 续跑；
4. strings 检查：容器/_enc_boot.pyc/stub 等代码文件里业务关键词不可见；
   config.py/main*.py 四个明文入口属预期胶水（命中单独列出，不算 FAIL）；
5. 插件合成命名空间实测：按 import_plugin_class 的真实机制
   （_ok_plugin_<hash> 命名空间 + __path__ 指向插件目录）导入插件入口。

用法（内置运行时或系统 python 均可，探针用内置运行时跑）：
    python tools\\verify_encrypted_candidate.py
产出：控制台汇总 + dist/_verify_enc_candidate/<tag>.summary.json
"""
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_encrypted_candidate import MAGIC, _FRAGS, _SALT, ENCRYPT_TREES  # noqa: E402

WORK = ROOT / "dist" / "_verify_enc_candidate"
APP_REL = "ok-ww/data/apps/ok-ww"
WORK_REL = APP_REL + "/working"
CONTAINER = "okww.enc"

STRINGS_NEEDLES = ("鸣潮", "wuthering", "TaskExecutor", "input_guard",
                   "task_wait_jitter", "ok_team_workshop", "ok_coco_battle",
                   "moonlight_stream", "shadow.py")
# 预期明文胶水（命中不算 FAIL）：根级入口/配置/诊断脚本（root_files 登记文件）
ALLOWLIST = {"config.py", "main.py", "main_debug.py", "stealth_main.py",
             "streaming_diag.py", "seed_rotator.py", "pyappify/"}
# restore/ 是官方公开原版（-Restore 用），内容本来公开，不入扫描面。
# ok_import/ 自 2026-12-20 起也加密（别名 shim 方案），其代码关键词必须不可见。
SCAN_EXCLUDE_DIRS = ("OKWW-GB/stealth/restore/",)

PROBE = r'''
import json, sys, os, types, hashlib
sys.path.insert(0, os.environ["OK_WORK_DIR"])
results_path = os.environ["OK_RESULTS"]
todo = json.load(open(os.environ["OK_TODO"], encoding="utf-8"))
with open(results_path, "a", encoding="utf-8") as out:
    for name in todo:
        try:
            __import__(name)
            out.write(json.dumps({"name": name, "status": "ok"}, ensure_ascii=False) + "\n")
        except BaseException as e:
            out.write(json.dumps({"name": name, "status": "error",
                                  "type": type(e).__name__, "msg": str(e)[:200]},
                                 ensure_ascii=False) + "\n")
        out.flush()
        sys.stdout.flush()
    # 插件合成命名空间实测（import_plugin_class 同款机制，覆盖 tasks + custom_tabs）
    if os.environ.get("OK_PLUGIN_DIRS"):
        for folder in json.loads(os.environ["OK_PLUGIN_DIRS"]):
            tag = "_plugin:" + os.path.basename(folder)
            try:
                mp = json.load(open(os.path.join(folder, "manifest.json"), encoding="utf-8-sig"))
                entries = list(mp.get("tasks") or []) + list(mp.get("custom_tabs") or [])
                ns = "_ok_plugin_" + hashlib.sha256(folder.encode()).hexdigest()[:16]
                if ns not in sys.modules:
                    pkg = types.ModuleType(ns)
                    pkg.__path__ = [folder]
                    sys.modules[ns] = pkg
                for e in entries:
                    mod = __import__(ns + "." + e[0], fromlist=[e[1]])
                    getattr(mod, e[1])
                out.write(json.dumps({"name": tag, "status": "ok",
                                      "entries": len(entries)}, ensure_ascii=False) + "\n")
            except BaseException as e:
                out.write(json.dumps({"name": tag, "status": "error",
                                      "type": type(e).__name__, "msg": str(e)[:200]},
                                     ensure_ascii=False) + "\n")
            out.flush()
            sys.stdout.flush()
'''


def read_container(pkg_root: Path):
    raw = (pkg_root / WORK_REL / CONTAINER).read_bytes()
    assert raw[:8] == MAGIC, "容器头不对"
    (header_len,) = struct.unpack("<I", raw[8:12])
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = hashlib.sha256(_SALT + b"".join(f[::-1] for f in _FRAGS)).digest()
    header = json.loads(AESGCM(key).decrypt(raw[12:12 + header_len][:12],
                                            raw[12:12 + header_len][12:], None))
    return header["entries"]


def run_imports(exe: Path, base_dir: Path, names: list, results_path: Path,
                plugin_dirs: list):
    probe_path = WORK / "_probe.py"
    probe_path.write_text(PROBE, encoding="utf-8")
    todo_path = WORK / "_todo.json"
    done: dict = {}
    remaining = [n for n in names]
    round_no = 0
    while remaining:
        round_no += 1
        todo_path.write_text(json.dumps(remaining, ensure_ascii=False), encoding="utf-8")
        if results_path.exists():
            results_path.unlink()
        env = {"OK_WORK_DIR": str(base_dir), "OK_RESULTS": str(results_path),
               "OK_TODO": str(todo_path),
               "OK_PLUGIN_DIRS": json.dumps([str(p) for p in plugin_dirs]),
               "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
        proc = subprocess.run([str(exe), str(probe_path)], cwd=str(base_dir), env=env,
                              capture_output=True, text=True, timeout=900)
        got = {}
        if results_path.exists():
            for line in results_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    got[rec["name"]] = rec
        for name in remaining + [f"_plugin:{Path(p).name}" for p in plugin_dirs]:
            if name in got:
                done[name] = got[name]
            elif name in remaining:
                done[name] = {"name": name, "status": "crash",
                              "type": proc.returncode, "msg": "import 进程异常终止"}
        crashed = {n for n, r in done.items() if r["status"] == "crash"}
        remaining = [n for n in names if n not in done and n not in crashed]
        if round_no > len(names) + 2:
            break
    return done


def verify_model_blob(exe: Path, pkg_root: Path, src: Path, share: Path):
    """模型 blob 验证：解密 bytes 与明文 share zip 原文件 sha256 一致；
    内置运行时带 openvino——用 read_model(model=bytes) 真实加载一次。"""
    rel = "assets/echo_model/echo.onnx"
    cand_path = pkg_root / WORK_REL / rel
    if cand_path.is_file():
        return {"verdict": "SKIP", "note": "模型仍是明文（无 blob）"}
    probe = WORK / "_model_probe.py"
    probe.write_text(r'''
import hashlib, os, sys
sys.path.insert(0, os.environ["OK_WORK_DIR"])
import _enc_boot
data = _enc_boot.get_model_blob(os.environ["OK_MODEL_PATH"])
fake = os.environ["OK_MODEL_PATH"].replace("\\", "/")
assert fake.endswith("assets/echo_model/echo.onnx"), fake
out = os.environ["OK_RESULTS"]
import json
rec = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
try:
    from openvino import Core
    core = Core()
    model = core.read_model(model=data)
    rec["openvino_load"] = "OK"
    rec["inputs"] = len(model.inputs)
except Exception as e:
    rec["openvino_load"] = f"{type(e).__name__}: {e}"[:200]
json.dump(rec, open(out, "w", encoding="utf-8"), ensure_ascii=False)
''', encoding="utf-8")
    expected_sha = hashlib.sha256(zipfile.ZipFile(share).read("OKWW-GB/ok-ww/data/apps/ok-ww/working/" + rel)).hexdigest()
    results = WORK / "_model_result.json"
    env = {"OK_WORK_DIR": str(pkg_root / WORK_REL), "OK_RESULTS": str(results),
           "OK_MODEL_PATH": str(pkg_root / WORK_REL / rel),
           "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
    proc = subprocess.run([str(exe), str(probe)], cwd=str(pkg_root / WORK_REL), env=env,
                          capture_output=True, text=True, timeout=300)
    if not results.exists():
        return {"verdict": "FAIL", "error": proc.stderr[-300:] or "probe 无输出"}
    rec = json.loads(results.read_text(encoding="utf-8"))
    sha_ok = rec.get("sha256") == expected_sha
    ov_ok = rec.get("openvino_load") == "OK"
    verdict = "PASS" if sha_ok and ov_ok else "FAIL"
    print(f"模型 blob 验证: sha 一致={sha_ok} openvino 内存加载={rec.get('openvino_load')} → {verdict}")
    return {"verdict": verdict, "sha256_match": sha_ok,
            "openvino_load": rec.get("openvino_load"), "size": rec.get("size")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default="")
    args = ap.parse_args()
    src = Path(args.zip) if args.zip else max(
        ROOT.glob("dist/OKWW-GB_v*_encrypted_candidate.zip"), key=lambda p: p.stat().st_mtime)
    share = src.with_name(src.name.replace("_encrypted_candidate", "_share"))
    if not share.is_file():
        raise SystemExit(f"找不到对应源码包做差分基线：{share}")
    print("验证对象:", src.name, "| 基线:", share.name)

    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(WORK / "pkg")
    with zipfile.ZipFile(share) as zf:
        zf.extractall(WORK / "source_pkg")
    pkg_root = WORK / "pkg" / "OKWW-GB"
    src_root = WORK / "source_pkg" / "OKWW-GB"
    exe = pkg_root / APP_REL / "python/python.exe"

    entries = read_container(pkg_root)
    names = sorted(entries)
    print(f"容器清单: {len(names)} 个模块")

    # 插件目录清单（合成命名空间测试面）
    ok_import = pkg_root / WORK_REL / "ok_import"
    plugin_dirs = [d for d in ok_import.iterdir()
                   if d.is_dir() and (d / "manifest.json").is_file()] if ok_import.is_dir() else []
    src_plugins = [src_root / WORK_REL / "ok_import" / d.name for d in plugin_dirs]
    print(f"插件合成命名空间测试: {[d.name for d in plugin_dirs]}")

    print("基线：源码形态逐模块 import（内置运行时）...")
    baseline = run_imports(exe, src_root / WORK_REL, names,
                           WORK / "imports_source.jsonl",
                           [str(p) for p in src_plugins])
    print("容器：加密形态逐模块 import（内置运行时）...")
    done = run_imports(exe, pkg_root / WORK_REL, names, WORK / "imports.jsonl",
                       [str(p) for p in plugin_dirs])

    base_status = {n: r["status"] for n, r in baseline.items()}
    errors, crashes = {}, {}
    for n, r in done.items():
        if r["status"] == "crash":
            crashes[n] = r
        elif r["status"] == "error" and base_status.get(n) == "ok":
            errors[n] = r
        elif r["status"] == "error":
            base_err = baseline.get(n, {}).get("type", "?")
            if base_err != r["type"]:
                errors[n] = {**r, "msg": f"源码形态失败类型不同: {base_err} vs 容器 {r['type']}"}
    preexisting = [n for n, r in done.items() if r["status"] == "error" and n not in errors]
    ok_count = sum(1 for r in done.values() if r["status"] == "ok")
    print(f"import 结果: OK {ok_count} / 既有限制 {len(preexisting)} / 容器回归 {len(errors)} / crash {len(crashes)}")
    for n in sorted(preexisting)[:12]:
        print(f"  [既有限制] {n}: {done[n]['type']}: {done[n]['msg'][:80]}")
    for n, r in sorted(errors.items()):
        print(f"  [容器回归] {n}: {r['type']}: {r['msg'][:120]}")
    for n, r in sorted(crashes.items()):
        print(f"  [crash] {n}: 退出码 {r['type']}")

    # strings 扫描：候选包内全部代码文件（.py/.pyc/.enc），排除 restore（公开原版）
    hits, allow_hits = [], []
    with zipfile.ZipFile(src) as zf:
        for info in zf.infolist():
            n = info.filename
            if not n.endswith((".py", ".pyc", ".enc")):
                continue
            if any(n.startswith(d) for d in SCAN_EXCLUDE_DIRS):
                continue
            data = zf.read(n)
            base = n.split("OKWW-GB/")[-1]
            found = [w for w in STRINGS_NEEDLES if w.encode("utf-8") in data]
            if not found:
                continue
            if base.split("/")[-1] in ALLOWLIST or base.startswith(tuple(ALLOWLIST)):
                allow_hits.append((n, found))
            else:
                hits.append((n, found))
    if hits:
        print("strings 检查: FAIL——代码文件里可见业务关键词:")
        for n, w in hits[:20]:
            print(f"   {n}: {w}")
    else:
        print(f"strings 检查: PASS（{len(STRINGS_NEEDLES)} 关键词在容器/stub/引导中不可见）")
    if allow_hits:
        print(f"  [预期明文命中 {len(allow_hits)} 处（入口胶水文件）]:")
        for n, w in allow_hits:
            print(f"   {n}: {w}")

    verdict = not errors and not crashes and not hits
    model_check = verify_model_blob(exe, pkg_root, src, share)
    summary = {"zip": src.name, "modules": len(names),
               "ok": ok_count, "preexisting": {n: done[n]["msg"] for n in preexisting},
               "regressions": {n: r["msg"] for n, r in errors.items()},
               "crashes": {n: str(r["type"]) for n, r in crashes.items()},
               "strings_hits": [f"{n}: {w}" for n, w in hits],
               "allowlist_hits": [f"{n}: {w}" for n, w in allow_hits],
               "plugin_ns_test": {f"_plugin:{d.name}": done.get(f"_plugin:{d.name}", {}).get("status", "missing")
                                  for d in plugin_dirs},
               "model_blob_test": model_check,
               "verdict": "PASS" if verdict and model_check.get("verdict") == "PASS" else "FAIL"}
    (WORK / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    final_verdict = verdict and model_check.get("verdict") in ("PASS", "SKIP")
    print("\n结论:", "PASS——容器与源码形态导入行为一致，业务字符串不可见" if final_verdict
          else "FAIL——存在容器引入的回归，不许交给维护者实测")
    return 0 if final_verdict else 1


if __name__ == "__main__":
    sys.exit(main())
