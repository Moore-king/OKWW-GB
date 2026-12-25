"""不碰账号的端到端测试 3：插件停用状态重启后保持（P1 bug 回归）。

预置 configs/plugin_switches.json = {"ok_coco_battle": false}，隔离启动真实 OKWW-GB：
- ok_coco_battle 不得出现在 imported_scripts / 页签 / 任务里，AxisRecorder 钩子不得挂上；
- ok_team_workshop 仍正常加载（未受牵连）；
- plugin_switches.json 保持原样；关窗后正常退出。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ZIP = ROOT / "dist" / "OKWW-GB_v4.0.1.11_share.zip"

PROBE = r'''
import json, os, sys, time, traceback
WORK = os.getcwd()
sys.path.insert(0, WORK)
REPORT = os.environ["E2E_REPORT"]
STATE = {}
def save(d):
    with open(REPORT, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
def _hard_exit(code):
    # 同 e2e_isolated_host：offscreen Qt 退出时 DLL detach 崩溃，用 TerminateProcess 保留退出码
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.TerminateProcess.restype = wintypes.BOOL
        k.TerminateProcess(k.GetCurrentProcess(), int(code) & 0xFFFFFFFF)
    except Exception:
        os._exit(code)
try:
    from stealthfw import install, configure
    install(WORK)
    from config import config
    config["windows"]["start_exe"] = False
    config["check_mutex"] = False
    configure(config)
    from ok import OK, og
    import ok as okmod
    from PySide6.QtCore import QTimer
    _orig = okmod.App.show_main_window
    def _show(self):
        _orig(self)
        def probe():
            try:
                tm = og.task_manager
                win = self.main_window
                ctrl = getattr(win, "_imported_tab_controller", None)
                from ok.task.task import ExecutorOperation
                rep = {
                    "imported_plugins": sorted(tm.imported_scripts),
                    "coco_tabs": sorted(type(w).__name__ for w in (ctrl.custom_tabs.get("ok_coco_battle", []) if ctrl else [])),
                    "workshop_tabs": sorted(type(w).__name__ for w in (ctrl.custom_tabs.get("ok_team_workshop", []) if ctrl else [])),
                    "coco_tasks": sorted(type(t).__name__ for t in (tm.imported_scripts.get("ok_coco_battle") or {}).get("tasks") or []),
                    "recorder_installed": getattr(ExecutorOperation, "_axis_recorder", None) is not None,
                    "switch_content": json.load(open(os.path.join(WORK, "configs", "plugin_switches.json"), encoding="utf-8")),
                    "pages": sorted(type(p).__name__ for p in win._pages.values()),
                }
                save(rep)
                win.close()
            except Exception:
                save({"error": traceback.format_exc()})
                from PySide6.QtWidgets import QApplication as QApplication
                QApplication.instance().exit(1)
        QTimer.singleShot(3500, probe)
    okmod.App.show_main_window = _show
    ok = OK(config)
    code = 0
    try:
        ok.start()
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    try:
        rep = json.load(open(REPORT, encoding="utf-8")) if os.path.isfile(REPORT) else {}
        rep["exit_code"] = code
        save(rep)
    except Exception:
        pass
    _hard_exit(code)
except Exception:
    save({"fatal": traceback.format_exc()})
    _hard_exit(2)
'''



def cleanup_tree(path):
    """删除临时目录：chmod 重试 + 等待句柄释放（E2E 残留在 TEMP 里不卫生）。"""
    import time as _time
    def _onerr(func, p, exc):
        try:
            os.chmod(p, 0o777)
            func(p)
        except Exception:
            pass
    for _ in range(8):
        shutil.rmtree(path, onerror=_onerr)
        if not os.path.lexists(path):
            return True
        _time.sleep(0.5)
    return not os.path.lexists(path)

def main() -> int:
    zip_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_ZIP
    if not zip_path.is_file():
        raise SystemExit(f"zip not found: {zip_path}")
    tmp = Path(tempfile.mkdtemp(prefix="okww_e2e_switch_"))
    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        root = tmp / "OKWW-GB"
        work = root / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
        py = root / "ok-ww" / "data" / "apps" / "ok-ww" / "python" / "python.exe"
        basic_path = work / "configs" / "Basic Options.json"
        basic = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        basic.update({"Auto Start Game When App Starts": False, "Enable MCP Server": False,
                      "Create Desktop Shortcut": False, "Create Start Menu Shortcut": False,
                      "Kill Launcher After Start": False, "Auto Resize Game Window": False})
        basic_path.write_text(json.dumps(basic, ensure_ascii=False, indent=2), encoding="utf-8")
        (work / "configs" / "main_window.json").write_text(json.dumps({"last_version": "v4.0.1.11"}), encoding="utf-8")
        (work / "configs" / "plugin_switches.json").write_text(json.dumps({"ok_coco_battle": False}), encoding="utf-8")
        probe = work / "_e2e_switch_probe.py"
        probe.write_text(PROBE, encoding="utf-8")
        sandbox = tmp / "sandbox"
        for sub in ("Local", "Roaming", "Temp"):
            (sandbox / sub).mkdir(parents=True)
        report_path = tmp / "report.json"
        env = os.environ.copy()
        env.update({
            "LOCALAPPDATA": str(sandbox / "Local"), "APPDATA": str(sandbox / "Roaming"),
            "TEMP": str(sandbox / "Temp"), "TMP": str(sandbox / "Temp"),
            "QT_QPA_PLATFORM": "offscreen", "OK_DISABLE_PYAPPIFY": "1",
            "PYAPPIFY_UPGRADEABLE": "0", "PYTHONIOENCODING": "utf-8", "E2E_REPORT": str(report_path),
        })
        proc = subprocess.run([str(py), str(probe)], cwd=work, env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=150)
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
        print("=== plugin switch persistence E2E ===")
        print(f"rc={proc.returncode}")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        errs = []
        def check(cond, msg):
            if not cond:
                errs.append(msg)
        check("error" not in report and "fatal" not in report, f"probe error: {report.get('error') or report.get('fatal')}")
        check("ok_coco_battle" not in (report.get("imported_plugins") or []),
              f"disabled plugin loaded: {report.get('imported_plugins')}")
        check("ok_team_workshop" in (report.get("imported_plugins") or []),
              f"unrelated plugin missing: {report.get('imported_plugins')}")
        check(report.get("coco_tabs") == [] and report.get("coco_tasks") == [],
              f"disabled plugin tabs/tasks present: {report.get('coco_tabs')} / {report.get('coco_tasks')}")
        check(report.get("recorder_installed") is False, "disabled plugin recorder hooks installed")
        check((report.get("switch_content") or {}).get("ok_coco_battle") is False,
              f"switch file changed: {report.get('switch_content')}")
        check(report.get("exit_code") == 0, f"exit code {report.get('exit_code')}")
        if errs:
            print("FAIL:", *errs, sep="\n  - ")
            return 1
        print("PASS: plugin switch persistence E2E")
        return 0
    finally:
        cleanup_tree(tmp)


if __name__ == "__main__":
    raise SystemExit(main())
