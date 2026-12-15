"""卡死取证辅助：一键开/关"诊断模式"（摘除 unlink_modules 以便 py-spy 认出 Python 进程）。

背景（KNOWN-ISSUES #2）：stealth.json 的 identity.unlink_modules 默认摘掉
python312.dll / python3.dll，py-spy 抓栈会报 "Failed to find python version from
target process"。诊断模式把它临时置空，抓完栈再还原。

用法：
    python tools\\hang_diag.py status   # 查看当前状态
    python tools\\hang_diag.py on       # 开诊断模式：备份并置空 unlink_modules
    python tools\\hang_diag.py off      # 还原备份，关诊断模式

流程：on → 重启软件复现卡死 → python tools\\dump_hang.py 抓栈 → off 还原。
备份文件是 stealth.json.diagbak（同目录）；软件运行中改文件无效，必须重启才生效。
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEALTH_JSON = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "stealth.json"
BAK = STEALTH_JSON.with_name("stealth.json.diagbak")


def _load() -> dict:
    try:
        return json.loads(STEALTH_JSON.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"[FAIL] 找不到 {STEALTH_JSON}")
    except ValueError as e:
        sys.exit(f"[FAIL] stealth.json 不是合法 JSON: {e}")


def _save(data: dict) -> None:
    # 与现文件保持一致：2 空格缩进、ensure_ascii=False、结尾换行
    STEALTH_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def status() -> None:
    data = _load()
    modules = (data.get("identity") or {}).get("unlink_modules")
    print(f"stealth.json: {STEALTH_JSON}")
    print(f"unlink_modules: {modules}")
    print(f"诊断模式: {'开（记得抓完 off 还原）' if BAK.exists() else '关'}")
    print(f"备份文件: {BAK}{'（存在）' if BAK.exists() else '（无）'}")


def turn_on() -> None:
    if BAK.exists():
        sys.exit("[FAIL] 诊断模式已是开（存在备份），先 off 还原再重新 on")
    data = _load()
    identity = data.setdefault("identity", {})
    current = identity.get("unlink_modules") or []
    if not current:
        print("[OK] unlink_modules 本来就是空，无需诊断模式")
        return
    shutil.copy2(STEALTH_JSON, BAK)
    identity["unlink_modules"] = []
    _save(data)
    print("[OK] 诊断模式已开（unlink_modules 置空，原值已备份）")
    print("  下一步：重启软件 → 复现卡死 → python tools\\dump_hang.py → python tools\\hang_diag.py off")


def turn_off() -> None:
    if not BAK.exists():
        print("[OK] 无备份，诊断模式本来就没开，无需还原")
        return
    shutil.move(str(BAK), str(STEALTH_JSON))
    print("[OK] 已还原 stealth.json，诊断模式关闭")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"status": status, "on": turn_on, "off": turn_off}.get(cmd, status)()


if __name__ == "__main__":
    main()
