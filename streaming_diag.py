# -*- coding: utf-8 -*-
"""OKWW-GB 串流环境自诊断。

在装了 okwwgb 的机器上运行（串流诊断.cmd 会用内置 python 调起本脚本），
把 moonlight 窗口匹配环境的真实数据全部报出来：
  - 本诊断/okwwgb 的运行权限等级
  - moonlight 进程清单（进程名/exe 路径/psutil 能否查询）
  - moonlight 全部顶层窗口（句柄/标题/类名/可见/可响应/边界）
  - 框架 find_hwnd 原始匹配结果 + stealthfw 标题兜底结果
  - Moonlight Streaming 配置内容
结果打印到控制台并写入安装根目录的 串流诊断结果.txt。
本脚本只读不改任何东西。
"""
import ctypes
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKING = ROOT / 'ok-ww' / 'data' / 'apps' / 'ok-ww' / 'working'
sys.path.insert(0, str(WORKING))
try:
    os_cwd_ok = True
    import os
    os.chdir(WORKING)
except Exception:
    os_cwd_ok = False

out = io.StringIO()
WRITTEN = {'done': False}


def write_result_file():
    if WRITTEN['done']:
        return
    try:
        (ROOT / '串流诊断结果.txt').write_text(out.getvalue(), encoding='utf-8')
        print('\n结果已写入: ' + str(ROOT / '串流诊断结果.txt'))
        WRITTEN['done'] = True
    except Exception as e:  # noqa: BLE001
        print('结果文件写入失败:', e)


import atexit
atexit.register(write_result_file)


def _crash_hook(tp, val, tb):
    import traceback as _tb
    out.write('\n[诊断脚本自身崩溃——把本文件整体发给维护者]\n')
    out.write(_tb.format_exception(tp, val, tb)[-1] if isinstance(_tb.format_exception(tp, val, tb), list)
              else str(_tb.format_exception(tp, val, tb)))


sys.excepthook = _crash_hook


def emit(line=''):
    text = str(line)
    print(text)
    out.write(text + '\n')


def is_elevated():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


emit('=' * 62)
emit('OKWW-GB 串流环境自诊断')
emit('=' * 62)

import datetime
emit('时间: ' + datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
emit(f'[0] 本诊断运行权限: {"管理员(与 okwwgb 正式运行一致)" if is_elevated() else "普通(非管理员!)——正式 okwwgb 是管理员, 结论可能不同"}')

# ---- 1. 配置 ----
cfg_path = WORKING / 'configs' / 'Moonlight Streaming.json'
emit('')
emit('[1] Moonlight Streaming 配置: ' + ('存在' if cfg_path.exists() else '不存在(串流模式未启用!)'))
if cfg_path.exists():
    try:
        data = json.loads(cfg_path.read_text(encoding='utf-8-sig'))
        for k, v in data.items():
            emit(f'    {k} = {v!r}')
    except Exception as e:
        emit(f'    读取失败: {type(e).__name__}: {e}')

try:
    import config as app_config
    emit(f'[1b] okwwgb 版本: {getattr(app_config, "version", "?")}')
    win_cfg = app_config.config.get('windows') if isinstance(app_config.config, dict) else None
    emit(f'[1c] 当前 windows.exe 过滤名单: {win_cfg.get("exe") if isinstance(win_cfg, dict) else "?"}')
    emit(f'[1d] 当前 interaction: {win_cfg.get("interaction") if isinstance(win_cfg, dict) else "?"}')
except Exception as e:
    emit(f'[1b] 读 okwwgb 配置失败: {type(e).__name__}: {e}')

# ---- 2. moonlight 进程 ----
emit('')
try:
    import psutil
except ImportError:
    psutil = None
    emit('[2] psutil 不可用(异常)')
moons = []
if psutil:
    for p in psutil.process_iter(['name']):
        try:
            n = (p.info.get('name') or '')
        except Exception:
            continue
        if 'moonlight' in n.casefold():
            moons.append(p)
emit(f'[2] moonlight 进程: {len(moons)} 个')
for p in moons:
    try:
        exe = p.exe()
        emit(f'    {p.name()}  exe={exe}  psutil查询: 正常')
    except Exception as e:
        emit(f'    {p.name()}  psutil查询失败: {type(e).__name__}  ← okwwgb 的窗口枚举同样查不到它, 窗口会被丢弃(串流失明的直接原因)')

# ---- 3. moonlight 全部顶层窗口 ----
emit('')
emit('[3] moonlight 全部顶层窗口:')
try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    emit('    pywin32 不可用(异常)')
moon_pids = set()
if psutil:
    for p in moons:
        try:
            moon_pids.add(p.pid)
        except Exception:
            pass
rows = []
if win32gui:
    def _cb(hwnd, _extra):
        try:
            import win32process
            _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid in moon_pids:
                t = win32gui.GetWindowText(hwnd)
                c = win32gui.GetClassName(hwnd)
                visible = bool(win32gui.IsWindowVisible(hwnd))
                enabled = bool(win32gui.IsWindowEnabled(hwnd))
                ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
                tool = bool(ex & 0x00000080)
                rows.append((hwnd, t, c, visible, enabled, tool))
        except Exception as e:
            rows.append((hwnd, f'<查询失败 {type(e).__name__}>', '', False, False, False))
        return True
    try:
        win32gui.EnumWindows(_cb, None)
    except Exception as e:
        emit(f'    EnumWindows 异常: {type(e).__name__}: {e}')
if not rows:
    emit('    (没有找到任何 moonlight 窗口——moonlight 没开? 或进程权限导致枚举不可见)')
for hwnd, t, c, visible, enabled, tool in rows:
    try:
        from ok.util import win32_window as _ww
        b = _ww.get_window_bounds(hwnd)
        bounds = f'{b[4]}x{b[5]} @({b[0]},{b[1]})'
    except Exception as e:
        bounds = f'边界查询失败 {type(e).__name__}'
    emit(f'    hwnd={hwnd} 标题={t!r} 类名={c!r} 可见={visible} 可响应={enabled} 工具窗={tool} 边界={bounds}')

# ---- 4. 框架原始匹配 + 标题兜底 ----
emit('')
try:
    import stealthfw.adapters as adapters
    result = adapters.apply()
    tokens = [t for t in str(result).split() if 'moonlight' in t]
    emit(f'[4] stealthfw 串流层安装: {tokens if tokens else "(未激活——检查 [1] 的模式开关)"}')
    import ok.device.DeviceManager as dm
    if isinstance(win_cfg, dict):
        exe_filter = win_cfg.get('exe') or list(getattr(app_config, 'MOONLIGHT_EXES', []))
    else:
        exe_filter = ['moonlight-qt.exe', 'Moonlight.exe']
    r = dm.find_hwnd(None, exe_filter, 0, 0, player_id=-1, class_name=None,
                     selected_hwnd=0, top_hwnd_class=None)
    emit(f'[4b] find_hwnd(exe={exe_filter}) 结果: hwnd={r[1]} 标题={r[0]!r} 尺寸={r[5]}x{r[6]}')
    if r[1]:
        emit('     → okwwgb 能看到串流窗口, F9 应可正常捕获')
    else:
        emit('     → okwwgb 看不到串流窗口(把本文件发给维护者定位)')
except Exception as e:
    import traceback
    emit(f'[4] 匹配测试异常: {type(e).__name__}: {e}')
    emit(traceback.format_exc())

emit('')
emit('诊断结束。请把本文件(串流诊断结果.txt)完整发给维护者。')
write_result_file()
