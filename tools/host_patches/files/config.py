import os
import re
from pathlib import Path

from ok import Box, ConfigOption, Icon
from ok.util.GlobalConfig import create_basic_options
from src.game_launcher import get_game_launch_arguments
from src.task.process_feature import process_feature
from src.task.redeem_codes import codes_active
from src.task.task_icons import task_icon

version = "v4.0.7.00"


def _find_most_recently_run_pc_exe():
    try:
        import codecs
        import struct
        import winreg
    except ImportError:
        return None

    user_assist_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\UserAssist"
    candidates = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, user_assist_key) as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                guid = winreg.EnumKey(root, index)
                try:
                    with winreg.OpenKey(root, fr"{guid}\Count") as count_key:
                        for value_index in range(winreg.QueryInfoKey(count_key)[1]):
                            encoded_path, data, _ = winreg.EnumValue(count_key, value_index)
                            path = os.path.expandvars(codecs.decode(encoded_path, "rot_13"))
                            if not path.casefold().endswith(r"\wuthering waves.exe"):
                                continue
                            if not Path(path).is_file():
                                continue
                            last_run = struct.unpack_from("<Q", data, 60)[0] if len(data) >= 68 else 0
                            candidates.append((last_run, path))
                except OSError:
                    continue
    except OSError:
        return None

    return max(candidates, default=(0, None))[1]


def _find_pc_exe_from_registry():
    try:
        import winreg
    except ImportError:
        return None

    uninstall_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    registry_views = (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY)

    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in registry_views:
            try:
                with winreg.OpenKey(root, uninstall_key, 0, winreg.KEY_READ | view) as key:
                    subkey_count = winreg.QueryInfoKey(key)[0]
                    for index in range(subkey_count):
                        try:
                            subkey_name = winreg.EnumKey(key, index)
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                display_name = _read_registry_value(subkey, "DisplayName", winreg)
                                if not _is_wuthering_waves_registry_entry(subkey_name, display_name):
                                    continue
                                for value_name in (
                                        "InstallPath", "InstallLocation", "LauncherPath",
                                        "DisplayIcon", "UninstallString"):
                                    registered_path = _read_registry_value(subkey, value_name, winreg)
                                    if game_exe := _find_pc_exe_near_registered_path(registered_path):
                                        return game_exe
                        except OSError:
                            continue
            except OSError:
                continue
    return None


def _read_registry_value(key, name, winreg):
    try:
        return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return ""


def _is_wuthering_waves_registry_entry(subkey_name, display_name):
    names = f"{subkey_name} {display_name}".casefold()
    return "wuthering waves" in names or "鸣潮" in names or "鳴潮" in names


def _find_pc_exe_near_registered_path(registered_path):
    if not registered_path:
        return None

    path_text = os.path.expandvars(registered_path.strip().strip('"'))
    exe_end = path_text.casefold().find(".exe")
    if exe_end >= 0:
        path_text = path_text[:exe_end + 4]

    registered = Path(path_text)
    install_folder = registered.parent if registered.suffix.casefold() == ".exe" else registered
    candidates = (
        install_folder / "Wuthering Waves.exe",
        install_folder / "Wuthering Waves Game" / "Wuthering Waves.exe",
        install_folder.parent / "Wuthering Waves Game" / "Wuthering Waves.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def calculate_pc_exe_path(running_path):
    if running_path is None:
        return _find_most_recently_run_pc_exe() or _find_pc_exe_from_registry()
    game_exe_folder = Path(running_path).parents[3]
    return str(game_exe_folder / "Wuthering Waves.exe")


# ---------------- Moonlight 串流模式 ----------------
# 形态: 主机(物理机)跑鸣潮+Sunshine, 本机(如 Windows 虚拟机)跑 okwwgb+Moonlight。
# 串流模式下"游戏窗口"= Moonlight 串流窗口: 截图走 WGC/BitBlt, 交互走 Pynput
# (前台输入经 Moonlight 传给主机, PostMessage 到 Moonlight 窗口到不了游戏)。
# 全部在应用层实现, 不改 ok/ 框架文件。日常用法: 不开开关, 直接在"游戏窗口"下拉
# 点 Moonlight 项——截图目标与输入方式即时切换, 无需重启。开关只保留给"启动就进串流"
# 的旧用法(config 导入期读一次)。

# Moonlight 客户端进程名两种形态: 安装版 moonlight-qt.exe / 便携版 Moonlight.exe
# (MoonlightPortable-x64 解压即用, 维护者 VM 实测形态)
MOONLIGHT_EXE = 'moonlight-qt.exe'
MOONLIGHT_EXES = ('moonlight-qt.exe', 'Moonlight.exe')
MOONLIGHT_CONFIG_NAME = 'Moonlight Streaming'
MOONLIGHT_DEFAULTS = {
    '启用 Moonlight 串流模式': False,
    'Moonlight 程序路径': '',
    'Sunshine 主机地址': '',
    '串流应用名': 'Desktop',
    '串流命令行参数': '--1080 --display-mode borderless',
}


def _moonlight_json_path():
    return Path(__file__).resolve().parent / 'configs' / f'{MOONLIGHT_CONFIG_NAME}.json'


def _moonlight_config():
    import json
    data = dict(MOONLIGHT_DEFAULTS)
    try:
        raw = json.loads(_moonlight_json_path().read_text(encoding='utf-8-sig'))
        if isinstance(raw, dict):
            for key, value in raw.items():
                if key in data and value is not None:
                    data[key] = value
    except (OSError, ValueError):
        pass
    return data


def _find_moonlight_exe(user_path=''):
    import shutil
    if user_path:
        path = os.path.expandvars(str(user_path).strip().strip('"'))
        if path.casefold().endswith('.exe') and Path(path).is_file():
            return path
    # 1) 已在运行 → 直接取进程 exe 路径(便携版装在哪都有效, 最可靠)
    try:
        import psutil
        for proc in psutil.process_iter(['name', 'exe']):
            name = (proc.info.get('name') or '').casefold()
            # 维护者 2026-12-18 换社区版 Moonlight V+ 后按名字含 moonlight 认,
            # 不再只匹配 moonlight-qt.exe/Moonlight.exe 两个写死的名字。
            if 'moonlight' in name or name in tuple(e.casefold() for e in MOONLIGHT_EXES):
                exe = proc.info.get('exe')
                if exe and Path(exe).is_file():
                    return exe
    except Exception:
        pass
    # 2) PATH
    for exe_name in MOONLIGHT_EXES:
        found = shutil.which(exe_name)
        if found:
            return found
    # 3) 常见安装目录(安装版)
    env_candidates = (
        Path(os.environ.get('ProgramFiles', r'C:\Program Files')),
        Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')),
        Path(os.environ.get('LOCALAPPDATA', '')),
    )
    for base in env_candidates:
        if not str(base):
            continue
        for exe_name in MOONLIGHT_EXES:
            candidate = base / 'Moonlight Game Streaming Project' / exe_name
            if candidate.is_file():
                return str(candidate)
    # 4) 便携版常见位置: Desktop/Downloads 等目录下 Moonlight*.exe 或 Moonlight* 目录内
    portable_bases = (
        Path(os.environ.get('USERPROFILE', '')) / 'Desktop',
        Path(os.environ.get('USERPROFILE', '')) / 'Downloads',
        Path(os.environ.get('USERPROFILE', '')),
    )
    for base in portable_bases:
        if not str(base) or not base.is_dir():
            continue
        try:
            for child in base.iterdir():
                name = child.name.casefold()
                if child.is_file() and name.startswith('moonlight') and name.endswith('.exe'):
                    return str(child)
                if child.is_dir() and 'moonlight' in name:
                    for sub in child.iterdir():
                        sname = sub.name.casefold()
                        if sub.is_file() and sname.startswith('moonlight') and sname.endswith('.exe'):
                            return str(sub)
        except OSError:
            continue
    try:
        import winreg
    except ImportError:
        return None
    uninstall_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(root, uninstall_key, 0, winreg.KEY_READ | view) as key:
                    for index in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            with winreg.OpenKey(key, winreg.EnumKey(key, index)) as subkey:
                                display = _read_registry_value(subkey, "DisplayName", winreg)
                                if 'moonlight' not in display.casefold():
                                    continue
                                for value_name in ("InstallLocation", "InstallPath", "DisplayIcon", "UninstallString"):
                                    text = os.path.expandvars(
                                        _read_registry_value(subkey, value_name, winreg).strip().strip('"'))
                                    if not text:
                                        continue
                                    folder = Path(text)
                                    if folder.suffix.casefold() == '.exe':
                                        folder = folder.parent
                                    for candidate in tuple(
                                        folder / exe for exe in MOONLIGHT_EXES
                                    ) + tuple(folder.parent / exe for exe in MOONLIGHT_EXES):
                                        if candidate.is_file():
                                            return str(candidate)
                        except OSError:
                            continue
            except OSError:
                continue
    return None


def calculate_moonlight_exe_path(running_path):
    return _find_moonlight_exe(_moonlight_config().get('Moonlight 程序路径'))


def get_moonlight_launch_arguments():
    cfg = _moonlight_config()
    host = str(cfg.get('Sunshine 主机地址') or '').strip()
    if not host:
        return ''
    app = str(cfg.get('串流应用名') or 'Desktop').strip() or 'Desktop'
    extra = str(cfg.get('串流命令行参数') or '').strip()
    return f'stream "{host}" "{app}"' + (f' {extra}' if extra else '')


moonlight_config_option = ConfigOption(MOONLIGHT_CONFIG_NAME, MOONLIGHT_DEFAULTS,
                                       description='【未完善·默认停用（2026-12-19）】Moonlight 适配未跑通，代码保留等人开发。'
                                                   '失败主因：①输入必须占用真实前台（Pynput 真实键鼠，自动化期间和人抢键鼠，无法并行）；'
                                                   '②虚拟机内抓帧/识别链路问题多（WGC Win10 门槛强开未真机验证、串流窗最小化/遮挡识别坑）。'
                                                   '后来转向的"浏览器串流(云玩加)"方案也已停用（2026-12-20，同本页保留模式）。详细复盘见 docs/moonlight-streaming.md 末尾。'
                                                   '本页各开关当前均不生效。',
                                       config_description={
                                           '启用 Moonlight 串流模式': '【当前无效】Moonlight 适配层已默认停用（未完善），此开关暂不起作用，保留备日后开发',
                                           'Moonlight 程序路径': '【当前无效】moonlight-qt.exe 完整路径；留空自动查找(PATH/常见安装目录/注册表)',
                                           'Sunshine 主机地址': '【当前无效】运行 Sunshine 的主机 IP，例如 192.168.1.100',
                                           '串流应用名': '【当前无效】Sunshine 里配置的应用名(在主机 Sunshine Web 页查看)，默认 Desktop 整个桌面',
                                           '串流命令行参数': '【当前无效】传给 moonlight stream 的额外参数，如分辨率/显示模式',
                                       }, show_at_tab=True)


# ---- 浏览器串流(云玩加) 配置页：给普通用户在界面里填链接，不用手改 stealth.json ----
BROWSER_STREAM_CONFIG_NAME = '浏览器串流(云玩加)'
BROWSER_STREAM_DEFAULTS = {
    '云玩加共享链接': '',
    '页面加载超时(秒)': 120,
}


def _browser_stream_json_path():
    return Path(__file__).resolve().parent / 'configs' / f'{BROWSER_STREAM_CONFIG_NAME}.json'


def _browser_stream_config():
    import json
    data = dict(BROWSER_STREAM_DEFAULTS)
    try:
        raw = json.loads(_browser_stream_json_path().read_text(encoding='utf-8-sig'))
        if isinstance(raw, dict):
            for key, value in raw.items():
                if key in data and value is not None:
                    data[key] = value
    except (OSError, ValueError):
        pass
    return data


browser_stream_config_option = ConfigOption(BROWSER_STREAM_CONFIG_NAME, BROWSER_STREAM_DEFAULTS,
                                            description='【已停用（2026-12-20）】浏览器串流（云玩加）适配层默认停用，代码保留待未来维护（同 Moonlight 模式）。技术验证此前已全部通过（CDP 截屏/键鼠/转视角实测 OK，详见 docs/browser-streaming.md），停用原因是方案方向调整。本页各字段当前均不生效。原说明：主机跑鸣潮 + 云玩加（虚拟显示器铺满游戏），'
                                                        '本机经浏览器收流。使用步骤：①主机云玩加里生成共享链接（控制权限选"协作控制"，'
                                                        '分享持续时间选"无限制"；注意链接有效期最长只有 1 小时，生成后尽快填入启动，'
                                                        '过期了回主机重新生成一个再填即可）；'
                                                        '②把链接填到本页"云玩加共享链接"；③在主界面右上角"游戏窗口"下拉选"浏览器串流(云玩加)"，'
                                                        '点"启动鸣潮"即可——软件自动打开浏览器接管串流页。截图走 WebRTC 页面视频帧、'
                                                        '键鼠走 CDP 合成事件，都不需要窗口在前台，本机挂机期间照常使用。',
                                            config_description={
                                                '云玩加共享链接': '【当前无效】云玩加生成的共享链接，形如 https://...；控制权限选"协作控制"或"直接控制"'
                                                                 '（"仅观看"无法控制主机），分享持续时间选"无限制"；注意链接有效期'
                                                                 '最长只有 1 小时——生成后尽快填入并启动，链接过期（如软件重启需重连）'
                                                                 '回主机重新生成再填一次。留空 = 未配置，'
                                                                 '选中"浏览器串流(云玩加)"点"启动鸣潮"会有提示',
                                                '页面加载超时(秒)': '【当前无效】等待串流页面加载完成的最长秒数，网络慢就调大，默认 120',
                                            }, show_at_tab=True)


def blur_area(width, height):
    blur_width = int(0.12 * width)
    blur_height = int(0.024 * height)
    return Box(width * 0.879, height * 0.976, blur_width * 0.973, blur_height * 0.994)


basic_config_option = create_basic_options(enable_blur=True)

key_config_option = ConfigOption('Game Hotkey', {
    'Echo Key': 'q',
    'Liberation Key': 'r',
    'Resonance Key': 'e',
    'Tool Key': 't',
    'Jump Key': 'space',
    'Dodge Key': 'lshift',
    'Wheel Key': 'tab',
    'Guidebook Key': 'f2',
    'Bag Key': 'b',
}, description='In Game Hotkey for Skills', config_description={
    'Bag Key': 'In-game hotkey used to open the Bag.',
}, show_at_tab=True, icon=Icon.GAME)

char_config_option = ConfigOption('Character Config', {
    'Iuno C6': False,
    'Roccia C6': False,
    'Chisa DPS': False,
    'Suoming DPS': False,
}, description='Character Config', show_at_tab=True, icon=Icon.PEOPLE)

monthly_card_config_option = ConfigOption('Monthly Card Config', {
    'Check Monthly Card': True,
    'Monthly Card Time': 4
}, description='Turn on to avoid interruption by monthly card when executing tasks', config_description={
    'Check Monthly Card': 'Check for monthly card to avoid interruption of tasks',
    'Monthly Card Time': 'Your computer\'s local time when the monthly card will popup, hour in (1-24)'
})

cloud_config_option = ConfigOption('Cloud Game', {
    'Enable Cloud Game': True,
    'Compat Mode': False,
    'Screen Resolution': '1920x1080',
    'Hide System Cursor': True,
    'Middle Click Without Moving': True,
    'Mouse Lock Mode': 'Fake Lock (legacy)',
}, config_type={
    'Screen Resolution': {
        'type': 'drop_down',
        'options': ['1920x1080', '1600x900', '1280x720'],
    },
    'Mouse Lock Mode': {
        'type': 'drop_down',
        'options': ['Real Pointer Lock', 'Absolute Coordinates', 'Fake Lock (legacy)'],
    },
}, config_description={
    'Enable Cloud Game': 'Turn off to remove the browser from the device list. Restart OK-WW to apply.',
    'Compat Mode': 'Limit cloud ESC presses to 5 per 10 seconds and 3 per 15 seconds while returning to the main screen.',
    'Screen Resolution': 'Browser viewport size. Restart OK-WW to apply.',
    'Hide System Cursor': 'Hide the pointer over the cloud game until you switch devices or disable this option.',
    'Middle Click Without Moving': 'Keep the pointer in place when centering the camera in cloud games.',
    'Mouse Lock Mode': 'How the cloud game page is allowed to lock the mouse. Fake Lock (legacy) is the default and keeps the previous behaviour. Real Pointer Lock: let the page lock it, so the platform hides its in-game pointer and camera input is exact; the window must stay in the foreground. Absolute Coordinates: refuse the lock, the pointer always follows the page coordinates and the in-game pointer stays visible.',
})

config = {
    'debug': False,  # Optional, default: False
    'custom_tasks': True,
    "gui": {
        "type": "qt",
    },
    'task_category_icons': {
        'all': task_icon('category-all'),
        'onetime': task_icon('category-onetime'),
        'trigger': task_icon('category-trigger'),
    },
    'task_category_colors': {
        'all': {'light': '#526174', 'dark': '#B5BECF'},
        'onetime': {'light': '#087C70', 'dark': '#72D9CC'},
        'trigger': {'light': '#AC3652', 'dark': '#F09AA8'},
        'group:Daily Activities': {'light': '#2668AA', 'dark': '#8ABCF0'},
        'group:Echo Management': {'light': '#8C651A', 'dark': '#E8C27C'},
        'group:Multi-account': {'light': '#7650A5', 'dark': '#C2A3EA'},
    },
    'config_folder': 'configs',
    'blur_area': blur_area,
    'gui_icon': 'icons/icon.png',
    'global_configs': [basic_config_option, key_config_option, char_config_option, monthly_card_config_option,
                       cloud_config_option, moonlight_config_option, browser_stream_config_option],
    'ocr': {
        'lib': 'onnxocr',
        'auto_simplify': True,
        'params': {
            'use_openvino': True,
            'use_npu': True,
        }
    },
    'plugin': True,
    'my_app': ['src.globals', 'Globals'],
    'start_timeout': 120,  # default 60
    'wait_until_settle_time': 0,
    # required if using feature detection
    'template_matching': {
        'template_folder': os.path.join('assets', 'templates'),
        'default_horizontal_variance': 0.002,
        'default_vertical_variance': 0.002,
        'default_threshold': 0.8,
        'feature_processor': process_feature,
        'vcenter_features': ['monthly_card', 'skip_dialog_check'],
        'hcenter_features': ['monthly_card', 'suisui_forte3', 'message_dialog', 'claim_stamina_sign',
                             'skip_dialog_check', 'skip_quest_confirm', 'skip_quest_confirm_new',
                             'login_close', 'garden_confirm', 'garden_continue_game',
                             'garden_unpause', 'garden_get_gold', 'garden_get_purple', 'garden_get_skip',
                             'garden_not_interested_confirm', 'garden_not_interested', 'a_garden_back',
                             'garden_get_confirm_gray', 'the_garden_max', 'garden_shop_close', 'garden_new_stage',
                             'a_garden_restart', 'suisui_forte2', 'e_forte', 'f_break_full']
    },
    'windows': (  # required  when supporting windows game
        {  # Moonlight 串流模式: 窗口=moonlight 客户端(安装版/便携版)的串流窗, 启动=stream 命令行
            'calculate_pc_exe_path': calculate_moonlight_exe_path,
            'launch_arguments': get_moonlight_launch_arguments,
            'exe': list(MOONLIGHT_EXES),
            'interaction': ['Pynput'],  # PostMessage 到串流窗口传不到主机游戏, 只能前台真实输入
            'capture_method': ['WGC', 'BitBlt_RenderFull'],  # 串流画面是硬件解码渲染, WGC 优先
            'check_hdr': False,
            'force_no_hdr': False,
            'check_auto_hdr': False,
            'check_night_light': False,
        } if _moonlight_config().get('启用 Moonlight 串流模式') else {
            'top_hwnd_class': [re.compile('CAgreementDlg'), re.compile('CLoginDlg_P_'),
                               'CefBrowserWindow', 'Chrome_RenderWidgetHostHWND', '#32770',
                               re.compile('CNativeLoginDlg'), 'Static', 'ComboBox', 'ComboLBox', 'Button'
                               ],
            'calculate_pc_exe_path': calculate_pc_exe_path,
            'launch_arguments': get_game_launch_arguments,
            'exe': 'Client-Win64-Shipping.exe',
            'hwnd_class': 'UnrealWindow',
            'interaction': ['PostMessage', 'Pynput'],
            'capture_method': ['WGC', 'WGC_HDR','BitBlt_RenderFull'],  # Windows版本支持的话, 优先使用WGC, 否则使用BitBlt_Full
            'check_hdr': False,
            'force_no_hdr': False,
            'check_auto_hdr': True,
            'check_night_light': True,
            'force_no_night_light': False,
        }
    ),
    # Optional: run the PC game in a Windows child session so tasks never move the
    # user's own mouse or keyboard. Uses the 'windows' settings above to find the game.
    'child_session': {
        'resolution': (1920, 1080),
        'nick': 'Wuthering Waves (Child Session)',
    },
    'browser': {
        'url': 'https://mc.kurogames.com/cloud/#/',
        'resolution': (1920, 1080),
        # Chrome first: Edge ships with every Windows install, so listing it first would never pick
        # the Chrome a user installed on purpose. Edge stays as the fallback.
        'channels': ['chrome', 'msedge', 'chromium'],
        'capture': 'webrtc',
        # Keep SDR video in the compositor; direct video overlays clip WGC colors on HDR displays.
        'args': ['--webrtc-ip-handling-policy=default', '--force-color-profile=srgb',
                 '--disable-direct-composition'],
        'nick': '云游戏(Win10/11 可用，需安装Chrome或Edge)',
    },
    'window_size': {
        'width': 1200,
        'height': 800,
        'min_width': 1200,
        'min_height': 800,
    },
    'supported_resolution': {
        'ratio': '16:9',
        'resize_to': [(3840, 2160), (2560, 1440), (1920, 1080), (1600, 900), (1280, 720)],
        'min_size': (1280, 720)
    },
    'links': {
        'default': {
            'github': 'https://github.com/Moore-king/OKWW-GB',
            'qq_group': 'https://qm.qq.com/q/k7bwyq5zpe',
            'faq': 'https://ok-script.com/ok-ww/'
        },
        'zh_CN': {
            'github': 'https://github.com/Moore-king/OKWW-GB',
            'qq_group': 'https://qm.qq.com/q/k7bwyq5zpe',
            'faq': 'https://ok-script.com/ok-ww',
        },
    },
    'about': """
    <p style="color:red;">
    <strong>本软件是免费开源的。</strong> 如果你被收费，请立即退款。
    </p>
    <p style="color:red;">
        <strong>本软件仅供个人使用，用于学习Python编程、计算机视觉、UI自动化等。</strong> 请勿将其用于任何营利性或商业用途。
    </p>
    <p style="color:red;">
        <strong>使用本软件可能会导致账号被封。</strong> 请在了解风险后再使用。
    </p>
""",
    'screenshots_folder': "screenshots",
    'gui_title': 'OK-WW',  # Optional
    'game_name': 'Wuthering Waves',
    # 'coco_feature_folder': get_path(__file__, 'assets/coco_feature'),  # required if using feature detection
    'log_file': 'logs/ok-ww.log',  # Optional, auto rotating every day
    'error_log_file': 'logs/ok-ww_error.log',
    'launcher_log_file': 'logs/launcher.log',
    'launcher_error_log_file': 'logs/launcher_error.log',
    'version': version,
    'onetime_tasks': [  # tasks to execute
        ["src.task.DailyTask", "DailyTask"],
        ["src.task.MainQuestTask", "MainQuestTask"],
        # Listed only until the hard-coded codes expire.
        *([["src.task.RedeemCodeTask", "RedeemCodeTask"]] if codes_active() else []),
        ["src.task.GalGameTask", "GalGameTask"],
        ["src.task.FarmEchoTask", "FarmEchoTask"],
        ["src.task.NightmareNestTask", "NightmareNestTask"],
        ["src.task.TacetTask", "TacetTask"],
        ["src.task.ForgeryTask", "ForgeryTask"],
        ["src.task.SimulationTask", "SimulationTask"],
        ["src.task.CultivationTask", "CultivationTask"],
        ["src.task.MultiAccountDailyTask", "MultiAccountDailyTask"],
        ["src.task.MultiAccountConfigTask", "MultiAccountConfigTask"],
        ["src.task.MergeEchoTask", "MergeEchoTask"],
        ["src.task.EnhanceEchoTask", "EnhanceEchoTask"],
        ["src.task.ChangeEchoTask", "ChangeEchoTask"],
        ["src.task.GardenTask", "GardenTask"],
        # ["src.task.DiagnosisTask", "DiagnosisTask"],
    ], 'trigger_tasks': [
        ["src.task.AutoCombatTask", "AutoCombatTask"],
        ["src.task.AutoPickTask", "AutoPickTask"],
        ["src.task.AutoLoginTask", "AutoLoginTask"],
        ["src.task.SkipDialogTask", "AutoDialogTask"],
        ["src.task.FastTravelTask", "FastTravelTask"],
        ["src.task.MouseResetTask", "MouseResetTask"],
        ["src.task.SquareUpTask", "SquareUpTask"],
    ], 'scene': ["src.scene.WWScene", "WWScene"],
    'update_pyappify': {
        'to_version': '1.2.3',
        'zip_url': 'https://github.com/ok-oldking/ok-wuthering-waves/releases/download/v3.5.30/ok-ww-win32.zip',
        'sha256': '447207edbfb6944beb994347048e155df99775eb18c87dcae54dda125071c94a',
    }

}
