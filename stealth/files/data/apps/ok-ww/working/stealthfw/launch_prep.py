"""启动准备：seed 轮换 + 影子修复/清扫 + 日志清理，合并为一次 Python 调用（P1-6）。

由 run.ps1 通过环境变量传入 working 目录/是否轮换/是否强制重建；输出沿用 repair
的 JSON 及 seed_rotator 的进度文本（成功时启动器不显示，失败时写入启动日志）。
"""

from __future__ import annotations

import importlib.util
import os


def _install_root(working: str) -> str:
    root = working
    for _ in range(5):
        root = os.path.dirname(root)
    return root


def _rotate(working: str) -> None:
    path = os.path.join(_install_root(working), "seed_rotator.py")
    spec = importlib.util.spec_from_file_location("_okww_seed_rotator", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"seed_rotator.py not found: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.rotate()


def prepare(rotate: bool = False, force: bool = False) -> int:
    working = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if rotate:
        _rotate(working)
    from stealthfw import cli
    return cli.cmd_repair(["--force"] if force else [])


if __name__ == "__main__":
    raise SystemExit(prepare(os.environ.get("OKWW_GB_ROTATE") == "1",
                             os.environ.get("OKWW_GB_FORCE") == "1"))
