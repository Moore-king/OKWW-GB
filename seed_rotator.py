"""OKWW-GB 换seed启动器核心逻辑（每次启动 = 全新身份）。

由「换seed启动器.cmd」调用，用包内 python.exe 执行，CMD 只负责提权和调用本脚本。

流程：
  [1/4] 关闭上一次的影子宿主进程（优先 psutil 按完整路径精确匹配，
        绝不误杀恰好同名的其他软件；psutil 不可用才退回 taskkill 按映像名，
        映像名由 seed 派生随机，误杀概率极低）；
  [2/4] 清扫本项目所有旧影子运行时——复用 stealthfw.cleanup_others：
        结构识别（解释器核心 + app 入口，不依赖 seed）+ owner.txt hex 锚点
        （coco-ww-GB 共存互不误删）+ junction 只删链接不删目标 +
        正在运行的影子自动跳过。覆盖 shadow_parents() 全部位置池，
        旧 seed、断链、历史遗留的影子一次清光；
  [3/4] 生成 32 位 hex 新 seed 写入 stealth.json（其余键原样保留）；
  [4/4] 启动「OKWW-GB 启动.cmd」——启动器的 repair 流程会再清扫一遍，
        作为第二道网。

本文件与「换seed启动器.cmd」登记在 root_files：随更新机制同步到所有用户，
永远不碰用户数据（configs/logs/cache/stealth.json 的非 seed 键）。
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time

INSTALL_ROOT = os.path.dirname(os.path.abspath(__file__))
WORKING = os.path.join(INSTALL_ROOT, "ok-ww", "data", "apps", "ok-ww", "working")
STEALTH_JSON = os.path.join(WORKING, "stealth.json")
SHADOW_STATE = os.path.join(WORKING, "stealth_shadow.txt")
LAUNCHER = os.path.join(INSTALL_ROOT, "OKWW-GB 启动.cmd")

CREATION_FLAGS = 0x08000000  # CREATE_NO_WINDOW


def _read_shadow_exe() -> str:
    """stealth_shadow.txt 第一行 = 上一次影子宿主 exe 路径。"""
    if not os.path.isfile(SHADOW_STATE):
        return ""
    try:
        with open(SHADOW_STATE, "r", encoding="utf-8") as handle:
            return handle.readline().strip()
    except OSError:
        return ""


def _kill_previous(exe_path: str) -> None:
    """[1/4] 关闭上一次的影子宿主进程。

    psutil 按 exe 完整路径精确匹配（同名的无关软件不受影响）；
    psutil 不可用时退回 taskkill 按映像名。杀不掉也没关系：
    下一步清扫的 in-use 保护会跳过它，启动器 repair 下次启动再补刀。
    """
    if not exe_path:
        print("  [1/4] 无上次进程记录，跳过")
        return
    exe_name = os.path.basename(exe_path)
    print(f"  [1/4] 正在关闭上次宿主: {exe_name}")
    try:
        import psutil
    except ImportError:
        psutil = None
    if psutil is not None:
        target = os.path.normcase(os.path.abspath(exe_path))
        victims = []
        for proc in psutil.process_iter(["exe"]):
            try:
                proc_exe = proc.info.get("exe") or ""
            except psutil.Error:
                continue
            if proc_exe and os.path.normcase(os.path.abspath(proc_exe)) == target:
                victims.append(proc)
        if not victims:
            print("        上次宿主未在运行")
            return
        for proc in victims:
            try:
                proc.kill()
            except psutil.Error:
                pass
        _gone, alive = psutil.wait_procs(victims, timeout=10)
        print("        已退出" if not alive else "        部分进程未退出，继续执行")
        return
    # 降级路径：按映像名（影子宿主名随机派生，全局误杀概率极低）
    subprocess.run(["taskkill", "/F", "/IM", exe_name],
                   capture_output=True, creationflags=CREATION_FLAGS)
    for _ in range(10):
        result = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {exe_name}"],
            capture_output=True, creationflags=CREATION_FLAGS)
        if exe_name.lower() not in result.stdout.decode("oem", "replace").lower():
            print("        已退出")
            return
        time.sleep(1)
    print("        等待超时，继续执行")


def _delete_recorded_shadow(exe_path: str) -> None:
    """降级用的定点删除：只删 stealth_shadow.txt 记录的那一个影子目录。

    os.rmdir 对 junction 只删链接不删目标；目录里有嵌套内容时删不动、
    原样保留并提示（正常影子只有文件 + junction，不会走到这一步）。
    """
    if not exe_path:
        print("        无影子记录，跳过")
        return
    shadow_dir = os.path.dirname(exe_path)
    if not os.path.isdir(shadow_dir):
        print("        旧影子目录不存在，跳过")
        return
    try:
        for entry in os.scandir(shadow_dir):
            try:
                if entry.is_dir(follow_symlinks=False):
                    os.rmdir(entry.path)   # junction: 只删链接
                else:
                    os.unlink(entry.path)
            except OSError:
                pass
        os.rmdir(shadow_dir)
        print(f"        已删除: {shadow_dir}")
    except OSError as error:
        print(f"        删除失败: {error}")


def _sweep_old_shadows() -> None:
    """[2/4] 清扫本项目所有旧影子（复用 stealthfw，识别/保护逻辑单源）。

    cleanup_others 的 keep 参数传安装根（不可能是任何影子目录），
    所以连 stealth_shadow.txt 记录的当前旧影子也在清扫范围内。
    stealthfw 不可用时退回只删记录的那一个。
    """
    print("  [2/4] 正在清扫旧影子运行时...")
    try:
        sys.path.insert(0, WORKING)
        from stealthfw import shadow as shadow_module
    except Exception as error:  # noqa: BLE001 - 降级不拦启动
        print(f"        stealthfw 不可用（{error}），退回定点删除")
        _delete_recorded_shadow(_read_shadow_exe())
        return
    skipped: list[str] = []
    failed: list[str] = []
    try:
        removed = shadow_module.cleanup_others(
            INSTALL_ROOT, current_app=WORKING,
            skipped=skipped, failed=failed)
    except Exception as error:  # noqa: BLE001 - 降级不拦启动
        print(f"        清扫异常（{error}），退回定点删除")
        _delete_recorded_shadow(_read_shadow_exe())
        return
    if removed:
        for path in removed:
            print(f"        已删除: {path}")
    else:
        print("        没有旧影子")
    for path in skipped:
        print(f"        正在运行，已跳过: {path}")
    for path in failed:
        print(f"        删除失败，下次启动再试: {path}")


def _generate_new_seed() -> None:
    """[3/4] 生成 32 位 hex 新 seed 写入 stealth.json（其余键原样保留）。"""
    print("  [3/4] 正在生成新 seed...")
    try:
        with open(STEALTH_JSON, "r", encoding="utf-8-sig") as handle:
            settings = json.load(handle)
    except (OSError, ValueError):
        settings = {}
    seed = hashlib.sha256(os.urandom(32)).hexdigest()[:32]
    settings["seed"] = seed
    try:
        with open(STEALTH_JSON, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, indent=2, ensure_ascii=False)
        print(f"        新 seed 已写入: {seed}")
    except OSError as error:
        print(f"        写入失败: {error}（本次沿用旧 seed）")


def _launch() -> None:
    """[4/4] 启动 OKWW-GB（启动器 repair 会再清扫一遍作为第二道网）。"""
    print("  [4/4] 启动 OKWW-GB...")
    print()
    os.startfile(LAUNCHER)


def main(argv: list[str]) -> int:
    no_launch = "--no-launch" in argv

    def finish() -> int:
        if no_launch:
            print("  (--no-launch) 跳过启动，流程到此结束")
            return 0
        _launch()
        return 0

    # 第一次启动：无 stealth.json → 直接启动
    if not os.path.isfile(STEALTH_JSON):
        print("  首次启动，直接启动")
        return finish()

    try:
        with open(STEALTH_JSON, "r", encoding="utf-8-sig") as handle:
            settings = json.load(handle)
    except (OSError, ValueError):
        settings = {}

    if not settings.get("seed"):
        # 无 seed → 首次启动，load_settings 会自动生成
        print("  无 seed，首次启动，直接启动")
        return finish()

    # 第二次及以后：关旧宿主 → 清扫旧影子 → 换 seed → 启动
    print()
    print("  ===== 换seed启动器 =====")
    print()
    _kill_previous(_read_shadow_exe())
    _sweep_old_shadows()
    _generate_new_seed()
    return finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
