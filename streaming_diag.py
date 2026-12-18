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
    tokens = [t for t in str(result).split() if 'moonlight' in t or 'dm_find' in t or 'window_switch' in t]
    emit(f'[4] stealthfw 串流层安装: {tokens if tokens else "(未激活——检查补丁是否装上)"}')
    # 用我们补丁的真实路径测: 按 exe/标题枚举 moonlight 窗口(不经 psutil),
    # 并且看下拉数据源里有没有固定项。原来用 win_cfg["exe"](游戏 exe)测是误报。
    from stealthfw.moonlight_stream import _enumerate_moonlight_windows, _moonlight_bounds
    found = _enumerate_moonlight_windows()
    emit(f'[4b] okwwgb 的 moonlight 窗口枚举(exe/标题, 零psutil): {len(found)} 个')
    for hwnd, title in found:
        x, y, w, h, minimized = _moonlight_bounds(hwnd)
        vis = win32gui.IsWindowVisible(hwnd) if win32gui else '?'
        emit(f'    hwnd={hwnd} 标题={title!r} 可见={vis} 有效尺寸={w}x{h} 最小化={minimized}')
        if w <= 10 or h <= 10:
            emit('       ⚠ 该窗口尺寸无效(连 DWM/GetWindowRect 都拿不到)——请把本文件发给维护者')
    if found:
        emit('     → okwwgb 能识别 moonlight 窗口; 下拉里应有 Moonlight 项')
    else:
        emit('     → 枚举不到 moonlight 窗口(确认串流已开始、窗口标题含 Moonlight)')
except Exception as e:
    import traceback
    emit(f'[4] 匹配测试异常: {type(e).__name__}: {e}')
    emit(traceback.format_exc())

# ---- 5. 抓一帧: PrintWindow 到底拿到了什么画面(不初始化整个应用) ----
emit('')
emit('[5] 抓帧测试(PrintWindow 对 moonlight 窗口):')
try:
    import ctypes
    import win32ui
    import win32con
    _frame = None
    _target = None
    # 优先抓标题含 Moonlight 且可见的串流窗(SDL_app), 其次任一 moonlight 窗
    for hwnd, title in found:
        if 'moonlight' in title.lower() and win32gui.IsWindowVisible(hwnd):
            _target = (hwnd, title)
            break
    if _target is None and found:
        _target = found[0]
    if _target is None:
        emit('    没有 moonlight 窗口, 跳过抓帧')
    else:
        hwnd, title = _target
        _l, _t, _r, _b = win32gui.GetWindowRect(hwnd)
        w, h = _r - _l, _b - _t
        emit(f'    目标 hwnd={hwnd} 标题={title!r} GetWindowRect={w}x{h}')
        # 最小化窗口 GetWindowRect 无意义, 用同进程可见窗或给个默认尺寸
        if w <= 10 or h <= 10:
            for hwnd2, title2 in found:
                if hwnd2 == hwnd:
                    continue
                _l2, _t2, _r2, _b2 = win32gui.GetWindowRect(hwnd2)
                if _r2 - _l2 > 10 and _b2 - _t2 > 10:
                    w, h = _r2 - _l2, _b2 - _t2
                    emit(f'    原窗最小化, 改用同进程窗尺寸 {w}x{h}')
                    break
        if w > 10 and h > 10:
            wnd_dc = win32gui.GetWindowDC(hwnd)
            dc = win32ui.CreateDCFromHandle(wnd_dc)
            mem = dc.CreateCompatibleDC()
            bmp = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(dc, w, h)
            mem.SelectObject(bmp)
            ctypes.windll.user32.PrintWindow(hwnd, mem.GetSafeHdc(), 2)  # PW_RENDERFULLCONTENT
            import numpy as np
            bits = bmp.GetBitmapBits(True)
            frame = np.frombuffer(bits, dtype=np.uint8).reshape(h, w, 4)[:, :, :3]
            emit(f'    PrintWindow 帧: {w}x{h} 均值={frame.mean():.2f} 标准差={frame.std():.2f} '
                 f'最小={frame.min()} 最大={frame.max()}')
            # 存 PNG(供肉眼确认)
            try:
                from PIL import Image
                Image.fromarray(frame).save(str(ROOT / '串流抓帧.png'))
                emit('    已存 PNG: 串流抓帧.png(请打开肉眼确认是不是游戏画面)')
            except Exception as e:
                emit(f'    PNG 保存失败: {type(e).__name__}: {e}')
            if frame.std() < 3:
                emit('    ⚠ 画面近似纯色(黑屏/白屏)——PrintWindow 截不到硬件加速串流窗, 这就是任务识别失败的原因')
            else:
                emit('    画面有内容; 对比你眼睛看到的画面, 若不一致说明截到的是别的窗口')
            win32gui.DeleteObject(bmp.GetHandle())
            mem.DeleteDC()
            dc.DeleteDC()
            win32gui.ReleaseDC(hwnd, wnd_dc)
except Exception as e:
    import traceback
    emit(f'[5] 抓帧异常: {type(e).__name__}: {e}')
    emit(traceback.format_exc())

emit('')
emit('诊断结束。请把 串流诊断结果.txt 和 串流抓帧.png 两个文件完整发给维护者。')
write_result_file()
