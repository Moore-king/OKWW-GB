"""卡死取证：找到正在运行的 AppService（ok-ww 影子宿主），用 py-spy 抓 Python 堆栈。

不需要目标进程配合（py-spy 从进程外读内存），窗口完全卡死也能抓。

注意：如果 stealth.json 的 identity.unlink_modules 生效（默认生效），py-spy 认不出
这是 Python 进程（python312.dll 已从模块表摘掉），会报 "Failed to find python version"。
需要抓栈时先把 unlink_modules 改成 []，重启复现，抓完再改回去。
用法：
    python tools\\dump_hang.py            # 自动找带窗口的 AppService
    python tools\\dump_hang.py --pid 1234
    python tools\\dump_hang.py --no-open  # 不自动打开记事本
"""

from __future__ import annotations

import argparse
import ctypes
import json
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYSPY = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "python" / "Scripts" / "py-spy.exe"
LOG = ROOT / "tools" / "dump_hang.log"


def log(message: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
    print(line)
    try:
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def windows_of(pid: int) -> list[tuple[int, str]]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    found: list[tuple[int, str]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def callback(hwnd, _lparam):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        if user32.IsWindowVisible(hwnd):
            found.append((hwnd, buffer.value))
        return True

    user32.EnumWindows(callback, 0)
    return found


def appservice_pids() -> list[int]:
    try:
        output = subprocess.run(["tasklist", "/fi", "imagename eq AppService.exe", "/fo", "csv", "/nh"],
                                capture_output=True, text=True, timeout=20).stdout
    except Exception as error:  # noqa: BLE001
        log(f"tasklist failed: {error}")
        return []
    pids = []
    for line in output.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[1].isdigit():
            pids.append(int(parts[1]))
    return pids


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, default=0)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()

    if not PYSPY.is_file():
        log(f"[x] 找不到 py-spy: {PYSPY}")
        return 2

    # KNOWN-ISSUES #2: unlink_modules 生效时 py-spy 认不出 Python 进程，先检查免白抓
    try:
        stealth_json = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "stealth.json"
        modules = (json.loads(stealth_json.read_text(encoding="utf-8"))
                   .get("identity", {}).get("unlink_modules")) or []
        if modules:
            log(f"[!] unlink_modules 仍生效（{modules}），py-spy 大概率抓不到堆栈"
                f"（报 Failed to find python version）。")
            log("[!] 请先: python tools\\hang_diag.py on → 重启软件复现 → 再来抓 →"
                " python tools\\hang_diag.py off")
    except (OSError, ValueError):
        pass

    candidates = [args.pid] if args.pid else appservice_pids()
    if not candidates:
        log("[x] 没有正在运行的 AppService 进程（是不是已经关掉了？）")
        return 3

    chosen = None
    for pid in candidates:
        titles = [title for _hwnd, title in windows_of(pid)]
        log(f"检查 PID {pid}: 窗口={titles or '无'}")
        if args.pid or any("Recorder" in title or "OK-WW" in title for title in titles):
            chosen = pid
            break
    if chosen is None:
        chosen = candidates[0]

    out = ROOT / time.strftime("hang-%Y%m%d-%H%M%S.txt")
    log(f"抓取 PID {chosen} 的堆栈 ...")
    try:
        result = subprocess.run([str(PYSPY), "dump", "--pid", str(chosen)],
                                capture_output=True, text=True, timeout=90)
        text = (result.stdout or "") + (result.stderr or "")
    except Exception as error:  # noqa: BLE001
        text = f"py-spy 执行失败: {error}"

    out.write_text(f"pid: {chosen}\n\n{text}", encoding="utf-8")
    if "Failed to find python version" in text:
        log("[!] py-spy 认不出这是 Python 进程：stealthfw 把 python312.dll 从模块链表里摘掉了。")
        log("    要么临时把 stealth.json 的 identity.unlink_modules 改成 []，要么直接看 safe delete 是否已解决卡死。")
    ok = "Thread " in text or "Threads" in text
    log(f"{'[ok]' if ok else '[x]'} 已写入 {out}")
    if not ok:
        log("输出里没有线程信息，可能权限不足或进程已退出；把本文件和 dump_hang.log 一起发回。")

    if not args.no_open:
        try:
            os.startfile(str(out))
        except Exception:  # noqa: BLE001
            pass
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
