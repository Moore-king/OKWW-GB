# -*- coding: utf-8 -*-
"""OKWW-GB 串流环境自诊断（双形态）。

在装了 okwwgb 的机器上运行（串流诊断.cmd 会用内置 python 调起本脚本）。
先判定当前串流形态，再跑对应诊断段：
  浏览器串流(云玩加)形态（当前主方案）——[B1]-[B5]：
    - 共享链接（脱敏展示）与填入时间（链接有效期最长 1 小时，过期提示）
    - 链接主机 TCP 443 连通性（只连不通内容，不消耗链接）
    - 本项目拉起的浏览器进程（exe/版本/工作目录/启动时间）
    - playwright 缓存目录（cache/playwright）状态
    - 串流浏览器窗口边界 vs 屏幕工作区（超屏判定 + 分辨率自适应预判）
  Moonlight 双机形态（回退用）——[2]-[5]：
    - moonlight 进程清单、顶层窗口、find_hwnd 匹配、PrintWindow 抓帧
结果打印到控制台并写入安装根目录的 串流诊断结果.txt。
本脚本只读不改任何东西（不拉浏览器、不请求链接内容）。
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

# ---- 1e. 当前串流形态判定 ----
emit('')


def _read_json_file(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except Exception:
        return None


def _mask_link(url):
    """共享链接只展示 scheme://host/path，query 里的 token 一律脱敏。"""
    try:
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        if not parts.scheme or not parts.netloc:
            return '(不是合法链接: ' + url[:20].replace('\n', '') + '…)'
        return f'{parts.scheme}://{parts.netloc}{parts.path or "/"}?…(参数已脱敏)'
    except Exception:
        return '(链接解析失败)'


bs_cfg_path = WORKING / 'configs' / '浏览器串流(云玩加).json'
bs_cfg = _read_json_file(bs_cfg_path) or {}
bs_link_gui = str(bs_cfg.get('云玩加共享链接') or '').strip().strip('"')
bs_link_st = ''
_stealth_cfg = _read_json_file(WORKING / 'stealth.json') or {}
try:
    bs_link_st = str((_stealth_cfg.get('browser_stream') or {}).get('url') or '').strip().strip('"')
except Exception:
    pass
bs_link = bs_link_gui or bs_link_st
moon_cfg_path = WORKING / 'configs' / 'Moonlight Streaming.json'
moon_cfg_exists = moon_cfg_path.exists()

if bs_link:
    FORM = 'browser'
elif moon_cfg_exists:
    FORM = 'moonlight'
else:
    FORM = 'none'
emit('[1e] 当前串流形态判定: ' + {
    # 2026-12-20: 两套串流适配层(browser/moonlight)均默认停用，形态判定仅供诊断参考
    'browser': '浏览器串流(云玩加) —— 看下面 [B1]-[B5]',
    'moonlight': 'Moonlight 双机 —— 看下面 [2]-[5]',
    'none': '两种串流都没配置!',
}[FORM])
if FORM == 'browser':
    emit('    （以下 [2]-[5] 是 Moonlight 回退形态的诊断段，浏览器串流形态下仅供参考/回退排查）')

# ---- B1. 浏览器串流配置 ----
emit('')
emit('[B1] 浏览器串流(云玩加)配置:')
if FORM != 'browser':
    emit('    未配置共享链接（GUI 配置页"云玩加共享链接"或 stealth.json browser_stream.url 均为空）')
    if moon_cfg_exists:
        emit('    Moonlight Streaming 配置存在，按 Moonlight 形态诊断')
else:
    src = 'GUI 配置页 configs/浏览器串流(云玩加).json' if bs_link_gui else 'stealth.json（旧配置方式，建议迁移到 GUI 配置页）'
    emit(f'    链接来源: {src}')
    emit(f'    链接(脱敏): {_mask_link(bs_link)}')
    if bs_link.lower().startswith(('http://', 'https://')):
        from urllib.parse import urlsplit
        host = urlsplit(bs_link).netloc.split('@')[-1]
        emit(f'    主机: {host}')
    else:
        emit('    ⚠ 链接不是 http(s) 开头——云玩加共享链接应为 https://…，请重新复制')
    timeout = bs_cfg.get('页面加载超时(秒)', 120)
    emit(f'    页面加载超时: {timeout} 秒')
    if bs_link_gui and bs_cfg_path.exists():
        import datetime as _dt
        age_sec = max(0.0, _dt.datetime.now().timestamp() - bs_cfg_path.stat().st_mtime)
        hours, rem = divmod(age_sec, 3600)
        emit(f'    链接填入距今: {int(hours)} 小时 {int(rem // 60)} 分钟前（配置文件保存时间）')
        if age_sec > 3600:
            emit('    ⚠ 云玩加共享链接有效期最长 1 小时——这份链接多半已过期，'
                 '回主机重新生成一个再填，然后点"启动鸣潮"')

# ---- B2. 链接主机连通性 ----
emit('')
emit('[B2] 链接主机连通性(TCP 443, 只连不通内容, 不消耗链接):')
if not bs_link:
    emit('    (未配置链接, 跳过)')
elif not bs_link.lower().startswith(('http://', 'https://')):
    emit('    (链接非法, 跳过)')
else:
    try:
        import socket
        from urllib.parse import urlsplit
        netloc = urlsplit(bs_link).netloc.split('@')[-1]
        host_b2 = netloc
        port_b2 = 443
        if ':' in netloc:
            host_b2, _, port_s = netloc.rpartition(':')
            if host_b2.startswith('[') and host_b2.endswith(']'):
                host_b2 = host_b2[1:-1]
            if port_s.isdigit():
                port_b2 = int(port_s)
        sock = socket.create_connection((host_b2, port_b2), timeout=5)
        sock.close()
        emit(f'    {host_b2}:{port_b2} 可达 ✓')
    except Exception as e_b2:
        emit(f'    {host_b2}:{port_b2} 不可达: {type(e_b2).__name__}: {e_b2}')
        emit('    → 检查本机网络/代理；主机端云玩加服务是否在跑')

# ---- B3. 本项目拉起的浏览器进程 ----
emit('')
emit('[B3] 本项目拉起的浏览器进程(命令行带 cache+playwright 标记; 自己开的浏览器不算):')
try:
    import psutil  # noqa: F811 - [2] 段会复用同一导入
except ImportError:
    psutil = None
BS_BROWSER_NAMES = ('msedge.exe', 'chrome.exe', 'chromium.exe')
bs_procs = []
if psutil is None:
    emit('    psutil 不可用(异常)')
else:
    for p in psutil.process_iter(['name', 'cmdline']):
        try:
            name_b3 = (p.info.get('name') or '').lower()
            if name_b3 not in BS_BROWSER_NAMES:
                continue
            cmd_b3 = ' '.join(p.info.get('cmdline') or [])
            if 'playwright' not in cmd_b3 or 'cache' not in cmd_b3:
                continue
            bs_procs.append(p)
        except Exception:
            continue
    if not bs_procs:
        emit('    没有——串流浏览器未在运行（正常，启动鸣潮后才会有）')
    for p in bs_procs:
        try:
            exe_b3 = p.exe()
        except Exception as e_b3:
            exe_b3 = f'(exe 查询失败 {type(e_b3).__name__})'
        ver_b3 = '?'
        if isinstance(exe_b3, str) and exe_b3 and not exe_b3.startswith('('):
            try:
                import ctypes
                size_b3 = ctypes.windll.version.GetFileVersionInfoSizeW(exe_b3, None)
                if size_b3:
                    buf_b3 = ctypes.create_string_buffer(size_b3)
                    if ctypes.windll.version.GetFileVersionInfoW(exe_b3, 0, size_b3, buf_b3):
                        val = ctypes.c_void_p()
                        val_len = ctypes.c_uint()
                        if ctypes.windll.version.VerQueryValueW(buf_b3, '\\',
                                                               ctypes.byref(val), ctypes.byref(val_len)):
                            # 读 VS_FIXEDFILEINFO: dwFileVersionMS/LS 两字段拼四段版本号
                            import struct
                            ffi = ctypes.string_at(val.value, 16)
                            _sig, _reserved, ver_ms, ver_ls = struct.unpack('<IIII', ffi)
                            ver_b3 = f'{ver_ms >> 16}.{ver_ms & 0xFFFF}.{ver_ls >> 16}.{ver_ls & 0xFFFF}'
            except Exception:
                ver_b3 = '?'
        try:
            cwd_b3 = p.cwd()
        except Exception:
            cwd_b3 = '(cwd 查询失败)'
        try:
            import datetime as _dt
            started = _dt.datetime.fromtimestamp(p.create_time()).strftime('%H:%M:%S')
        except Exception:
            started = '?'
        emit(f'    pid={p.pid} {p.name()} 版本={ver_b3} 启动于={started}')
        emit(f'      exe={exe_b3}')
        emit(f'      工作目录={cwd_b3}')

# ---- B4. playwright 缓存目录 ----
emit('')
emit('[B4] playwright 浏览器缓存目录(cache/playwright):')
cache_hits = []
for cand in (WORKING / 'cache' / 'playwright', ROOT / 'cache' / 'playwright'):
    if cand.exists():
        cache_hits.append(cand)
if not cache_hits:
    emit('    不存在——串流浏览器从未在本机启动过, 或缓存被清理')
for cand in cache_hits:
    file_count = 0
    total = 0
    try:
        for f in cand.rglob('*'):
            if f.is_file():
                file_count += 1
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
    except Exception as e_b4:
        emit(f'    {cand}: 遍历失败 {type(e_b4).__name__}: {e_b4}')
        continue
    locks = [n for n in ('SingletonLock', 'SingletonCookie', 'SingletonSocket')
             if (cand / n).exists()]
    emit(f'    {cand}')
    emit(f'      文件数={file_count} 占用={total / 1024 / 1024:.1f} MB 锁文件={locks or "无"}')

# ---- B5. 串流浏览器窗口 vs 屏幕工作区 ----
emit('')
emit('[B5] 串流浏览器窗口边界 vs 屏幕工作区(.57 起分辨率超屏会自动等比缩小):')
try:
    import win32gui  # noqa: F811 - [3] 段会复用同一导入
except ImportError:
    win32gui = None
bs_pids = set()
for p in bs_procs:
    try:
        bs_pids.add(p.pid)
    except Exception:
        pass
bs_windows = []
if win32gui and bs_pids:
    def _bs_win_cb(hwnd, _extra):
        try:
            import win32process
            _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid in bs_pids:
                t = win32gui.GetWindowText(hwnd)
                c = win32gui.GetClassName(hwnd)
                vis = bool(win32gui.IsWindowVisible(hwnd))
                try:
                    l, tp, r, btm = win32gui.GetWindowRect(hwnd)
                except Exception:
                    l = tp = r = btm = 0
                bs_windows.append((hwnd, t, c, vis, l, tp, r, btm))
        except Exception:
            pass
        return True
    win32gui.EnumWindows(_bs_win_cb, None)
if not bs_windows:
    emit('    没有串流浏览器窗口（未启动或已退出——正常态）')
else:
    try:
        from stealthfw.browser_stream import _bs_clamp_resolution
        res_cfg = None
        try:
            res_cfg = app_config.config.get('browser', {}).get('resolution')
        except Exception:
            pass
        if isinstance(res_cfg, (list, tuple)) and len(res_cfg) == 2:
            clamped, workarea = _bs_clamp_resolution(tuple(res_cfg))
            emit(f'    配置分辨率={res_cfg[0]}x{res_cfg[1]} → '
                 + (f'超出工作区 {workarea[0]}x{workarea[1]}, 启动时自动缩到 {clamped[0]}x{clamped[1]}'
                    if workarea else f'未超工作区 {workarea}, 原样使用'))
        else:
            emit('    (读不到当前 browser.resolution 配置)')
    except Exception as e_b5:
        emit(f'    分辨率自适应预判失败: {type(e_b5).__name__}: {e_b5}')
    for hwnd, t, c, vis, l, tp, r, btm in bs_windows:
        w, h = r - l, btm - tp
        emit(f'    hwnd={hwnd} 标题={t!r} 类名={c!r} 可见={vis} 边界={w}x{h} @({l},{tp})')
    if not any(vis for _hwnd, _t, _c, vis, *_rest in bs_windows):
        emit('    ⚠ 所有串流浏览器窗口都不可见——窗口可能被最小化或已自毁(.56 前版本的老毛病, 请升级)')
    else:
        try:
            import ctypes as _ct
            class _RECT(_ct.Structure):
                _fields_ = [('left', _ct.c_long), ('top', _ct.c_long),
                            ('right', _ct.c_long), ('bottom', _ct.c_long)]
            rect = _RECT()
            if _ct.windll.user32.SystemParametersInfoW(0x0030, 0, _ct.byref(rect), 0):
                wa_w, wa_h = rect.right - rect.left, rect.bottom - rect.top
                over = [(hwnd, w, h) for hwnd, _t, _c, vis, _l, _tp, w, h in bs_windows
                        if vis and (w > wa_w + 8 or h > wa_h + 8)]
                if over:
                    emit(f'    ⚠ 有可见窗口超出屏幕工作区 {wa_w}x{wa_h}（句柄 {", ".join(str(o[0]) for o in over)}）——'
                         '请确认已升级到 .57 及以上(会自动等比缩小)')
                else:
                    emit(f'    可见窗口均未超出屏幕工作区 {wa_w}x{wa_h} ✓')
        except Exception:
            pass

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
if FORM == 'browser':
    emit('诊断结束（浏览器串流形态）。请把 串流诊断结果.txt 完整发给维护者；'
         '若启动报错，把 okwwgb 控制台/日志一起发。')
else:
    emit('诊断结束。请把 串流诊断结果.txt 和 串流抓帧.png 两个文件完整发给维护者。')
write_result_file()
