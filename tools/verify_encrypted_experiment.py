"""方案 B 实验包验证：容器清单全量 import + strings 检查（可复跑的正式工具）。

背景（2026-12-17 教训）：此前验证用一次性临时脚本在开发机 Python 里批量 import，
单进程内有模块 import 期做硬件初始化会直接段言，结果不可复跑、4 个失败只有
口头结论没有定位。本工具把它变成正式验证：

1. 解压实验包，读容器 header 得到模块清单（以容器为准，不数磁盘文件）；
2. 用**发行包内置运行时**（python/Lib 里带 cryptography 50.x）逐模块 import——
   开发机 Python 版本/依赖与目标环境不一致，验证结果不算数；
3. 每个模块在可恢复的批处理进程里导入：进度逐条落盘 jsonl，进程崩溃（段错误
   等无法捕获的死亡）就记录崩溃模块并从下一个续跑；
4. strings 检查：容器二进制里不得出现业务关键词（鸣潮/wuthering/TaskExecutor/
   stealth/PostMessage 等）。

用法：
    python tools\\verify_encrypted_experiment.py                 # 验证最新实验包
    python tools\\verify_encrypted_experiment.py --zip dist\\OKWW-GB_v3.8.31.07_encrypted_experiment.zip

产出：控制台汇总 + dist/_verify_encrypted/<tag>.result.jsonl（逐模块明细）。
"""
import argparse
import json
import shutil
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAGIC = b"OKENC1\n\0"
_PASSPHRASE = b"okww-container-2026-12-17"
WORK = ROOT / "dist" / "_verify_encrypted"
OK_REL = "ok-ww/data/apps/ok-ww/working"

# strings 检查的关键词：业务字符串在容器密文里必须不可见
STRINGS_NEEDLES = ("鸣潮", "wuthering", "TaskExecutor", "stealth", "PostMessage",
                   "input_guard", "task_wait_jitter", "ok_team_workshop")

# import 探针：在内置运行时里跑，逐模块导入并把结果逐条写 jsonl
PROBE = r'''
import json, sys, os
sys.path.insert(0, os.environ["OK_WORK_DIR"])
results_path = os.environ["OK_RESULTS"]
todo = json.load(open(os.environ["OK_TODO"], encoding="utf-8"))
with open(results_path, "a", encoding="utf-8") as out:
    for name in todo:
        try:
            __import__(name)
            out.write(json.dumps({"name": name, "status": "ok"}, ensure_ascii=False) + "\n")
        except BaseException as e:  # import 失败要继续跑后面的，别让一个失败断掉整批
            out.write(json.dumps({"name": name, "status": "error",
                                  "type": type(e).__name__, "msg": str(e)[:200]},
                                 ensure_ascii=False) + "\n")
        out.flush()
        sys.stdout.flush()
'''


def read_container(zRoot: Path):
    raw = (zRoot / OK_REL / "ok" / "ok.enc").read_bytes()
    assert raw[:8] == MAGIC, "容器头不对"
    (header_len,) = struct.unpack("<I", raw[8:12])
    enc = raw[12:12 + header_len]
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    import hashlib
    key = hashlib.sha256(_PASSPHRASE).digest()
    header = json.loads(AESGCM(key).decrypt(enc[:12], enc[12:], None))
    return header["entries"]


def run_imports(zRoot: Path, names: list[str], results_path: Path):
    """逐模块 import；进程崩死就记 CRASH 并续跑，直到清单跑完。"""
    exe = zRoot / "ok-ww/data/apps/ok-ww/python/python.exe"
    ok_dir = zRoot / OK_REL
    probe_path = WORK / "_probe.py"
    probe_path.write_text(PROBE, encoding="utf-8")
    todo_path = WORK / "_todo.json"
    done: dict[str, dict] = {}
    remaining = list(names)
    round_no = 0
    while remaining:
        round_no += 1
        todo_path.write_text(json.dumps(remaining, ensure_ascii=False), encoding="utf-8")
        if results_path.exists():
            results_path.unlink()
        env = {"OK_WORK_DIR": str(ok_dir), "OK_RESULTS": str(results_path),
               "OK_TODO": str(todo_path), "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
        proc = subprocess.run([str(exe), str(probe_path)], cwd=str(ok_dir), env=env,
                              capture_output=True, text=True, timeout=600)
        got: dict[str, dict] = {}
        if results_path.exists():
            for line in results_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    got[rec["name"]] = rec
        for name in remaining:
            if name in got:
                done[name] = got[name]
            else:
                # 进程死在这个模块上（段错误等不可捕获死亡）
                done[name] = {"name": name, "status": "crash",
                              "type": proc.returncode, "msg": "import 进程异常终止"}
        remaining = [n for n in remaining if n not in done or done[n]["status"] not in ("ok", "error", "crash")]
        # 崩溃的模块不重试（重试还是崩），只把没跑到的续上
        crashed = {n for n, r in done.items() if r["status"] == "crash"}
        remaining = [n for n in names if n not in done]
        if round_no > len(names):  # 防御：绝不无限循环
            break
    return done, round_no


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default="")
    args = ap.parse_args()
    src = Path(args.zip) if args.zip else max(
        ROOT.glob("dist/OKWW-GB_v*_encrypted_experiment.zip"), key=lambda p: p.stat().st_mtime)
    print("验证对象:", src.name)

    # 对应的源码形态包（差分基线）：容器失败的模块，源码形态跑同样 import，
    # 只有"容器失败但源码成功"才算容器引入的回归（v3.8.31.07 教训：
    # adbutils/paddleocr 这类可选依赖内置运行时本来就没有，源码形态同样失败）
    share = src.with_name(src.name.replace("_encrypted_experiment", "_share"))
    if not share.is_file():
        raise SystemExit(f"找不到对应源码包做差分基线：{share}")

    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(WORK / "pkg")
    with zipfile.ZipFile(share) as zf:
        zf.extractall(WORK / "source_pkg")
    pkg_root = WORK / "pkg" / "OKWW-GB"   # zip 内自带一层顶层目录 OKWW-GB/
    src_root = WORK / "source_pkg" / "OKWW-GB"

    entries = read_container(pkg_root)
    names = sorted(entries)
    print(f"容器清单: {len(names)} 个模块")

    print("基线：源码形态逐模块 import（内置运行时）...")
    baseline, base_rounds = run_imports(src_root, names, WORK / "imports_source.jsonl")
    print("容器：加密形态逐模块 import（内置运行时）...")
    done, rounds = run_imports(pkg_root, names, WORK / "imports.jsonl")

    base_status = {n: r["status"] for n, r in baseline.items()}
    errors, crashes = {}, {}
    for n, r in done.items():
        if r["status"] == "crash":
            crashes[n] = r
        elif r["status"] == "error" and base_status.get(n) == "ok":
            errors[n] = r  # 源码能导入、容器不能——真回归
        elif r["status"] == "error":
            base_err = baseline[n].get("type", "?")
            if base_err != r["type"]:
                errors[n] = {**r, "msg": f"源码形态失败类型不同: {base_err} vs 容器 {r['type']}"}
    preexisting = [n for n, r in done.items() if r["status"] == "error" and n not in errors]
    ok_count = sum(1 for r in done.values() if r["status"] == "ok")
    print(f"import 结果: OK {ok_count} / 既有限制 {len(preexisting)} / 容器回归 {len(errors)} / crash {len(crashes)}")
    for n in sorted(preexisting):
        print(f"  [既有限制] {n}: {done[n]['type']}: {done[n]['msg'][:80]}（源码形态同样 {base_status[n]}）")
    for n, r in sorted(errors.items()):
        print(f"  [容器回归] {n}: {r['type']}: {r['msg'][:120]}")
    for n, r in sorted(crashes.items()):
        print(f"  [crash] {n}: 退出码 {r['type']}")

    # strings 检查：容器 + stub 都不得出现业务关键词
    blob = (pkg_root / OK_REL / "ok" / "ok.enc").read_bytes()
    stub = (pkg_root / OK_REL / "ok" / "__init__.py").read_text(encoding="utf-8")
    strings_hits = [w for w in STRINGS_NEEDLES if w.encode("utf-8") in blob or w in stub]
    if strings_hits:
        print(f"strings 检查: FAIL——容器/stub 里可见 {strings_hits}")
    else:
        print(f"strings 检查: PASS（{len(STRINGS_NEEDLES)} 个关键词均不可见）")

    verdict = not errors and not crashes and not strings_hits
    print("\n结论:", "PASS——容器与源码形态导入行为一致，业务字符串不可见" if verdict
          else "FAIL——存在容器引入的回归，不许交给维护者实测")
    (WORK / "summary.json").write_text(json.dumps({
        "zip": src.name, "modules": len(names), "ok": ok_count,
        "preexisting": {n: done[n]["msg"] for n in preexisting},
        "regressions": {n: r["msg"] for n, r in errors.items()},
        "crashes": {n: str(r["type"]) for n, r in crashes.items()},
        "strings_hits": strings_hits, "verdict": "PASS" if verdict else "FAIL",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
