"""检查发行包运行时里是否带齐了新功能需要的第三方库。

背景：OKWW-GB 的 `python/` 是预置运行时，不随 pip 安装；官方某次更新引入新依赖时，
如果只替换应用代码，运行到对应功能才会报 ModuleNotFoundError（v3.8.28 的云游戏
DevTools 任务就是懒加载 websockets，容易漏）。

用法：

    python tools\\check_runtime_deps.py

打包脚本会在生成 zip 前调用；缺库时直接中止，避免发出“看着能启动、点某个任务才崩”的包。
"""

from __future__ import annotations

import importlib
import sys

# (模块名, 最低版本或 None, 用途)
REQUIRED = [
    ("websockets", "17.4", "云游戏 DevTools / 兑换码任务（v3.8.28 新增）"),
    ("dulwich", None, "云游戏/任务相关懒加载（v3.8.31 实测运行时需带齐）"),
    ("truststore", None, "HTTPS 信任链懒加载（v3.8.31 实测）"),
    ("starlette", None, "MCP 服务端依赖（v3.8.31 实测）"),
    ("uvicorn", None, "MCP 服务端依赖（v3.8.31 实测）"),
]


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = []
    for chunk in str(text).split(".")[:4]:
        digits = "".join(ch for ch in chunk if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def check_required() -> list[tuple[bool, str, str]]:
    results: list[tuple[bool, str, str]] = []
    for module_name, minimum, purpose in REQUIRED:
        try:
            module = importlib.import_module(module_name)
        except Exception as error:  # noqa: BLE001
            results.append((False, module_name, f"缺失（{purpose}）：{type(error).__name__}"))
            continue
        found = getattr(module, "__version__", "?")
        if minimum and _version_tuple(found) < _version_tuple(minimum):
            results.append((False, module_name, f"版本 {found}，需要 >= {minimum}（{purpose}）"))
        else:
            results.append((True, module_name, f"{found}（{purpose}）"))
    return results


def main() -> int:
    print(f"运行时：{sys.executable}")
    failed = 0
    for ok, name, detail in check_required():
        print(f"{'[ok  ]' if ok else '[FAIL]'} {name}: {detail}")
        failed += 0 if ok else 1
    if failed:
        print("\n运行时缺依赖：从官方包对应的 site-packages 补入，或先别打包。")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
