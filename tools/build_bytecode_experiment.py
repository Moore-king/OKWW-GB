"""方案 A 实验包构建：发行包内框架 .py -> .pyc（删源码留字节码）。

与正式构建解耦：从已构建的正式 zip 后处理产出实验包（不改正式发布物）。
流程：解压正式包 -> compileall legacy 布局把 working/ok/**.py 编译为同位置
.pyc -> 删除 .py -> 重新打 zip。业务层（src/ ok_import/）不动——工坊代码
执行器按文本 exec，与框架文件形态无关；TeamCodeCompat 已改字节码检测
（A-1）。冒烟验证见 verify_bytecode_experiment（tools 内同族）。

用法（内置运行时）：
    python tools\\build_bytecode_experiment.py [--src dist/OKWW-GB_v3.8.31.06_share.zip]
产出：dist/OKWW-GB_v3.8.31.06_bytecode_experiment.zip（**实验包，不发布**）
"""
import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK_REL = "ok-ww/data/apps/ok-ww/working/ok"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=None)
    args = ap.parse_args()
    src = Path(args.src) if args.src else max(
        ROOT.glob("dist/OKWW-GB_v*_share.zip"),
        key=lambda p: p.stat().st_mtime)
    out = src.with_name(src.stem.replace("_share", "_bytecode_experiment") + ".zip")
    work = ROOT / "dist" / "_bytecode_tmp"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    print("1. 解压", src.name)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(work)
    ok_dir = work / "OKWW-GB" / OK_REL
    py_before = len(list(ok_dir.rglob("*.py")))
    print(f"2. 字节码化 {py_before} 个 .py（legacy 布局）")
    r = subprocess.run([sys.executable, "-m", "compileall", "-q", "-f", "-b", str(ok_dir)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-800:])
        return 1
    removed = 0
    for py in list(ok_dir.rglob("*.py")):
        pyc = py.with_suffix(".pyc")
        if not pyc.exists():
            print("  缺 pyc，中止:", py.relative_to(ok_dir))
            return 1
        py.unlink()
        removed += 1
    # __pycache__ 目录清掉（pyc 已提升到模块位置）
    for cache in list(ok_dir.rglob("__pycache__")):
        shutil.rmtree(cache)
    print(f"3. 删除 {removed} 个 .py，pyc 顶位")
    print("4. 打实验包", out.name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(work.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(work))
    shutil.rmtree(work)
    print("完成:", out.name, f"({out.stat().st_size/1024/1024:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
