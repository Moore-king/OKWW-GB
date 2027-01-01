# Derived from ok-oldking/ok-wuthering-waves; see NOTICE.md and LICENSE.txt.
# Modified 2026-11-04: standalone plugin page and GitHub raw data sources.
import difflib
import importlib.util
from functools import cmp_to_key
import json
import re
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

import concurrent.futures
import threading

from PySide6.QtCore import QCollator, QLocale, QPointF, QRect, Qt, QSize, QUrl, Signal, QTimer
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QFontMetrics, QFontMetricsF, QIcon, QPainter, QPalette, QPixmap,
    QTextCursor, QTextFormat, QTextLayout,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QScrollArea, QSplitter, QStyle,
    QStyledItemDelegate, QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)
from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.dialogs import Dialog
from ok.ui.qt.kit.feedback import show_toast
from ok.ui.qt.kit.icons import icon
from ok.ui.qt.kit.inputs import ComboBox
from ok.ui.qt.kit.theme import theme

from ok import Logger, og
from ok.ui.qt.tasks.EditTaskTab import CodeEditor
from ok.ui.qt.tasks.PythonHighlighter import PythonHighlighter
from ok.ui.qt.widget.CustomTab import CustomTab

# >>> ok-workshop compatibility (kept by the self-update merge)
def _load_workshop_local_module(name):
    """Execute a module that ships next to this page (see LOCAL_PATCH.md)."""
    module_path = Path(__file__).with_name(name + '.py')
    spec = importlib.util.spec_from_file_location('ok_team_workshop_' + name.lower(), module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    TEAM_CODE_COMPAT = _load_workshop_local_module('TeamCodeCompat')
    # OKWW-GB v4.0.1.13+ / ok_coco_battle v3.0.0：战斗统一由 coco 引擎执行，
    # 不再把导入队伍代码注入宿主 ok-ww 任务（ok-ww 角色与 coco 队伍宏接口不兼容）。
    # 工坊只保留 loader/helper（页面读写/校验/切换状态用），宿主任务只跑内置角色。
    TEAM_CODE_COMPAT_STATUS = TEAM_CODE_COMPAT.install(hooks=False)
except Exception as compat_error:  # a compatibility problem must never hide the page
    TEAM_CODE_COMPAT = None
    TEAM_CODE_COMPAT_STATUS = None
    Logger.get_logger(__name__).error('team code compatibility install failed', compat_error)
# <<< ok-workshop compatibility
try:
    WORKSHOP_NET = _load_workshop_local_module('WorkshopNet')
except Exception as net_error:  # 网络加速层不可用也不该让页面打不开
    WORKSHOP_NET = None
    Logger.get_logger(__name__).error('workshop network helper load failed', net_error)
try:
    TEAM_CODE_PRECHECK = _load_workshop_local_module('TeamCodePrecheck')
except Exception as precheck_error:  # 预检辅助模块不可用也不能让工坊页打不开
    TEAM_CODE_PRECHECK = None
    Logger.get_logger(__name__).error('team code precheck helper load failed', precheck_error)

from src.char.CharFactory import apply_team_char_classes, char_dict
from src.char.CustomCharLoader import (
    TEAM_CODE_MODE_BUILTIN, TEAM_CODE_MODE_IMPORT, TEAM_CODE_STATE_NONE,
    changed_import_members, create_custom_team, delete_custom_team, drifted_team_members,
    export_custom_team, get_custom_team_folder, get_english_char_name,
    import_custom_team, inspect_team_archive, list_custom_teams, normalize_custom_teams,
    normalize_team, read_builtin_char_code, read_team_char_code, read_team_manifest,
    save_team_code_as_import, switch_all_teams_code_mode, switch_team_code_mode, team_code_state,
)
# coco-ww v4.0.18 队伍数据模型（v1.4.0）：定位/场景/号位 details + 同一队多份代码的存档库
from src.char.TeamDetails import (
    DETAILS_KEY, ROVER, ROVER_FORMS, ROVER_FORM_ZH, SCENES, SCENE_TEXT, SCENE_ZH, STYLES, STYLE_TEXT, STYLE_ZH,
    WEAPON_ANY, WEAPON_OTHER,
    WEAPON_SIGNATURE, DetailsError, card_html, clean_details as clean_team_details, code_style,
    compose_description, guess_rover_form, has_signature, read_details,
    rover_form_element,
)
from src.char.TeamVariants import (
    activate_variant, delete_variant, forget_active, import_archive_as_active, list_variants,
)

BASE_CHAR_URL = "https://raw.githubusercontent.com/ok-oldking/ok-wuthering-waves/refs/heads/master/src/char/BaseChar.py"
# The original ok-oldking/ok-ww-char-code repository and its CDN were taken down.
# These public snapshots are used in order, and the first one that answers wins.
UPLOAD_TEAM_URL = "https://github.com/yamadafz/ok-ww-char-code"
WORKSHOP_INDEX_URLS = (
    # 主源：coco-ww 官方工坊仓库，GitHub Actions 随 PR 自动重建（持续更新、队伍最活跃）
    "https://raw.githubusercontent.com/wk321425/coco-ww-char-code/main/teams.json",
    # 备源：旧 ok-ww 配队仓库的社区快照（有 4 个队伍 / 10 份代码是 coco 仓库没有的）
    "https://raw.githubusercontent.com/derek3411888/ok-ww-char-code/main/teams.json",
    "https://raw.githubusercontent.com/yamadafz/ok-ww-char-code/main/teams.json",
)
WORKSHOP_TEAM_URLS = tuple(
    url.replace("/teams.json", "/teams/{slug}.json") for url in WORKSHOP_INDEX_URLS)
WORKSHOP_TEAMS_ALL_URL = WORKSHOP_INDEX_URLS[0]
WORKSHOP_TEAM_URL = WORKSHOP_TEAM_URLS[0]
WORKSHOP_ARCHIVE_HOSTS = {
    "cfokwwchar.ok-script.com", "raw.githubusercontent.com",
    "ghfast.top", "gh-proxy.com", "cdn.jsdelivr.net",
}
WORKSHOP_USER_AGENT = "ok-wuthering-waves"
logger = Logger.get_logger(__name__)

# The team list marks each team with a haloed dot, and both switch buttons wear the
# color of the state they switch to, so the buttons double as the legend for the
# dots. Switching always moves a whole team, so a team is blue exactly when its
# members run imported code; a never imported team runs built in code and looks alike.
TEAM_CODE_STATE_COLORS = {
    # state: (light theme, dark theme)
    TEAM_CODE_MODE_IMPORT: ("#0F6CBD", "#479EF5"),
    TEAM_CODE_MODE_BUILTIN: ("#D13438", "#F1707B"),
}
STATE_DOT_SIZE = 14
STATE_DOT_CORE_SIZE = 8
STATE_DOT_HALO_ALPHA = 60
TEAM_CODE_STATE_ROLE = Qt.UserRole + 1
TEAM_ORDER_ROLE = Qt.UserRole + 2  # 三个类名, 主C在最前
TEAM_NAMES_ROLE = Qt.UserRole + 3  # 和上面一一对应的界面语言名字
TEAM_GROUP_START_ROLE = Qt.UserRole + 4  # 这一行换了主C, 上面画一条分隔线
TEAM_SEARCH_ROLE = Qt.UserRole + 5  # 附加搜索词（定位/场景）, 和角色名分开记

# 队伍列表一行的尺寸: 圆点 | 主C头像(大一号) 队友头像 x2 | 主C名 / 队友名
TEAM_ROW_HEIGHT = 44
TEAM_DIVIDER_HEIGHT = 9
TEAM_MAIN_HEAD_SIZE = 38
TEAM_MATE_HEAD_SIZE = 32
TEAM_HEAD_GAP = 3
WORKSHOP_HEAD_SIZE = 22
HEAD_FOLDER = Path("assets") / "char_heads"
_HEAD_PIXMAP_CACHE = {}
_STRIP_PIXMAP_CACHE = {}


def _state_colors(state):
    return TEAM_CODE_STATE_COLORS[TEAM_CODE_MODE_IMPORT if state == TEAM_CODE_MODE_IMPORT else TEAM_CODE_MODE_BUILTIN]


def team_state_color(state):
    """Return the color of `state` in the current theme."""
    light, dark = _state_colors(state)
    return QColor(dark if theme.is_dark() else light)


def _screen_ratio(widget=None):
    """屏幕缩放倍率: 头像按物理像素画, 高缩放屏上不被放大发糊。"""
    try:
        ratio = float(widget.devicePixelRatioF()) if widget is not None else 0.0
        if ratio > 0:
            return ratio
    except Exception:  # noqa: BLE001 拿不到就用 1 倍
        pass
    return 1.0


def team_head_pixmap(class_name, size, form=None, widget=None):
    """assets/char_heads/<类名>.png 的头像(和自动打本页同一套); 没这张图返回空图。"""
    ratio = _screen_ratio(widget)
    key = (class_name, int(size), round(ratio, 3))
    cached = _HEAD_PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached
    pixmap = QPixmap()
    path = HEAD_FOLDER / f"{class_name}.png"
    if not path.is_file():
        alt = HEAD_FOLDER / f"{get_english_char_name(class_name)}.png"
        if alt.is_file():
            path = alt
    if path.is_file():
        loaded = QPixmap(str(path))
        if not loaded.isNull():
            pixmap = loaded.scaled(max(1, int(size * ratio)), max(1, int(size * ratio)),
                                   Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pixmap.setDevicePixelRatio(ratio)
    _HEAD_PIXMAP_CACHE[key] = pixmap
    return pixmap


def team_head_uri(class_name):
    """富文本(悬停卡片)里用的头像地址; 没有图返回 None。"""
    path = (HEAD_FOLDER / f"{class_name}.png").resolve()
    return QUrl.fromLocalFile(str(path)).toString() if path.is_file() else None


# 队伍里三个人的显示顺序: 主C -> 副C -> 辅助, 和游戏里配队的习惯一致。
# 定位取框架给每个角色登记的类型; 漂泊者登记的是主C, 但实际配队里都是打辅助位的(风主、雷主), 排到副C一档。
ROLE_RANK = {"MainDps": 0, "SubDps": 1, "Healer": 2}
# 框架的三档不够细, 这里补两处:
# - 漂泊者登记的是主C, 实际配队里是风主/雷主这种辅助位, 排在真正的副C后面
# - 登记成 Healer 的角色里, 纯治疗/纯拐排最后, 坎特蕾拉、千咲、卜灵、布兰特这类带输出的排在它们前面
ROLE_RANK_OVERRIDES = {
    "Rover": 1.5,
    **{name: 2.5 for name in (
        "ShoreKeeper", "Verina", "Mornye", "Suisui", "Baizhi", "Youhu", "Lily", "Jianxin", "Taoqi")},
}


def _char_roles():
    """{类名: 排序档位}, 同时认英文显示名(工坊索引里写的是显示名)。"""
    roles = {}
    for info in char_dict.values():
        class_name = info["cls"].__name__
        rank = ROLE_RANK_OVERRIDES.get(class_name)
        if rank is None:
            rank = ROLE_RANK.get(str(getattr(info.get("char_type"), "value", "")), 3)
        roles[class_name.casefold()] = rank
        roles[get_english_char_name(class_name).casefold()] = rank
    return roles


def team_display_order(names, team=None):
    """把三个角色排成 主C、副C、辅助。

    同一档里有两个人时(双主C、双辅助), 本地队伍看谁的代码文件大: 整条轴都写在持宏者那份里,
    持宏者排前面; 分不出来或者是工坊里的条目, 就按名字排, 保证每次顺序一样。"""
    roles = _char_roles()
    sizes = {}
    if team is not None:
        try:
            folder = get_custom_team_folder(team)
            for name in names:
                path = folder / f"{name}.py"
                sizes[name] = path.stat().st_size if path.is_file() else 0
        except (OSError, ValueError):
            sizes = {}
    return sorted(names, key=lambda name: (
        roles.get(str(name).strip().casefold(), 3),
        -sizes.get(name, 0),
        get_english_char_name(str(name).strip()).casefold(),
    ))


def _pinyin_sort_name(name):
    # 系统的拼音排序把「长离」的长读成 zhang, 会排到最后去
    return name.replace("长", "常").replace("長", "常")


def team_list_rows(teams, name_of):
    """队伍列表的顺序: 同一个主C的队挨在一起, 主C按拼音(其他语言按字母)排, 组里再按队友排。

    返回 [(team, 三个类名, 三个显示名)], 主C在最前。name_of 把类名换成界面语言的名字。"""
    collator = QCollator(QLocale(QLocale.Chinese, QLocale.China))
    collator.setCaseSensitivity(Qt.CaseInsensitive)

    def compare(left, right):
        for left_name, right_name in zip(left[2], right[2]):
            result = collator.compare(_pinyin_sort_name(left_name), _pinyin_sort_name(right_name))
            if result:
                return result
        return (left[1] > right[1]) - (left[1] < right[1])

    rows = []
    for team in teams:
        order = team_display_order(team, team)
        rows.append((team, order, [name_of(class_name) for class_name in order]))
    return sorted(rows, key=cmp_to_key(compare))


def team_matches_search(query, class_names, names, extra=()):
    """搜索框: 空格、逗号隔开的几个词都要能在这队的角色名(中英文)或附加词(定位/场景)里找到。"""
    text = "\n".join([*names, *class_names, *(get_english_char_name(name) for name in class_names),
                       *[str(word) for word in extra if word]]).casefold()
    return all(word in text for word in re.split(r"[\s,，、]+", str(query or "").casefold()) if word)


class TeamListDelegate(QStyledItemDelegate):
    """队伍列表的一行: 代码状态圆点、三个头像、主C名(粗)和队友名(小灰字); 换主C的地方上面留一条分隔线。

    条目自己的文字还是「主C, 副C, 辅助」(队伍说明窗口和读屏用它), 这里不画出来。"""

    def sizeHint(self, option, index):
        divider = TEAM_DIVIDER_HEIGHT if index.data(TEAM_GROUP_START_ROLE) else 0
        return QSize(100, TEAM_ROW_HEIGHT + divider)

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        text_color = opt.palette.color(QPalette.Text)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if index.data(TEAM_GROUP_START_ROLE):
            line = QColor(text_color)
            line.setAlpha(40)
            painter.fillRect(QRect(opt.rect.left() + 8, opt.rect.top() + TEAM_DIVIDER_HEIGHT // 2,
                                   opt.rect.width() - 16, 1), line)
            opt.rect.setTop(opt.rect.top() + TEAM_DIVIDER_HEIGHT)
        # 选中、悬停的底色照旧交给主题画
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        rect = opt.rect
        if opt.state & QStyle.State_Selected:
            # 主题的选中底色很淡, 深色下几乎看不出来, 再盖一层浅蓝
            selected = team_state_color(TEAM_CODE_MODE_IMPORT)
            selected.setAlpha(45)
            painter.setPen(Qt.NoPen)
            painter.setBrush(selected)
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), 6, 6)
        self._paint_dot(painter, rect, index.data(TEAM_CODE_STATE_ROLE))
        x = rect.left() + 13 + STATE_DOT_SIZE
        for position, class_name in enumerate(index.data(TEAM_ORDER_ROLE) or ()):
            size = TEAM_MATE_HEAD_SIZE if position else TEAM_MAIN_HEAD_SIZE
            pixmap = team_head_pixmap(class_name, size, widget=opt.widget)
            if not pixmap.isNull():
                painter.drawPixmap(QPointF(x, rect.top() + (rect.height() - size) / 2), pixmap)
            x += size + TEAM_HEAD_GAP
        self._paint_names(painter, opt, x + 6, text_color, index.data(TEAM_NAMES_ROLE) or ())
        painter.restore()

    @staticmethod
    def _paint_dot(painter, rect, state):
        # snap the core onto device pixels so it stays crisp at any scale factor
        ratio = painter.device().devicePixelRatioF()
        radius = STATE_DOT_CORE_SIZE / 2
        x = round((rect.left() + 7 + STATE_DOT_SIZE / 2 - radius) * ratio) / ratio + radius
        y = round((rect.top() + rect.height() / 2 - radius) * ratio) / ratio + radius
        color = team_state_color(state)
        halo = QColor(color)
        halo.setAlpha(STATE_DOT_HALO_ALPHA)
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(x, y), STATE_DOT_SIZE / 2, STATE_DOT_SIZE / 2)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(x, y), radius, radius)

    @staticmethod
    def _paint_names(painter, opt, x, color, names):
        """左栏拉窄了就截断, 全名看悬停提示。"""
        main_font = QFont(opt.font)
        main_font.setBold(True)
        mate_font = QFont(opt.font)
        if mate_font.pixelSize() > 0:
            mate_font.setPixelSize(max(10, mate_font.pixelSize() - 1))
        else:
            mate_font.setPointSizeF(max(7.0, mate_font.pointSizeF() - 0.75))
        mate_color = QColor(color)
        mate_color.setAlpha(160)
        lines = [(names[0] if names else "", main_font, color), (" · ".join(names[1:]), mate_font, mate_color)]
        heights = [QFontMetrics(font).height() for _text, font, _color in lines]
        width = opt.rect.right() - x - 4
        y = opt.rect.top() + (opt.rect.height() - sum(heights)) // 2
        for (text, font, line_color), height in zip(lines, heights):
            painter.setFont(font)
            painter.setPen(line_color)
            painter.drawText(QRect(x, y, width, height), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine,
                             QFontMetrics(font).elidedText(text, Qt.ElideRight, width))
            y += height


def team_state_tooltip(state):
    if state == TEAM_CODE_MODE_IMPORT:
        return translate_ui("Imported code is in effect")
    if state == TEAM_CODE_MODE_BUILTIN:
        return translate_ui("Built in code is in effect")
    return translate_ui("Never imported code, skipped by Switch All")


_TRADITIONAL_CHINESE_LOCALES = {"zh_HK", "zh_MO", "zh_TW"}


def _locale_table(fallbacks, locale_str):
    """Return the fallback table for ``locale_str``, or None when there is none.

    Mirrors ``ok.util.i18n.get_language_fallbacks``: zh_HK/zh_MO/zh_TW share the
    zh_TW table, every other zh locale shares zh_CN, and a ``language_REGION``
    locale falls back to its ``language`` key.
    """
    if not locale_str:
        return None
    canonical = str(locale_str).replace("-", "_")
    language = canonical.split("_", 1)[0].lower()
    if language == "zh":
        return fallbacks.get("zh_TW" if canonical in _TRADITIONAL_CHINESE_LOCALES else "zh_CN")
    for key, table in fallbacks.items():
        if key.lower() in (canonical.lower(), language):
            return table
    return None


def _load_team_details_translations():
    """coco-ww v4.0.18 的「队伍配置」词条（场景/定位/命座/武器/共效等，中繁日韩西五套）。"""
    path = Path(__file__).resolve().parent / "vendor" / "team_details_i18n.py"
    try:
        spec = importlib.util.spec_from_file_location("ok_team_workshop_team_details_i18n", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        table = getattr(module, "TEAM_DETAILS_TRANSLATIONS", None)
        return table if isinstance(table, dict) else {}
    except Exception as error:  # noqa: BLE001 词条缺失不该让页面打不开
        logger.warning(f"load team details translations failed: {error}")
        return {}


_TEAM_DETAILS_TRANSLATIONS = _load_team_details_translations()


def translate_ui(message):
    from ok import og
    locale_str = ""
    if og.app:
        # Check current language/locale
        if hasattr(og.app, "locale") and og.app.locale:
            locale_str = og.app.locale.name() if hasattr(og.app.locale, "name") else str(og.app.locale)
        elif hasattr(og.app, "config") and og.app.config:
            locale_str = str(og.app.config.get("locale", "") or og.app.config.get("language", ""))

        translated = og.app.tr(message)
        if translated and translated != message:
            return translated

    # Fallback dictionaries for all officially supported locales in ok-ww:
    # zh_CN (Simplified Chinese), zh_TW (Traditional Chinese), ja_JP (Japanese), ko_KR (Korean), es_ES (Spanish)
    _locale_fallbacks = {
        "zh_CN": {
            "Search by team, character, author or description...": "搜索队伍、角色、作者或描述...",
            "All Characters": "全部角色",
            "Character:": "角色:",
            # 角色名兜底（宿主 ok-ww 翻译表缺新角色名时不再显示英文/拼音；与 coco-ww 官方译名一致）
            "Anna": "安娜",
            "Lily": "莉莉",
            "Qingxiao": "清宵",
            "Suoming": "锁暝",
            "{count} configurations": "{count} 个配置",
            "No shared code matches the search criteria.": "未找到符合搜索条件的配置。",
            "Team Workshop": "队伍创意工坊",
            "{team_name} - Team Workshop": "{team_name} - 队伍工坊",
            "Configuration Details": "配置详情",
            "Team": "队伍",
            "Description": "描述",
            "Author": "作者",
            "Version": "版本",
            "Modified": "修改时间",
            "Action": "操作",
            "Import": "导入",
            "Close": "关闭",
            "Switch to Built In Code": "切换为内置代码",
            "Switch to Imported Code": "切换为导入代码",
            "Switch Character Code": "切换角色代码",
            "Switch the whole team to built in code?": "将整个队伍切换为内置代码？",
            "Switch the whole team to imported code?": "将整个队伍切换为导入代码？",
            "Switch": "切换",
            "Switched to {target}.": "已切换为{target}。",
            "Switched to {target} and reloaded for the matching team.": "已切换为{target}，并已为匹配的队伍重新加载。",
            "built in code": "内置代码",
            "imported code": "导入代码",
            "Save and Switch": "保存并切换",
            "Discard and Switch": "不保存并切换",
            "Save the current character code changes before switching?": "切换前是否保存当前角色代码的更改？",
            "Switch All to Built In Code": "切换全部队伍角色为内置代码",
            "Switch All to Imported Code": "切换全部队伍角色为导入代码",
            "Switch All Team Code": "切换所有队伍代码",
            "Switch all teams to built in code?": "将所有队伍切换为内置代码？",
            "Switch all teams to imported code?": "将所有队伍切换为导入代码？",
            "No team has imported code to switch.": "没有已导入代码的队伍可切换。",
            "Switched {count} teams to {target}.": "已将 {count} 个队伍切换为{target}。",
            "Skipped {count} teams that never imported code.": "已跳过 {count} 个未导入代码的队伍。",
            "Failed {count} teams.": "{count} 个队伍切换失败。",
            "Switch every team between imported and built in code": "在所有队伍的导入代码与内置代码之间一键切换",
            "Imported code is in effect": "生效代码：导入代码",
            "Built in code is in effect": "生效代码：内置代码",
            "Never imported code, skipped by Switch All": "未导入过代码，切换全部时会跳过",
            "Reset this character to built in code for this team?": "将此角色在此队伍中重置为内置代码？",
            "The whole team's current code is now its imported code.": "整个队伍的当前代码已成为导入代码。",
            "Replace Imported Code": "替换导入代码",
            "This team runs built in code. Saving makes the whole team's current code its imported code and replaces the imported code of: {names}": "该队伍当前使用内置代码。保存后，整个队伍的当前代码将成为导入代码，并替换以下角色的导入代码：{names}",
            "The current code of {names} is neither the built in nor the imported code of this team and is lost when switching.": "{names} 的当前代码既不是该队伍的内置代码，也不是导入代码，切换后将丢失。",
            "Keep as Imported Code and Switch": "保存为导入代码并切换",
            "Skipped {count} teams whose current code is not kept as imported code, switch them one by one.": "已跳过 {count} 个当前代码未保存为导入代码的队伍，请逐个切换。",
            "Partially Completed": "部分完成",
            "Workshop data source is unavailable. The original repository is offline and no mirror responded.": "工坊数据源不可用：原仓库已下线，镜像也没有响应。",
            "All fields are required.": "所有字段都必须填写。",
            "Ask AI": "问 AI",
            "Ask AI template copied. Paste it into an AI chatbot.": "已复制 Ask AI 模板，粘贴到 AI 对话窗口即可。",
            "Character Code": "角色代码",
            "Choose Export Folder": "选择导出文件夹",
            "Confirm Import": "确认导入",
            "Copied": "已复制",
            "Create Team": "新建队伍",
            "Create or import a team to edit character code.": "新建或导入队伍后即可编辑角色代码。",
            "Delete Team": "删除队伍",
            "Discard unsaved character code changes?": "放弃未保存的角色代码改动？",
            "Export Current": "导出当前",
            "Export Selected": "导出选中",
            "Export Team": "导出队伍",
            "Import Team": "导入队伍",
            "Importing will override the local code for this team.": "导入会覆盖该队伍的本地代码。",
            "Missing Information": "信息不完整",
            "Name": "名称",
            "No current team detected.": "没有检测到当前队伍。",
            "Permanently delete the team {team}?": "永久删除队伍 {team}？",
            "Reset to Built In": "重置为内置代码",
            "Save changes before exporting.": "请先保存改动再导出。",
            "Saved and reloaded": "已保存并重新加载",
            "Select 3 different characters": "选择 3 个不同的角色",
            "Team Info": "队伍信息",
            "Team character code saved and reloaded for the matching team.": "队伍角色代码已保存，并已为匹配的队伍重新加载。",
            "Team character code saved.": "队伍角色代码已保存。",
            "Team created.": "队伍已创建。",
            "Team deleted.": "队伍已删除。",
            "Team exported to {path}": "队伍已导出到 {path}",
            "Team imported and reloaded for the matching team.": "队伍已导入，并已为匹配的队伍重新加载。",
            "Team imported.": "队伍已导入。",
            "Teams": "队伍",
            "The archive is for a different team.": "该压缩包属于另一支队伍。",
            "Unsaved Changes": "未保存的改动",
            "Unsaved changes": "未保存的改动",
            "Upload Team": "上传队伍",
            "Workshop": "工坊",
            "Workshop Error": "工坊错误",
            "Workshop archive is too large.": "工坊压缩包过大。",
            "Workshop download URL is invalid.": "工坊下载地址无效。",
            "Workshop response is invalid.": "工坊响应无效。",
            "Workshop response is too large.": "工坊响应过大。",
            "Workshop returned a different team.": "工坊返回的是另一支队伍。",
            "Zip files (*.zip)": "ZIP 文件 (*.zip)",
            "Cancel": "取消",
            "Error": "错误",
            "Export": "导出",
            "Invalid Team Archive": "无效的队伍压缩包",
            "Reset Character Code": "重置角色代码",
            "Save": "保存",
            "Success": "成功",
            "Archives": "存档",
            "Current": "生效中",
            "Delete Archive": "删除存档",
            "Delete the archive {label}?": "删除存档「{label}」？",
            "This is the active code. Switch to another archive before deleting it.": "这是生效中的代码，请先切换到别的存档再删除。",
            "Archive deleted.": "存档已删除。",
            "Switch to archive {label}? The current code is kept in the archive.": "切换到存档「{label}」？当前代码会先存进存档。",
            "Switched to archive {label}.": "已切换到存档「{label}」。",
            "The previous code was kept in the archive; switch back from the archive list.": "原来的代码已存进存档，可在「存档」下拉里换回。",
            "Importing will replace the local code for this team; the previous code is kept in the archive.": "导入会替换本队当前的本地代码；原来的代码会先存进存档。",
            "No archive selected.": "没有勾选任何存档。",
            "Tick the archives to delete. The active code is not listed.": "勾选要删除的存档（生效中的这份不会列出来）。",
            "All rotations": "全部定位",
            "Search teams...": "搜索队伍或角色...",
        },
        "zh_TW": {
            "Search by team, character, author or description...": "搜尋隊伍、角色、作者或說明...",
            "All Characters": "全部角色",
            "Character:": "角色:",
            # 角色名兜底（與 coco-ww 官方譯名一致）
            "Anna": "安娜",
            "Lily": "莉莉",
            "Qingxiao": "清宵",
            "Suoming": "鎖暝",
            "{count} configurations": "{count} 個設定",
            "No shared code matches the search criteria.": "未找到符合搜尋條件的設定。",
            "Team Workshop": "隊伍工作坊",
            "{team_name} - Team Workshop": "{team_name} - 隊伍工作坊",
            "Configuration Details": "設定詳情",
            "Team": "隊伍",
            "Description": "說明",
            "Author": "作者",
            "Version": "版本",
            "Modified": "修改時間",
            "Action": "操作",
            "Import": "匯入",
            "Close": "關閉",
            "Switch to Built In Code": "切換為內建程式碼",
            "Switch to Imported Code": "切換為匯入程式碼",
            "Switch Character Code": "切換角色程式碼",
            "Switch the whole team to built in code?": "將整個隊伍切換為內建程式碼？",
            "Switch the whole team to imported code?": "將整個隊伍切換為匯入程式碼？",
            "Switch": "切換",
            "Switched to {target}.": "已切換為{target}。",
            "Switched to {target} and reloaded for the matching team.": "已切換為{target}，並已為相符的隊伍重新載入。",
            "built in code": "內建程式碼",
            "imported code": "匯入程式碼",
            "Save and Switch": "儲存並切換",
            "Discard and Switch": "不儲存並切換",
            "Save the current character code changes before switching?": "切換前是否儲存目前角色程式碼的變更？",
            "Switch All to Built In Code": "切換全部隊伍角色為內建程式碼",
            "Switch All to Imported Code": "切換全部隊伍角色為匯入程式碼",
            "Switch All Team Code": "切換所有隊伍程式碼",
            "Switch all teams to built in code?": "將所有隊伍切換為內建程式碼？",
            "Switch all teams to imported code?": "將所有隊伍切換為匯入程式碼？",
            "No team has imported code to switch.": "沒有已匯入程式碼的隊伍可切換。",
            "Switched {count} teams to {target}.": "已將 {count} 個隊伍切換為{target}。",
            "Skipped {count} teams that never imported code.": "已跳過 {count} 個未匯入程式碼的隊伍。",
            "Failed {count} teams.": "{count} 個隊伍切換失敗。",
            "Switch every team between imported and built in code": "在所有隊伍的匯入程式碼與內建程式碼之間一鍵切換",
            "Imported code is in effect": "生效程式碼：匯入程式碼",
            "Built in code is in effect": "生效程式碼：內建程式碼",
            "Never imported code, skipped by Switch All": "未匯入過程式碼，切換全部時會跳過",
            "Reset this character to built in code for this team?": "將此角色在此隊伍中重設為內建程式碼？",
            "The whole team's current code is now its imported code.": "整個隊伍的目前程式碼已成為匯入程式碼。",
            "Replace Imported Code": "取代匯入程式碼",
            "This team runs built in code. Saving makes the whole team's current code its imported code and replaces the imported code of: {names}": "該隊伍目前使用內建程式碼。儲存後，整個隊伍的目前程式碼將成為匯入程式碼，並取代以下角色的匯入程式碼：{names}",
            "The current code of {names} is neither the built in nor the imported code of this team and is lost when switching.": "{names} 的目前程式碼既不是該隊伍的內建程式碼，也不是匯入程式碼，切換後將遺失。",
            "Keep as Imported Code and Switch": "儲存為匯入程式碼並切換",
            "Skipped {count} teams whose current code is not kept as imported code, switch them one by one.": "已跳過 {count} 個目前程式碼未儲存為匯入程式碼的隊伍，請逐一切換。",
            "Partially Completed": "部分完成",
            "Workshop data source is unavailable. The original repository is offline and no mirror responded.": "工坊資料來源無法使用：原倉庫已下線，鏡像也沒有回應。",
            "All fields are required.": "所有欄位都必須填寫。",
            "Ask AI": "詢問 AI",
            "Ask AI template copied. Paste it into an AI chatbot.": "已複製 Ask AI 範本，貼到 AI 對話視窗即可。",
            "Character Code": "角色程式碼",
            "Choose Export Folder": "選擇匯出資料夾",
            "Confirm Import": "確認匯入",
            "Copied": "已複製",
            "Create Team": "新增隊伍",
            "Create or import a team to edit character code.": "新增或匯入隊伍後即可編輯角色程式碼。",
            "Delete Team": "刪除隊伍",
            "Discard unsaved character code changes?": "放棄未儲存的角色程式碼變更？",
            "Export Current": "匯出目前",
            "Export Selected": "匯出選取",
            "Export Team": "匯出隊伍",
            "Import Team": "匯入隊伍",
            "Importing will override the local code for this team.": "匯入會覆寫此隊伍的本機程式碼。",
            "Missing Information": "資訊不完整",
            "Name": "名稱",
            "No current team detected.": "未偵測到目前隊伍。",
            "Permanently delete the team {team}?": "永久刪除隊伍 {team}？",
            "Reset to Built In": "重設為內建程式碼",
            "Save changes before exporting.": "請先儲存變更再匯出。",
            "Saved and reloaded": "已儲存並重新載入",
            "Select 3 different characters": "選擇 3 個不同的角色",
            "Team Info": "隊伍資訊",
            "Team character code saved and reloaded for the matching team.": "隊伍角色程式碼已儲存，並已為相符的隊伍重新載入。",
            "Team character code saved.": "隊伍角色程式碼已儲存。",
            "Team created.": "隊伍已建立。",
            "Team deleted.": "隊伍已刪除。",
            "Team exported to {path}": "隊伍已匯出至 {path}",
            "Team imported and reloaded for the matching team.": "隊伍已匯入，並已為相符的隊伍重新載入。",
            "Team imported.": "隊伍已匯入。",
            "Teams": "隊伍",
            "The archive is for a different team.": "此壓縮檔屬於另一個隊伍。",
            "Unsaved Changes": "未儲存的變更",
            "Unsaved changes": "未儲存的變更",
            "Upload Team": "上傳隊伍",
            "Workshop": "工作坊",
            "Workshop Error": "工作坊錯誤",
            "Workshop archive is too large.": "工作坊壓縮檔過大。",
            "Workshop download URL is invalid.": "工作坊下載網址無效。",
            "Workshop response is invalid.": "工作坊回應無效。",
            "Workshop response is too large.": "工作坊回應過大。",
            "Workshop returned a different team.": "工作坊回傳的是另一個隊伍。",
            "Zip files (*.zip)": "ZIP 檔案 (*.zip)",
            "Cancel": "取消",
            "Error": "錯誤",
            "Export": "匯出",
            "Invalid Team Archive": "無效的隊伍壓縮檔",
            "Reset Character Code": "重設角色程式碼",
            "Save": "儲存",
            "Success": "成功",
            "Archives": "存檔",
            "Current": "生效中",
            "Delete Archive": "刪除存檔",
            "Delete the archive {label}?": "刪除存檔「{label}」？",
            "This is the active code. Switch to another archive before deleting it.": "這是生效中的代碼，請先切換到別的存檔再刪除。",
            "Archive deleted.": "存檔已刪除。",
            "Switch to archive {label}? The current code is kept in the archive.": "切換到存檔「{label}」？目前代碼會先存進存檔。",
            "Switched to archive {label}.": "已切換到存檔「{label}」。",
            "The previous code was kept in the archive; switch back from the archive list.": "原本的代碼已存進存檔，可在「存檔」下拉裡換回。",
            "Importing will replace the local code for this team; the previous code is kept in the archive.": "匯入會替換本隊目前的本地代碼；原本的代碼會先存進存檔。",
            "No archive selected.": "沒有勾選任何存檔。",
            "Tick the archives to delete. The active code is not listed.": "勾選要刪除的存檔（生效中的這份不會列出）。",
            "All rotations": "全部定位",
            "Search teams...": "搜尋隊伍或角色...",
        },
        "ja_JP": {
            "Search by team, character, author or description...": "チーム、キャラクター、作者、説明を検索...",
            "All Characters": "すべてのキャラクター",
            "Character:": "キャラクター:",
            "{count} configurations": "{count} 件の構成",
            "No shared code matches the search criteria.": "検索条件に一致する共有コードが見つかりません。",
            "Team Workshop": "チームワークショップ",
            "{team_name} - Team Workshop": "{team_name} - チームワークショップ",
            "Configuration Details": "構成の詳細",
            "Team": "チーム",
            "Description": "説明",
            "Author": "作者",
            "Version": "バージョン",
            "Modified": "更新日時",
            "Action": "操作",
            "Import": "インポート",
            "Close": "閉じる",
            "Switch to Built In Code": "組み込みコードに切り替え",
            "Switch to Imported Code": "インポートしたコードに切り替え",
            "Switch Character Code": "キャラクターコードの切り替え",
            "Switch the whole team to built in code?": "チーム全体を組み込みコードに切り替えますか？",
            "Switch the whole team to imported code?": "チーム全体をインポートしたコードに切り替えますか？",
            "Switch": "切り替え",
            "Switched to {target}.": "{target}に切り替えました。",
            "Switched to {target} and reloaded for the matching team.": "{target}に切り替え、該当チーム向けに再読み込みしました。",
            "built in code": "組み込みコード",
            "imported code": "インポートしたコード",
            "Save and Switch": "保存して切り替え",
            "Discard and Switch": "保存せずに切り替え",
            "Save the current character code changes before switching?": "切り替える前に現在のキャラクターコードの変更を保存しますか？",
            "Switch All to Built In Code": "すべてを組み込みコードに切り替え",
            "Switch All to Imported Code": "すべてをインポートしたコードに切り替え",
            "Switch All Team Code": "すべてのチームのコードを切り替え",
            "Switch all teams to built in code?": "すべてのチームを組み込みコードに切り替えますか？",
            "Switch all teams to imported code?": "すべてのチームをインポートしたコードに切り替えますか？",
            "No team has imported code to switch.": "インポートしたコードを持つチームがありません。",
            "Switched {count} teams to {target}.": "{count} 個のチームを{target}に切り替えました。",
            "Skipped {count} teams that never imported code.": "コードをインポートしていない {count} 個のチームをスキップしました。",
            "Failed {count} teams.": "{count} 個のチームの切り替えに失敗しました。",
            "Switch every team between imported and built in code": "すべてのチームのインポートコードと組み込みコードを一括で切り替えます",
            "Imported code is in effect": "有効なコード：インポートしたコード",
            "Built in code is in effect": "有効なコード：組み込みコード",
            "Never imported code, skipped by Switch All": "コードをインポートしていないため、一括切り替えではスキップされます",
            "Reset this character to built in code for this team?": "このキャラクターをこのチームの内蔵コードにリセットしますか？",
            "The whole team's current code is now its imported code.": "チーム全体の現在のコードがインポートしたコードになりました。",
            "Replace Imported Code": "インポートしたコードを置き換え",
            "This team runs built in code. Saving makes the whole team's current code its imported code and replaces the imported code of: {names}": "このチームは組み込みコードで動作しています。保存すると、チーム全体の現在のコードがインポートしたコードになり、次のキャラクターのインポートしたコードが置き換えられます：{names}",
            "The current code of {names} is neither the built in nor the imported code of this team and is lost when switching.": "{names} の現在のコードは、このチームの組み込みコードでもインポートしたコードでもないため、切り替えると失われます。",
            "Keep as Imported Code and Switch": "インポートしたコードとして保存して切り替え",
            "Skipped {count} teams whose current code is not kept as imported code, switch them one by one.": "現在のコードがインポートしたコードとして保存されていない {count} 個のチームをスキップしました。個別に切り替えてください。",
            "Partially Completed": "一部完了",
            "Workshop data source is unavailable. The original repository is offline and no mirror responded.": "ワークショップのデータソースを利用できません。元のリポジトリはオフラインで、ミラーも応答しませんでした。",
            "All fields are required.": "すべての項目を入力してください。",
            "Ask AI": "AIに相談",
            "Ask AI template copied. Paste it into an AI chatbot.": "Ask AI テンプレートをコピーしました。AI チャットに貼り付けてください。",
            "Character Code": "キャラクターコード",
            "Choose Export Folder": "エクスポート先フォルダーを選択",
            "Confirm Import": "インポートの確認",
            "Copied": "コピーしました",
            "Create Team": "チーム作成",
            "Create or import a team to edit character code.": "チームを作成またはインポートすると、キャラクターコードを編集できます。",
            "Delete Team": "チーム削除",
            "Discard unsaved character code changes?": "未保存のキャラクターコードの変更を破棄しますか？",
            "Export Current": "現在のチームをエクスポート",
            "Export Selected": "選択項目をエクスポート",
            "Export Team": "チームをエクスポート",
            "Import Team": "チームをインポート",
            "Importing will override the local code for this team.": "インポートすると、このチームのローカルコードが上書きされます。",
            "Missing Information": "入力不足",
            "Name": "名前",
            "No current team detected.": "現在のチームが見つかりません。",
            "Permanently delete the team {team}?": "チーム {team} を完全に削除しますか？",
            "Reset to Built In": "組み込みコードに戻す",
            "Save changes before exporting.": "エクスポートする前に変更を保存してください。",
            "Saved and reloaded": "保存して再読み込みしました",
            "Select 3 different characters": "異なる 3 体のキャラクターを選択",
            "Team Info": "チーム情報",
            "Team character code saved and reloaded for the matching team.": "チームのキャラクターコードを保存し、該当チーム向けに再読み込みしました。",
            "Team character code saved.": "チームのキャラクターコードを保存しました。",
            "Team created.": "チームを作成しました。",
            "Team deleted.": "チームを削除しました。",
            "Team exported to {path}": "チームを {path} にエクスポートしました",
            "Team imported and reloaded for the matching team.": "チームをインポートし、該当チーム向けに再読み込みしました。",
            "Team imported.": "チームをインポートしました。",
            "Teams": "チーム",
            "The archive is for a different team.": "このアーカイブは別のチームのものです。",
            "Unsaved Changes": "未保存の変更",
            "Unsaved changes": "未保存の変更",
            "Upload Team": "チームをアップロード",
            "Workshop": "ワークショップ",
            "Workshop Error": "ワークショップのエラー",
            "Workshop archive is too large.": "ワークショップのアーカイブが大きすぎます。",
            "Workshop download URL is invalid.": "ワークショップのダウンロード URL が無効です。",
            "Workshop response is invalid.": "ワークショップの応答が無効です。",
            "Workshop response is too large.": "ワークショップの応答が大きすぎます。",
            "Workshop returned a different team.": "ワークショップから別のチームが返されました。",
            "Zip files (*.zip)": "ZIP ファイル (*.zip)",
            "Cancel": "キャンセル",
            "Error": "エラー",
            "Export": "エクスポート",
            "Invalid Team Archive": "無効なチームアーカイブ",
            "Reset Character Code": "キャラクターコードをリセット",
            "Save": "保存",
            "Success": "成功",
            "Archives": "アーカイブ",
            "Current": "使用中",
            "Delete Archive": "アーカイブを削除",
            "Delete the archive {label}?": "アーカイブ「{label}」を削除しますか？",
            "This is the active code. Switch to another archive before deleting it.": "これは使用中のコードです。先に別のアーカイブに切り替えてから削除してください。",
            "Archive deleted.": "アーカイブを削除しました。",
            "Switch to archive {label}? The current code is kept in the archive.": "アーカイブ「{label}」に切り替えますか？現在のコードはアーカイブに保存されます。",
            "Switched to archive {label}.": "アーカイブ「{label}」に切り替えました。",
            "The previous code was kept in the archive; switch back from the archive list.": "元のコードはアーカイブに保存されました。アーカイブ一覧から戻せます。",
            "Importing will replace the local code for this team; the previous code is kept in the archive.": "インポートするとこのチームのローカルコードが置き換わります。元のコードはアーカイブに保存されます。",
            "No archive selected.": "アーカイブが選択されていません。",
            "Tick the archives to delete. The active code is not listed.": "削除するアーカイブにチェックを入れてください（使用中のコードは一覧にありません）。",
            "All rotations": "すべての定位",
            "Search teams...": "チームまたはキャラクターを検索...",
        },
        "ko_KR": {
            "Search by team, character, author or description...": "파티, 캐릭터, 제작자 또는 설명 검색...",
            "All Characters": "모든 캐릭터",
            "Character:": "캐릭터:",
            "{count} configurations": "{count}개 구성",
            "No shared code matches the search criteria.": "검색 조건과 일치하는 공유 코드가 없습니다.",
            "Team Workshop": "파티 창작마당",
            "{team_name} - Team Workshop": "{team_name} - 파티 창작마당",
            "Configuration Details": "구성 상세 정보",
            "Team": "파티",
            "Description": "설명",
            "Author": "제작자",
            "Version": "버전",
            "Modified": "수정일",
            "Action": "동작",
            "Import": "가져오기",
            "Close": "닫기",
            "Switch to Built In Code": "내장 코드로 전환",
            "Switch to Imported Code": "가져온 코드로 전환",
            "Switch Character Code": "캐릭터 코드 전환",
            "Switch the whole team to built in code?": "파티 전체를 내장 코드로 전환하시겠습니까?",
            "Switch the whole team to imported code?": "파티 전체를 가져온 코드로 전환하시겠습니까?",
            "Switch": "전환",
            "Switched to {target}.": "{target}(으)로 전환했습니다.",
            "Switched to {target} and reloaded for the matching team.": "{target}(으)로 전환하고 해당 파티에 다시 불러왔습니다.",
            "built in code": "내장 코드",
            "imported code": "가져온 코드",
            "Save and Switch": "저장 후 전환",
            "Discard and Switch": "저장하지 않고 전환",
            "Save the current character code changes before switching?": "전환하기 전에 현재 캐릭터 코드 변경 사항을 저장하시겠습니까?",
            "Switch All to Built In Code": "모두 내장 코드로 전환",
            "Switch All to Imported Code": "모두 가져온 코드로 전환",
            "Switch All Team Code": "모든 팀 코드 전환",
            "Switch all teams to built in code?": "모든 팀을 내장 코드로 전환하시겠습니까?",
            "Switch all teams to imported code?": "모든 팀을 가져온 코드로 전환하시겠습니까?",
            "No team has imported code to switch.": "가져온 코드가 있는 팀이 없습니다.",
            "Switched {count} teams to {target}.": "{count}개 팀을 {target}(으)로 전환했습니다.",
            "Skipped {count} teams that never imported code.": "코드를 가져오지 않은 {count}개 팀을 건너뛰었습니다.",
            "Failed {count} teams.": "{count}개 팀 전환에 실패했습니다.",
            "Switch every team between imported and built in code": "모든 팀의 가져온 코드와 내장 코드를 한 번에 전환합니다",
            "Imported code is in effect": "적용 중인 코드: 가져온 코드",
            "Built in code is in effect": "적용 중인 코드: 내장 코드",
            "Never imported code, skipped by Switch All": "코드를 가져온 적이 없어 전체 전환에서 건너뜁니다",
            "Reset this character to built in code for this team?": "이 캐릭터를 이 파티의 내장 코드로 초기화할까요?",
            "The whole team's current code is now its imported code.": "팀 전체의 현재 코드가 가져온 코드가 되었습니다.",
            "Replace Imported Code": "가져온 코드 교체",
            "This team runs built in code. Saving makes the whole team's current code its imported code and replaces the imported code of: {names}": "이 팀은 내장 코드를 사용 중입니다. 저장하면 팀 전체의 현재 코드가 가져온 코드가 되며, 다음 캐릭터의 가져온 코드를 교체합니다: {names}",
            "The current code of {names} is neither the built in nor the imported code of this team and is lost when switching.": "{names}의 현재 코드는 이 팀의 내장 코드도 가져온 코드도 아니므로 전환하면 사라집니다.",
            "Keep as Imported Code and Switch": "가져온 코드로 저장 후 전환",
            "Skipped {count} teams whose current code is not kept as imported code, switch them one by one.": "현재 코드가 가져온 코드로 저장되지 않은 {count}개 팀을 건너뛰었습니다. 하나씩 전환하세요.",
            "Partially Completed": "일부 완료",
            "Workshop data source is unavailable. The original repository is offline and no mirror responded.": "창작마당 데이터 소스를 사용할 수 없습니다. 원본 저장소가 오프라인이어서 미러도 응답하지 않았습니다.",
            "All fields are required.": "모든 항목을 입력해야 합니다.",
            "Ask AI": "AI에게 묻기",
            "Ask AI template copied. Paste it into an AI chatbot.": "Ask AI 템플릿을 복사했습니다. AI 채팅에 붙여넣으세요.",
            "Character Code": "캐릭터 코드",
            "Choose Export Folder": "내보낼 폴더 선택",
            "Confirm Import": "가져오기 확인",
            "Copied": "복사됨",
            "Create Team": "팀 만들기",
            "Create or import a team to edit character code.": "팀을 만들거나 가져오면 캐릭터 코드를 편집할 수 있습니다.",
            "Delete Team": "팀 삭제",
            "Discard unsaved character code changes?": "저장하지 않은 캐릭터 코드 변경 사항을 버릴까요?",
            "Export Current": "현재 팀 내보내기",
            "Export Selected": "선택 항목 내보내기",
            "Export Team": "팀 내보내기",
            "Import Team": "팀 가져오기",
            "Importing will override the local code for this team.": "가져오면 이 팀의 로컬 코드를 덮어씁니다.",
            "Missing Information": "정보 부족",
            "Name": "이름",
            "No current team detected.": "현재 팀을 찾을 수 없습니다.",
            "Permanently delete the team {team}?": "팀 {team}을(를) 완전히 삭제할까요?",
            "Reset to Built In": "내장 코드로 초기화",
            "Save changes before exporting.": "내보내기 전에 변경 사항을 저장하세요.",
            "Saved and reloaded": "저장하고 다시 불러왔습니다",
            "Select 3 different characters": "서로 다른 캐릭터 3명 선택",
            "Team Info": "팀 정보",
            "Team character code saved and reloaded for the matching team.": "팀 캐릭터 코드를 저장하고 해당 팀에 다시 불러왔습니다.",
            "Team character code saved.": "팀 캐릭터 코드를 저장했습니다.",
            "Team created.": "팀을 만들었습니다.",
            "Team deleted.": "팀을 삭제했습니다.",
            "Team exported to {path}": "팀을 {path}에(으)로 내보냈습니다",
            "Team imported and reloaded for the matching team.": "팀을 가져오고 해당 팀에 다시 불러왔습니다.",
            "Team imported.": "팀을 가져왔습니다.",
            "Teams": "팀",
            "The archive is for a different team.": "이 압축 파일은 다른 팀의 것입니다.",
            "Unsaved Changes": "저장하지 않은 변경 사항",
            "Unsaved changes": "저장하지 않은 변경 사항",
            "Upload Team": "팀 업로드",
            "Workshop": "창작마당",
            "Workshop Error": "창작마당 오류",
            "Workshop archive is too large.": "창작마당 압축 파일이 너무 큽니다.",
            "Workshop download URL is invalid.": "창작마당 다운로드 URL이 올바르지 않습니다.",
            "Workshop response is invalid.": "창작마당 응답이 올바르지 않습니다.",
            "Workshop response is too large.": "창작마당 응답이 너무 큽니다.",
            "Workshop returned a different team.": "창작마당에서 다른 팀을 반환했습니다.",
            "Zip files (*.zip)": "ZIP 파일 (*.zip)",
            "Cancel": "취소",
            "Error": "오류",
            "Export": "내보내기",
            "Invalid Team Archive": "잘못된 팀 압축 파일",
            "Reset Character Code": "캐릭터 코드 초기화",
            "Save": "저장",
            "Success": "성공",
            "Archives": "보관함",
            "Current": "적용 중",
            "Delete Archive": "보관함 삭제",
            "Delete the archive {label}?": "보관함 '{label}'을(를) 삭제할까요?",
            "This is the active code. Switch to another archive before deleting it.": "적용 중인 코드입니다. 먼저 다른 보관함으로 전환한 뒤 삭제하세요.",
            "Archive deleted.": "보관함을 삭제했습니다.",
            "Switch to archive {label}? The current code is kept in the archive.": "보관함 '{label}'(으)로 전환할까요? 현재 코드는 보관함에 저장됩니다.",
            "Switched to archive {label}.": "보관함 '{label}'(으)로 전환했습니다.",
            "The previous code was kept in the archive; switch back from the archive list.": "원래 코드는 보관함에 저장되었습니다. 보관함 목록에서 되돌릴 수 있습니다.",
            "Importing will replace the local code for this team; the previous code is kept in the archive.": "가져오면 이 팀의 로컬 코드가 교체됩니다. 원래 코드는 보관함에 저장됩니다.",
            "No archive selected.": "선택한 보관함이 없습니다.",
            "Tick the archives to delete. The active code is not listed.": "삭제할 보관함을 선택하세요. 적용 중인 코드는 목록에 없습니다.",
            "All rotations": "전체 포지션",
            "Search teams...": "팀 또는 캐릭터 검색...",
        },
        "es_ES": {
            "Search by team, character, author or description...": "Buscar por equipo, personaje, autor o descripción...",
            "All Characters": "Todos los personajes",
            "Character:": "Personaje:",
            "{count} configurations": "{count} configuraciones",
            "No shared code matches the search criteria.": "No se encontraron códigos compartidos que coincidan.",
            "Team Workshop": "Taller de equipos",
            "{team_name} - Team Workshop": "{team_name} - Taller de equipos",
            "Configuration Details": "Detalles de configuración",
            "Team": "Equipo",
            "Description": "Descripción",
            "Author": "Autor",
            "Version": "Versión",
            "Modified": "Modificado",
            "Action": "Acción",
            "Import": "Importar",
            "Close": "Cerrar",
            "Switch to Built In Code": "Cambiar a código integrado",
            "Switch to Imported Code": "Cambiar a código importado",
            "Switch Character Code": "Cambiar código del personaje",
            "Switch the whole team to built in code?": "¿Cambiar todo el equipo al código integrado?",
            "Switch the whole team to imported code?": "¿Cambiar todo el equipo al código importado?",
            "Switch": "Cambiar",
            "Switched to {target}.": "Cambiado a {target}.",
            "Switched to {target} and reloaded for the matching team.": "Cambiado a {target} y recargado para el equipo correspondiente.",
            "built in code": "código integrado",
            "imported code": "código importado",
            "Save and Switch": "Guardar y cambiar",
            "Discard and Switch": "Descartar y cambiar",
            "Save the current character code changes before switching?": "¿Guardar los cambios del código del personaje actual antes de cambiar?",
            "Switch All to Built In Code": "Cambiar todo a código integrado",
            "Switch All to Imported Code": "Cambiar todo a código importado",
            "Switch All Team Code": "Cambiar el código de todos los equipos",
            "Switch all teams to built in code?": "¿Cambiar todos los equipos a código integrado?",
            "Switch all teams to imported code?": "¿Cambiar todos los equipos a código importado?",
            "No team has imported code to switch.": "No hay equipos con código importado para cambiar.",
            "Switched {count} teams to {target}.": "Se cambiaron {count} equipos a {target}.",
            "Skipped {count} teams that never imported code.": "Se omitieron {count} equipos que nunca importaron código.",
            "Failed {count} teams.": "{count} equipos no se pudieron cambiar.",
            "Switch every team between imported and built in code": "Cambia todos los equipos entre código importado y código integrado",
            "Imported code is in effect": "Código en vigor: importado",
            "Built in code is in effect": "Código en vigor: integrado",
            "Never imported code, skipped by Switch All": "Nunca importó código; el cambio global lo omitirá",
            "Reset this character to built in code for this team?": "¿Restablecer este personaje al código integrado en este equipo?",
            "The whole team's current code is now its imported code.": "El código actual de todo el equipo es ahora su código importado.",
            "Replace Imported Code": "Reemplazar código importado",
            "This team runs built in code. Saving makes the whole team's current code its imported code and replaces the imported code of: {names}": "Este equipo usa el código integrado. Al guardar, el código actual de todo el equipo pasa a ser su código importado y reemplaza el código importado de: {names}",
            "The current code of {names} is neither the built in nor the imported code of this team and is lost when switching.": "El código actual de {names} no es ni el código integrado ni el importado de este equipo y se perderá al cambiar.",
            "Keep as Imported Code and Switch": "Guardar como código importado y cambiar",
            "Skipped {count} teams whose current code is not kept as imported code, switch them one by one.": "Se omitieron {count} equipos cuyo código actual no está guardado como código importado; cámbialos uno por uno.",
            "Partially Completed": "Completado parcialmente",
            "Workshop data source is unavailable. The original repository is offline and no mirror responded.": "La fuente de datos del taller no está disponible. El repositorio original está fuera de línea y ningún espejo respondió.",
            "All fields are required.": "Todos los campos son obligatorios.",
            "Ask AI": "Preguntar a la IA",
            "Ask AI template copied. Paste it into an AI chatbot.": "Plantilla de Ask AI copiada. Pégala en un chat de IA.",
            "Character Code": "Código del personaje",
            "Choose Export Folder": "Elegir carpeta de exportación",
            "Confirm Import": "Confirmar importación",
            "Copied": "Copiado",
            "Create Team": "Crear equipo",
            "Create or import a team to edit character code.": "Crea o importa un equipo para editar el código del personaje.",
            "Delete Team": "Eliminar equipo",
            "Discard unsaved character code changes?": "¿Descartar los cambios no guardados del código del personaje?",
            "Export Current": "Exportar actual",
            "Export Selected": "Exportar seleccionados",
            "Export Team": "Exportar equipo",
            "Import Team": "Importar equipo",
            "Importing will override the local code for this team.": "Al importar se sobrescribirá el código local de este equipo.",
            "Missing Information": "Información incompleta",
            "Name": "Nombre",
            "No current team detected.": "No se detectó ningún equipo actual.",
            "Permanently delete the team {team}?": "¿Eliminar permanentemente el equipo {team}?",
            "Reset to Built In": "Restablecer al código integrado",
            "Save changes before exporting.": "Guarda los cambios antes de exportar.",
            "Saved and reloaded": "Guardado y recargado",
            "Select 3 different characters": "Selecciona 3 personajes diferentes",
            "Team Info": "Información del equipo",
            "Team character code saved and reloaded for the matching team.": "Código del personaje del equipo guardado y recargado para el equipo correspondiente.",
            "Team character code saved.": "Código del personaje del equipo guardado.",
            "Team created.": "Equipo creado.",
            "Team deleted.": "Equipo eliminado.",
            "Team exported to {path}": "Equipo exportado a {path}",
            "Team imported and reloaded for the matching team.": "Equipo importado y recargado para el equipo correspondiente.",
            "Team imported.": "Equipo importado.",
            "Teams": "Equipos",
            "The archive is for a different team.": "El archivo corresponde a otro equipo.",
            "Unsaved Changes": "Cambios sin guardar",
            "Unsaved changes": "Cambios sin guardar",
            "Upload Team": "Subir equipo",
            "Workshop": "Taller",
            "Workshop Error": "Error del taller",
            "Workshop archive is too large.": "El archivo del taller es demasiado grande.",
            "Workshop download URL is invalid.": "La URL de descarga del taller no es válida.",
            "Workshop response is invalid.": "La respuesta del taller no es válida.",
            "Workshop response is too large.": "La respuesta del taller es demasiado grande.",
            "Workshop returned a different team.": "El taller devolvió otro equipo.",
            "Zip files (*.zip)": "Archivos ZIP (*.zip)",
            "Cancel": "Cancelar",
            "Error": "Error",
            "Export": "Exportar",
            "Invalid Team Archive": "Archivo de equipo no válido",
            "Reset Character Code": "Restablecer código del personaje",
            "Save": "Guardar",
            "Success": "Éxito",
            "Archives": "Archivos",
            "Current": "En uso",
            "Delete Archive": "Eliminar archivo",
            "Delete the archive {label}?": "¿Eliminar el archivo «{label}»?",
            "This is the active code. Switch to another archive before deleting it.": "Es el código activo; cambie a otro archivo antes de eliminarlo.",
            "Archive deleted.": "Archivo eliminado.",
            "Switch to archive {label}? The current code is kept in the archive.": "¿Cambiar al archivo «{label}»? El código actual se guarda en el archivo.",
            "Switched to archive {label}.": "Cambiado al archivo «{label}».",
            "The previous code was kept in the archive; switch back from the archive list.": "El código anterior se guardó en el archivo; puede volver a él desde la lista de archivos.",
            "Importing will replace the local code for this team; the previous code is kept in the archive.": "Importar reemplazará el código local de este equipo; el código anterior se guarda en el archivo.",
            "No archive selected.": "No hay ningún archivo seleccionado.",
            "Tick the archives to delete. The active code is not listed.": "Marque los archivos que quiera eliminar. El código activo no aparece en la lista.",
            "All rotations": "Todas las posiciones",
            "Search teams...": "Buscar equipos o personajes...",
        },
    }

    table = _locale_table(_locale_fallbacks, locale_str)
    if table is not None:
        # Some source strings are assembled from several adjacent literals and
        # picked up a stray space, so look the stripped text up as well.
        for candidate in (message, message.strip()):
            if candidate in table:
                return table[candidate]

    # coco-ww 队伍配置（场景/定位/样本/共效/武器…）的文案：TeamDetails 与工坊导出/详情共用
    details_table = _locale_table(_TEAM_DETAILS_TRANSLATIONS, locale_str)
    if details_table:
        for candidate in (message, message.strip()):
            if candidate in details_table:
                return details_table[candidate]

    # Default to English (source text)
    return message


def confirmation_dialog(title, content, parent):
    return Dialog(parent, title, content)


def show_info_bar(parent, message, title=None, error=False):
    show_toast(parent, message, title=title, tone="danger" if error else "success")


_ROVER_FORM_TEXT_KEYS = {
    "spectro": "Spectro Rover", "aero": "Aero Rover",
    "havoc": "Havoc Rover", "electro": "Electro Rover",
}


def _details_member_name(member):
    """队伍配置里一个成员的显示名（漂泊者带形态，其余走工坊的角色名翻译）。"""
    char = member.get("char")
    if char == ROVER and member.get("form") in _ROVER_FORM_TEXT_KEYS:
        return translate_ui(_ROVER_FORM_TEXT_KEYS[member["form"]])
    return translate_ui(get_english_char_name(char))


def _details_card_html(details, heads=False):
    """TeamDetails.card_html 的富文本卡片（悬停/导入确认/队伍信息共用）。

    heads=True 时带角色头像（工坊列表悬停卡片用，TeamDetails 通过 head_uri 回调拿 file:// 地址）。"""
    return card_html(details, translate_ui, _details_member_name, team_head_uri if heads else None)


def _add_details_card(dialog, manifest):
    """manifest 带 details 时在对话框里加一张「队伍配置」卡片；没有就不加。

    卡片内容可能很长（说明几百字+三张角色卡）。v1.4.0 起内容型弹窗的整个正文都在
    整页滚动区里（TranslatedDialog(scroll_body=True)），卡片直接平铺进正文、不再设
    内层小滚动框——否则内外两层滚动条，滚轮会先被内层框吃掉。调用方此时不再重复
    显示说明文本框。"""
    details = read_details(manifest)
    if details is None:
        return None
    dialog.body.addWidget(QLabel(translate_ui("Team Setup"), dialog.panel))
    card = QLabel(dialog.panel)
    card.setTextFormat(Qt.RichText)
    card.setWordWrap(True)
    card.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    card.setText(_details_card_html(details))
    dialog.body.addWidget(card)
    dialog.details_card = card
    dialog.details_scroll = None
    return card


class _DialogBodyScroll(QScrollArea):
    """对话框正文整页滚动区。

    sizeHint 跟随内容高度（短内容弹窗按内容定高，长内容才出现滚动条）；
    minimumSizeHint 归零，让 _fit 先把高度压到 0 来量出固定部分（标题/按钮/边距）。
    """

    def sizeHint(self):
        widget = self.widget()
        if widget is not None:
            hint = widget.sizeHint()
            return QSize(hint.width(), hint.height())
        return super().sizeHint()

    def minimumSizeHint(self):
        return QSize(0, 0)


class TranslatedDialog(Dialog):
    """工坊自己的对话框基类。

    width 必须交给 Dialog.__init__（Dialog._fit 打开时按 self._width 重设面板宽度：
    只调 panel.setFixedWidth 会被 _fit 重置回默认 440，弹窗变窄、表格列被挤出滚动条）。

    scroll_body=True：把整个正文（self.body 里的全部内容）放进一个滚动区——标题和
    按钮固定，正文过长时出竖向滚动条；_fit 按所在窗口的可用高度动态限高，无论内容
    多长、窗口多矮，弹窗都不会超出屏幕被截断（旧做法是把内容直接摊进面板，长配置
    详情一屏放不下，下半截连同按钮一起看不到）。
    """

    def __init__(self, parent, width=440, scroll_body=False):
        super().__init__(parent, "", width=width)
        self._body_scroll = None
        if scroll_body:
            self._install_body_scroll()

    def _install_body_scroll(self):
        layout = self.panel.layout()
        layout.removeItem(self.body)
        self.body.deleteLater()
        scroll = _DialogBodyScroll(self.panel)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget(scroll)
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(0, 4, 0, 0)
        self.body.setSpacing(10)
        scroll.setWidget(content)
        # 原布局顺序：标题(0) → 消息(1) → 正文(2) → 间距 → 按钮行；把正文换成滚动区
        layout.insertWidget(2, scroll, 1)
        self._body_scroll = scroll

    def _fit(self):
        super()._fit()
        scroll = self._body_scroll
        if scroll is None:
            return
        margin = 24
        available = max(160, self.height() - 2 * margin)
        # 先把滚动区压到 0，量出标题+按钮+边距这些固定部分占多高
        scroll.setMaximumHeight(0)
        self.panel.adjustSize()
        fixed = self.panel.height()
        content = scroll.widget()
        body_width = max(200, self.panel.width() - 48)
        content_height = 0
        if content is not None:
            if content.hasHeightForWidth():
                content_height = max(0, content.heightForWidth(body_width))
            else:
                content_height = content.sizeHint().height()
        # 弹窗最高不超过窗口可用高度，也不超过窗口高度的 78%（长内容滚动看，不占满整屏）
        max_panel = min(available, max(320, int(self.height() * 0.78)))
        limit = max(0, max_panel - fixed)
        scroll.setFixedHeight(min(max(content_height + 4, 80), limit))
        self.panel.adjustSize()
        self.panel.move((self.width() - self.panel.width()) // 2,
                        max(margin, (self.height() - self.panel.height()) // 2))

    def tr(self, message):
        return translate_ui(message)

    def set_dialog_title(self, title):
        self.setWindowTitle(title)
        self.title_label.setText(title)

    def add_field(self, label, value):
        label_widget = QLabel(label, self.panel)
        value_widget = QLabel(str(value), self.panel)
        value_widget.setWordWrap(True)
        self.body.addWidget(label_widget)
        self.body.addWidget(value_widget)
        return value_widget


def workshop_team_slug(team):
    names = sorted((
        re.sub(r"[^A-Za-z0-9-]+", "_", get_english_char_name(name)).strip("_")
        for name in normalize_team(team)
    ), key=str.casefold)
    return "_".join(names)


def workshop_team_urls(team):
    slug = quote(workshop_team_slug(team), safe="_-")
    return tuple(url.format(slug=slug) for url in WORKSHOP_TEAM_URLS)


def workshop_team_url(team):
    return workshop_team_urls(team)[0]


def fetch_workshop_json(urls, limit):
    """并发竞速所有镜像（原始 + 加速前缀 + jsDelivr），命中本地缓存直接返回。

    旧实现是逐个源串行请求、单源超时 15 秒：国内直连 GitHub 时点开工坊要干等半分钟。
    现在把每个源展开成多个候选并发抢答，谁先给出有效 JSON 用谁；结果缓存 12 小时，
    第二次点开是毫秒级；全部失败时退回过期缓存，页面不会空。
    """
    urls = [str(url) for url in urls]
    if WORKSHOP_NET is not None:
        try:
            return WORKSHOP_NET.fetch_json(urls, limit)
        except Exception as net_error:
            logger.warning(f"char code workshop mirror race failed: {net_error}")
            raise ValueError(translate_ui(
                "Workshop data source is unavailable. The original repository is offline and no mirror responded."))
    failures = []
    for url in urls:
        logger.info(f"char code workshop request: {url}")
        try:
            with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=15) as response:
                content = response.read(limit + 1)
        except HTTPError as error:
            failures.append(f"{url}: HTTP {error.code}")
            continue
        except OSError as error:
            failures.append(f"{url}: {error}")
            continue
        if len(content) > limit:
            raise ValueError(translate_ui("Workshop response is too large."))
        try:
            return json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            failures.append(f"{url}: invalid JSON")
            continue
    logger.warning(f"char code workshop sources failed: {failures}")
    raise ValueError(translate_ui(
        "Workshop data source is unavailable. The original repository is offline and no mirror responded."))


MERGED_CACHE_KEY = "merged-teams-v1"


def _merged_cache_read():
    if WORKSHOP_NET is not None:
        try:
            return WORKSHOP_NET._cache_read(MERGED_CACHE_KEY)
        except Exception:  # noqa: BLE001
            return None
    return None


def _merged_cache_write(codes):
    if WORKSHOP_NET is not None:
        try:
            WORKSHOP_NET._cache_write(MERGED_CACHE_KEY, codes)
        except Exception:  # noqa: BLE001
            pass


def fetch_all_workshop_teams():
    """拉取全部索引源并做**并集合并**（三源**并发**请求，总耗时≈单源）。

    三个源格式完全一致（都是 ok-ww char-code CI 的 teams.json），但覆盖不同：
    coco-ww-char-code 持续更新（主源），社区快照里有 4 个队伍 / 10 份代码是
    coco 仓库没有的——按 slug 合并队伍、按文件名合并代码，谁都不丢。
    某个源失败不影响其余源；全部失败才报错。
    """
    cached = _merged_cache_read()
    if isinstance(cached, list):
        return cached

    def fetch_one(index_url):
        payload = fetch_workshop_json((index_url,), 5_000_000)
        teams = payload.get("teams") if isinstance(payload, dict) else None
        return index_url, (teams if isinstance(teams, list) else [])

    merged_codes = {}
    merged_members = {}
    failures = []
    got_any = False
    # 三个源并发抓取（v1.2.0 曾串行循环，主线程被堵 3 倍时间——实测界面未响应）
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(WORKSHOP_INDEX_URLS),
                                               thread_name_prefix="workshop-idx") as pool:
        futures = {pool.submit(fetch_one, url): url for url in WORKSHOP_INDEX_URLS}
        for future in concurrent.futures.as_completed(futures, timeout=30):
            index_url = futures[future]
            try:
                index_url, teams = future.result()
            except Exception as error:  # noqa: BLE001 - 单源失败换下一个
                logger.warning(f"char code workshop index failed: {index_url}: {error}")
                failures.append(f"{index_url}: {error}")
                continue
            got_any = True
            for team_entry in teams:
                if not isinstance(team_entry, dict):
                    continue
                slug = team_entry.get("slug") or team_entry.get("team", "")
                team_str = team_entry.get("team", "")
                members = team_entry.get("members", [])
                if slug and slug not in merged_members:
                    merged_members[slug] = members or team_str
                for code in team_entry.get("codes", []):
                    if not isinstance(code, dict):
                        continue
                    item = dict(code)
                    if not item.get("team"):
                        item["team"] = team_str
                    if not item.get("members"):
                        item["members"] = merged_members.get(slug, members)
                    key = (slug, item.get("filename") or item.get("rawUrl") or item.get("downloadUrl"))
                    # 同名代码多源都在时优先 coco 主源（持续更新、URL 最可能有效）
                    if key not in merged_codes or index_url == WORKSHOP_INDEX_URLS[0]:
                        merged_codes[key] = item
    if not got_any:
        raise ValueError(failures[0] if failures else translate_ui(
            "Workshop data source is unavailable. The original repository is offline and no mirror responded."))

    all_codes = list(merged_codes.values())
    all_codes.sort(key=lambda code: int(code.get("timestamp") or 0), reverse=True)
    _merged_cache_write(all_codes)
    return all_codes


def fetch_workshop_codes(team):
    expected_members = sorted((get_english_char_name(name) for name in normalize_team(team)), key=str.casefold)
    payload = fetch_workshop_json(workshop_team_urls(team), 2_000_000)
    if not isinstance(payload, dict) or not isinstance(payload.get("codes"), list):
        raise ValueError(translate_ui("Workshop response is invalid."))
    members = payload.get("members")
    if members is not None and sorted(members, key=str.casefold) != expected_members:
        raise ValueError(translate_ui("Workshop returned a different team."))
    codes = [code for code in payload["codes"] if isinstance(code, dict)]
    return sorted(codes, key=lambda code: int(code.get("timestamp") or 0), reverse=True)


def format_workshop_local_time(code, date_only=False):
    modified_at = code.get("modifiedAt")
    try:
        if modified_at:
            value = datetime.fromisoformat(str(modified_at).replace("Z", "+00:00")).astimezone()
        else:
            value = datetime.fromtimestamp(float(code.get("timestamp") or 0)).astimezone()
        return value.strftime("%Y-%m-%d") if date_only else value.strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError):
        return ""


class TeamSelectionDialog(TranslatedDialog):
    def __init__(self, characters, defaults, parent=None):
        super().__init__(parent, width=440, scroll_body=True)
        self.set_dialog_title(self.tr("Create Team"))
        self.body.addWidget(QLabel(self.tr("Select 3 different characters"), self.panel))
        self.combos = []
        for index in range(3):
            combo = ComboBox(parent=self.panel)
            for char_cls in characters:
                combo.addItem(self.tr(get_english_char_name(char_cls)), userData=char_cls.__name__)
            default_name = defaults[index].__name__ if index < len(defaults) else None
            default_index = combo.findData(default_name)
            combo.setCurrentIndex(default_index if default_index >= 0 else index)
            combo.currentIndexChanged.connect(self._update_create_enabled)
            self.combos.append(combo)
            self.body.addWidget(combo)
        self.ok_button.setText(self.tr("Create Team"))
        self.cancel_button.setText(self.tr("Cancel"))
        self._update_create_enabled()

    def _update_create_enabled(self):
        names = [combo.currentData() for combo in self.combos]
        self.ok_button.setEnabled(len(set(names)) == 3)

    def selected_names(self):
        return [combo.currentData() for combo in self.combos]


class VariantDeleteDialog(TranslatedDialog):
    """删除不要的存档（生效中的那份不在列表里，删不到）。"""

    def __init__(self, variants, parent=None):
        super().__init__(parent, width=460, scroll_body=True)
        self.set_dialog_title(translate_ui("Delete Archive"))
        self.body.addWidget(QLabel(translate_ui("Tick the archives to delete. The active code is not listed."), self.panel))
        self.boxes = []
        for variant in variants:
            box = QCheckBox(variant["label"], self.panel)
            self.boxes.append((variant, box))
            self.body.addWidget(box)
        self.ok_button.setText(translate_ui("Delete Archive"))
        self.cancel_button.setText(translate_ui("Cancel"))

    def selected_ids(self):
        return [variant["id"] for variant, box in self.boxes if box.isChecked()]


class ExportTeamDialog(TranslatedDialog):
    """导出队伍：名称/作者/版本/说明 + 队伍配置（场景/定位/三张角色卡）。

    team 给了（3 个类名）就按 coco-ww v4.0.18 的 TeamDetails 收配置，写进 team.json 的
    ``details`` 并把配置拼进 description（旧版 coco-ww / 工坊网页仍能读）；
    没给（调试用「Export Current」）或旧队伍读不到配置时退回旧格式（只有名称/描述/作者/版本）。
    本队 team.json 里已有 details 时预填。
    """

    def __init__(self, default_name, team=None, parent=None):
        # 整个正文在滚动区里：老式 240px 说明框+三张卡+成员行，小窗口也不会把按钮顶出屏幕
        super().__init__(parent, width=520, scroll_body=True)
        self.form_layout = self.body
        self.team = normalize_team(team) if team else ()
        self._details = None
        self._prefill = None
        self.scene_checks = {}
        self.member_rows = []
        if self.team:
            try:
                self._prefill = read_details(read_team_manifest(self.team), self.team)
            except Exception as error:  # noqa: BLE001 旧队伍没有 team.json 等，照样能导出
                logger.warning(f"read team details for export prefill failed: {error}")
        self.set_dialog_title(self.tr("Export Team"))
        self.name_edit = QLineEdit(self.panel)
        self.name_edit.setText(default_name)
        self.author_edit = QLineEdit(self.panel)
        self.version_edit = QLineEdit(self.panel)
        self.version_edit.setText("1.0.0")
        self.description_edit = QTextEdit(self.panel)
        self.description_edit.setFixedHeight(84)
        self.description_edit.setPlaceholderText(
            translate_ui("One line about this rotation\nTested: …\nReminder: …"))
        for label, field in (
            (self.tr("Name"), self.name_edit), (self.tr("Author"), self.author_edit),
            (self.tr("Version"), self.version_edit),
        ):
            self.form_layout.addWidget(QLabel(label, self.panel))
            self.form_layout.addWidget(field)
        self.form_layout.addWidget(QLabel(self.tr("Description"), self.panel))
        self.form_layout.addWidget(self.description_edit)
        self._build_details_form()
        self.ok_button.setText(self.tr("Export"))
        self.cancel_button.setText(self.tr("Cancel"))

    def _build_details_form(self):
        if not self.team:
            return
        prefill = self._prefill or {}
        self.form_layout.addWidget(QLabel(self.tr("Team Setup"), self.panel))
        scenes_widget = QWidget(self.panel)
        scenes_layout = QGridLayout(scenes_widget)
        scenes_layout.setContentsMargins(0, 0, 0, 0)
        scenes_layout.setHorizontalSpacing(8)
        chosen = set(prefill.get("scenes") or ())
        for index, scene in enumerate(SCENES):
            box = QCheckBox(translate_ui(SCENE_TEXT[scene]), scenes_widget)
            box.setChecked(scene in chosen)
            self.scene_checks[scene] = box
            scenes_layout.addWidget(box, 0, index)
        self.form_layout.addWidget(scenes_widget)
        style_row = QHBoxLayout()
        style_row.addWidget(QLabel(self.tr("Rotation type"), self.panel))
        self.style_combo = ComboBox(parent=self.panel)
        self.style_combo.addItem(translate_ui("Pick a rotation type"), userData=None)
        for style in STYLES:
            self.style_combo.addItem(translate_ui(STYLE_TEXT[style]), userData=style)
        if prefill.get("style") in STYLES:
            self.style_combo.setCurrentIndex(1 + STYLES.index(prefill["style"]))
        style_row.addWidget(self.style_combo, 1)
        self.form_layout.addLayout(style_row)
        prefill_members = {}
        order = []
        for member in prefill.get("members") or ():
            if isinstance(member, dict) and member.get("char"):
                prefill_members[member["char"]] = member
                order.append(member["char"])
        for row_index, class_name in enumerate(self.team):
            default_slot = order.index(class_name) + 1 if class_name in order else row_index + 1
            self.member_rows.append(self._build_member_row(class_name, prefill_members.get(class_name) or {}, default_slot))
        self.any_slot_check = QCheckBox(translate_ui("Any slot order"), self.panel)
        self.any_slot_check.setChecked(bool(prefill.get("any_slot")) if self._prefill else True)
        self.form_layout.addWidget(self.any_slot_check)

    def _build_member_row(self, class_name, prefill_member, default_slot):
        box = QWidget(self.panel)
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(3)
        col = 0
        slot_combo = ComboBox(parent=box)
        for slot in (1, 2, 3):
            slot_combo.addItem(translate_ui("Slot {slot}").format(slot=slot), userData=slot)
        slot_combo.setCurrentIndex(max(0, min(2, default_slot - 1)))
        grid.addWidget(slot_combo, 0, col)
        col += 1
        name_label = QLabel(self.tr(get_english_char_name(class_name)), box)
        name_label.setMinimumWidth(46)
        grid.addWidget(name_label, 0, col)
        col += 1
        form_combo = None
        if class_name == ROVER:
            form_combo = ComboBox(parent=box)
            for form in ROVER_FORMS:
                form_combo.addItem(translate_ui(_ROVER_FORM_TEXT_KEYS[form]), userData=form)
            default_form = prefill_member.get("form")
            if default_form not in ROVER_FORMS:
                default_form = guess_rover_form(self.team) or ROVER_FORMS[0]
            form_combo.setCurrentIndex(ROVER_FORMS.index(default_form))
            grid.addWidget(form_combo, 0, col)
            col += 1
        chain_combo = ComboBox(parent=box)
        for chain in range(7):
            chain_combo.addItem(str(chain), userData=chain)
        chain_combo.setToolTip(translate_ui("Chain"))
        chain_combo.setCurrentIndex(max(0, min(6, int(prefill_member.get("chain") or 0))))
        grid.addWidget(chain_combo, 0, col)
        col += 1
        weapon_combo = ComboBox(parent=box)
        weapon_combo.addItem(translate_ui("Any"), userData=WEAPON_ANY)
        if has_signature(class_name):
            weapon_combo.addItem(translate_ui("Signature"), userData=WEAPON_SIGNATURE)
        weapon_combo.addItem(translate_ui("Other"), userData=WEAPON_OTHER)
        weapon_combo.setToolTip(translate_ui("Weapon"))
        wanted_weapon = prefill_member.get("weapon")
        if wanted_weapon:
            weapon_index = weapon_combo.findData(wanted_weapon)
            if weapon_index >= 0:
                weapon_combo.setCurrentIndex(weapon_index)
        grid.addWidget(weapon_combo, 0, col)
        col += 1
        refine_combo = ComboBox(parent=box)
        for refine in range(1, 6):
            refine_combo.addItem(str(refine), userData=refine)
        refine_combo.setToolTip(translate_ui("Rank"))
        refine_value = prefill_member.get("refine")
        if isinstance(refine_value, int) and not isinstance(refine_value, bool) and 1 <= refine_value <= 5:
            refine_combo.setCurrentIndex(refine_value - 1)
        grid.addWidget(refine_combo, 0, col)
        col += 1
        er_edit = QLineEdit(box)
        er_edit.setPlaceholderText(translate_ui("Energy Regen"))
        er_edit.setMaximumWidth(70)
        if prefill_member.get("er") is not None:
            er_edit.setText(str(prefill_member["er"]))
        grid.addWidget(er_edit, 0, col)
        col += 1
        weapon_name_edit = QLineEdit(box)
        weapon_name_edit.setPlaceholderText(translate_ui("Weapon name"))
        weapon_name_edit.setText(str(prefill_member.get("weapon_name") or ""))
        grid.addWidget(weapon_name_edit, 1, 0, 1, col)
        data = {
            'char': class_name, 'slot': slot_combo, 'form': form_combo, 'chain': chain_combo,
            'weapon': weapon_combo, 'refine': refine_combo, 'er': er_edit, 'weapon_name': weapon_name_edit,
        }
        weapon_combo.currentIndexChanged.connect(lambda _index=0, row=data: self._sync_member_row(row))
        self._sync_member_row(data)
        self.form_layout.addWidget(box)
        return data

    def _sync_member_row(self, row):
        weapon = row['weapon'].currentData()
        row['refine'].setEnabled(weapon != WEAPON_ANY)
        row['weapon_name'].setEnabled(weapon == WEAPON_OTHER)

    def _collect_details(self):
        scenes = [scene for scene in SCENES if self.scene_checks[scene].isChecked()]
        any_slot = self.any_slot_check.isChecked()
        rows = []
        for data in self.member_rows:
            member = {
                'char': data['char'],
                'chain': data['chain'].currentData(),
                'weapon': data['weapon'].currentData(),
                'refine': data['refine'].currentData(),
                'weapon_name': data['weapon_name'].text().strip(),
                'er': data['er'].text().strip() or None,
            }
            if data['form'] is not None:
                member['form'] = data['form'].currentData()
            rows.append((int(data['slot'].currentData()), member))
        if not any_slot:
            rows.sort(key=lambda item: item[0])
        raw = {
            'scenes': scenes,
            'style': self.style_combo.currentData(),
            'any_slot': any_slot,
            'members': [member for _slot, member in rows],
            'notes': self.description_edit.toPlainText().strip(),
        }
        return clean_team_details(raw, self.team, need_style=True)

    def validate(self):
        values = (self.name_edit.text(), self.author_edit.text(),
                  self.version_edit.text(), self.description_edit.toPlainText())
        if not all(value.strip() for value in values):
            show_info_bar(self.window(), self.tr("All fields are required."),
                          title=self.tr("Missing Information"), error=True)
            return False
        self._details = None
        if self.member_rows:
            try:
                self._details = self._collect_details()
            except DetailsError as error:
                show_info_bar(self.window(), translate_ui(str(error)),
                              title=self.tr("Team Setup"), error=True)
                return False
        return True

    def values(self):
        description = self.description_edit.toPlainText().strip()
        if self._details is not None:
            description = compose_description(self._details, translate_ui, _details_member_name)
        return {
            "name": self.name_edit.text().strip(),
            "description": description,
            "author": self.author_edit.text().strip(),
            "version": self.version_edit.text().strip(),
            "details": self._details,
        }


class ImportTeamDialog(TranslatedDialog):
    def __init__(self, manifest, translated_team, parent=None):
        super().__init__(parent, width=560, scroll_body=True)
        self.set_dialog_title(self.tr("Import Team"))
        self.add_field(self.tr("Name"), manifest["name"])
        detail_card = _add_details_card(self, manifest)
        # 有配置卡时说明文字已在卡里，不再重复一份（原来两份叠一起把弹窗撑出屏幕）；
        # 旧包没有 details 时显示说明：固定高度的只读滚动区域，避免长说明撑开导入对话框。
        self.description_text = None
        if detail_card is None:
            self.body.addWidget(QLabel(self.tr("Description"), self.panel))
            self.description_text = QTextEdit(self.panel)
            self.description_text.setPlainText(str(manifest.get("description", "")))
            self.description_text.setReadOnly(True)
            self.description_text.setLineWrapMode(QTextEdit.WidgetWidth)
            self.description_text.setFixedHeight(220)
            self.description_text.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.description_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.body.addWidget(self.description_text)
        self.add_field(self.tr("Team"), translated_team)
        self.add_field(self.tr("Version"), manifest["version"])
        warning = QLabel(self.tr("Importing will replace the local code for this team; the previous code is kept in the archive."), self.panel)
        warning.setWordWrap(True)
        warning.setStyleSheet("color: #d13438;")
        self.body.addWidget(warning)
        self.ok_button.setText(self.tr("Confirm Import"))
        self.cancel_button.setText(self.tr("Cancel"))


class TeamInfoDialog(TranslatedDialog):
    """The team.json an import keeps, so the author's notes stay readable after importing."""

    def __init__(self, manifest, translated_team, parent=None):
        super().__init__(parent, width=560, scroll_body=True)
        self.set_dialog_title(self.tr("Team Info"))
        self.add_field(self.tr("Name"), manifest.get("name", ""))
        self.add_field(self.tr("Author"), manifest.get("author", ""))
        self.add_field(self.tr("Version"), manifest.get("version", ""))
        self.add_field(self.tr("Team"), translated_team)
        detail_card = _add_details_card(self, manifest)
        self.description_text = None
        if detail_card is None:
            self.body.addWidget(QLabel(self.tr("Description"), self.panel))
            self.description_text = QTextEdit(self.panel)
            self.description_text.setPlainText(str(manifest.get("description", "")))
            self.description_text.setReadOnly(True)
            self.description_text.setLineWrapMode(QTextEdit.WidgetWidth)
            self.description_text.setFixedHeight(260)
            self.description_text.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.description_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.body.addWidget(self.description_text)
        self.ok_button.setText(self.tr("Close"))
        self.set_cancel_visible(False)


class WorkshopDialog(TranslatedDialog):
    import_requested = Signal(object)

    WIDTH = 1100

    def __init__(self, codes, team_name=None, parent=None):
        super().__init__(parent, width=self.WIDTH)
        self.all_codes = list(codes)
        self.filtered_codes = list(codes)
        self.panel.setMinimumHeight(560)
        if team_name:
            title = self.tr("{team_name} - Team Workshop").format(team_name=team_name)
        else:
            title = self.tr("Team Workshop")
        self.set_dialog_title(title)

        filter_layout = QHBoxLayout()
        self.search_edit = QLineEdit(self.panel)
        self.search_edit.setPlaceholderText(
            self.tr("Search by team, character, author or description...")
        )
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filter)

        self.char_filter_combo = ComboBox(parent=self.panel)
        self.char_filter_combo.setMinimumWidth(160)
        self.char_filter_combo.addItem(self.tr("All Characters"), userData="")

        all_chars = set()
        for code in self.all_codes:
            for member in code.get("members", []):
                if member:
                    all_chars.add(member)

        sorted_chars = sorted(
            all_chars,
            key=lambda c: self.tr(get_english_char_name(c)).casefold(),
        )
        for char_name in sorted_chars:
            display_name = self.tr(get_english_char_name(char_name))
            self.char_filter_combo.addItem(display_name, userData=char_name)
        self.char_filter_combo.currentIndexChanged.connect(self._apply_filter)

        self.count_label = QLabel("", self.panel)

        filter_layout.addWidget(self.search_edit, 1)
        filter_layout.addWidget(QLabel(self.tr("Character:"), self.panel))
        filter_layout.addWidget(self.char_filter_combo)
        filter_layout.addWidget(self.count_label)
        self.body.addLayout(filter_layout)

        filter_layout2 = QHBoxLayout()
        filter_layout2.addWidget(QLabel(self.tr("Rotation type"), self.panel))
        self.style_filter_combo = ComboBox(parent=self.panel)
        self.style_filter_combo.setMinimumWidth(130)
        self.style_filter_combo.addItem(translate_ui("All rotations"), userData="")
        for style in STYLES:
            self.style_filter_combo.addItem(translate_ui(STYLE_TEXT[style]), userData=style)
        self.style_filter_combo.currentIndexChanged.connect(self._apply_filter)
        filter_layout2.addWidget(self.style_filter_combo)
        filter_layout2.addWidget(QLabel(self.tr("Scene"), self.panel))
        self.scene_filter_combo = ComboBox(parent=self.panel)
        self.scene_filter_combo.setMinimumWidth(140)
        self.scene_filter_combo.addItem(translate_ui("All Scenes"), userData="")
        for scene in SCENES:
            self.scene_filter_combo.addItem(translate_ui(SCENE_TEXT[scene]), userData=scene)
        self.scene_filter_combo.currentIndexChanged.connect(self._apply_filter)
        filter_layout2.addWidget(self.scene_filter_combo)
        filter_layout2.addStretch(1)
        self.body.addLayout(filter_layout2)

        self.table = QTableWidget(self.panel)
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            self.tr("Team"), self.tr("Rotation type"), self.tr("Description"), self.tr("Author"),
            self.tr("Version"), self.tr("Modified"), self.tr("Action"),
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 170)
        self.table.setColumnWidth(1, 95)
        self.table.setColumnWidth(3, 110)
        self.table.setColumnWidth(4, 75)
        self.table.setColumnWidth(5, 110)
        self.table.setColumnWidth(6, 80)
        self.table.setStyleSheet("QTableView::item { padding-left: 5px; padding-right: 5px; }")
        self.table.cellDoubleClicked.connect(self._on_row_double_clicked)

        self.body.addWidget(self.table, 1)

        self.empty_label = QLabel(self.tr("No shared code matches the search criteria."), self.panel)
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.body.addWidget(self.empty_label)
        self.empty_label.hide()

        self.ok_button.setText(self.tr("Close"))
        self.set_cancel_visible(False)
        self._apply_filter()

    def _team_display_text(self, code):
        details = read_details(code)
        if details is not None:
            return ", ".join(_details_member_name(member) for member in details["members"])
        members = code.get("members")
        if members and isinstance(members, list):
            names = [self.tr(get_english_char_name(m.strip()))
                     for m in team_display_order([m.strip() for m in members if m.strip()])]
            return ", ".join(names)
        raw_team = code.get("team", "")
        if raw_team:
            names = [self.tr(get_english_char_name(m.strip()))
                     for m in team_display_order([m.strip() for m in raw_team.split(",") if m.strip()])]
            return ", ".join(names)
        return ""

    def _team_classes(self, code):
        """这份代码的三个人(类名), 有配置的按号位排, 没有的按 主C→副C→辅助。"""
        details = read_details(code)
        if details is not None:
            return [member["char"] for member in details["members"]]
        raw = code.get("members") or str(code.get("team") or "").split(",")
        names = [str(member).strip() for member in raw if str(member).strip()]
        return team_display_order(names)

    def _team_strip(self, classes, size=WORKSHOP_HEAD_SIZE):
        """三个头像并排的小横条(工坊列表队伍列图标); 按 (类名, 尺寸, 缩放) 缓存。"""
        key = (tuple(classes), size, round(_screen_ratio(self), 3))
        cached = _STRIP_PIXMAP_CACHE.get(key)
        if cached is not None:
            return cached
        gap = 2
        ratio = _screen_ratio(self)
        pixmap = QPixmap(max(1, int((size * 3 + gap * 2) * ratio)), max(1, int(size * ratio)))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        x = 0
        for class_name in classes:
            head = team_head_pixmap(class_name, size, widget=self)
            if not head.isNull():
                painter.drawPixmap(QPointF(x, 0), head)
            x += size + gap
        painter.end()
        _STRIP_PIXMAP_CACHE[key] = pixmap
        return pixmap

    def _team_icon(self, classes):
        try:
            return QIcon(self._team_strip(classes))
        except Exception as error:  # noqa: BLE001 头像画不出来就只显示名字
            logger.debug(f"workshop team icon failed {classes}: {error}")
            return QIcon()

    def _code_tooltip(self, code, details, raw_desc):
        """悬停提示: 有配置的是卡片(头像+号位+链数+共效+武器+说明), 旧包照旧是整段原文。"""
        if details is not None:
            try:
                return _details_card_html(details, heads=True)
            except Exception as error:  # noqa: BLE001 卡片画不出来退回原文
                logger.debug(f"workshop details tooltip failed: {error}")
        return raw_desc

    def _rotation_text(self, code):
        """工坊条目上的定位（椰果/进阶/轮椅/海墟上半）；旧条目只有说明文字时留空。"""
        style = code_style(code)
        return translate_ui(STYLE_TEXT[style]) if style else ""

    def _scenes_text(self, code):
        details = read_details(code)
        scenes = details["scenes"] if details is not None else code.get("scenes") or []
        return "/".join(translate_ui(SCENE_TEXT[scene]) for scene in scenes if scene in SCENE_TEXT)

    def _apply_filter(self):
        query = self.search_edit.text().strip().lower()
        selected_char = self.char_filter_combo.currentData()
        selected_style = self.style_filter_combo.currentData()
        selected_scene = self.scene_filter_combo.currentData()

        matched = []
        for code in self.all_codes:
            if selected_char:
                members = [str(m).casefold() for m in code.get("members", [])]
                if selected_char.casefold() not in members:
                    continue
            if selected_style and code_style(code) != selected_style:
                continue
            if selected_scene:
                details = read_details(code)
                scenes = details["scenes"] if details is not None else (code.get("scenes") or [])
                if selected_scene not in scenes:
                    continue

            if query:
                name = str(code.get("name", "")).lower()
                author = str(code.get("author", "")).lower()
                description = str(code.get("description", "")).lower()
                raw_team = str(code.get("team", "")).lower()
                display_team = self._team_display_text(code).lower()
                member_names = " ".join(str(m).lower() for m in code.get("members", []))
                style = code_style(code) or ""
                detail_words = f"{style} {self._rotation_text(code)} {self._scenes_text(code)}".lower()
                search_target = f"{name} {author} {description} {raw_team} {display_team} {member_names} {detail_words}"
                if query not in search_target:
                    continue

            matched.append(code)

        self.filtered_codes = matched
        self._update_table()

    def _update_table(self):
        codes = self.filtered_codes
        count_text = self.tr("{count} configurations").format(count=len(codes))
        self.count_label.setText(count_text)

        if not codes:
            self.table.setRowCount(0)
            self.table.hide()
            self.empty_label.show()
            return

        self.empty_label.hide()
        self.table.show()
        self.table.setRowCount(len(codes))
        for row, code in enumerate(codes):
            display_team = self._team_display_text(code)
            details = read_details(code)
            raw_desc = str(code.get("description", "") or "")
            # Take only the first non-empty line for a crisp single-line preview in table
            lines = [line.strip() for line in raw_desc.splitlines() if line.strip()]
            desc = lines[0] if lines else ""
            rotation = self._rotation_text(code)
            scenes = self._scenes_text(code)
            tooltip = self._code_tooltip(code, details, raw_desc)
            values = (
                display_team,
                rotation,
                desc,
                code.get("author", ""),
                code.get("version", ""),
                format_workshop_local_time(code, date_only=True),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                if column == 0:
                    # 队伍列带三个头像(和队伍列表同一套头像); 悬停看配置卡片
                    item.setIcon(self._team_icon(self._team_classes(code)))
                    item.setToolTip(tooltip)
                if column == 1:
                    item.setToolTip(scenes)
                if column == 2:
                    # Hovering shows the configured card (avatar/slot/chain/ER/weapon/notes) or original text
                    item.setToolTip(tooltip)
                self.table.setItem(row, column, item)

            # Cell widget with container and layout to ensure button is neatly centered
            container = QWidget(self.table)
            container_layout = QHBoxLayout(container)
            container_layout.setContentsMargins(0, 2, 0, 2)
            container_layout.setAlignment(Qt.AlignCenter)
            button = Button(self.tr("Import"), variant="primary", parent=container)
            button.setFixedSize(60, 28)
            button.clicked.connect(lambda _checked=False, item=code: self.import_requested.emit(item))
            container_layout.addWidget(button)
            self.table.setCellWidget(row, 6, container)

    def _on_row_double_clicked(self, row, _col):
        if 0 <= row < len(self.filtered_codes):
            dialog = self._build_details_dialog(self.filtered_codes[row], self.window())
            if dialog.exec():
                self.import_requested.emit(dialog._code)

    def _build_details_dialog(self, code, parent):
        """双击工坊行的「配置详情」弹窗。

        字段 + 队伍配置卡 + 说明可能非常长（截图里的整屏都装不下）：整个正文放进
        整页滚动区（scroll_body=True），由 _fit 按窗口可用高度限高并出滚动条，
        底部按钮固定在屏幕内；旧实现直接摊进面板，下半截看不到也没法滚。
        """
        dialog = TranslatedDialog(parent, width=560, scroll_body=True)
        dialog._code = code
        dialog.set_dialog_title(self.tr("Configuration Details"))
        dialog.add_field(self.tr("Team"), self._team_display_text(code))
        dialog.add_field(self.tr("Name"), code.get("name", ""))
        dialog.add_field(self.tr("Author"), code.get("author", ""))
        dialog.add_field(self.tr("Version"), code.get("version", ""))
        dialog.add_field(self.tr("Modified"), format_workshop_local_time(code))
        rotation = self._rotation_text(code)
        if rotation:
            dialog.add_field(self.tr("Rotation type"), rotation)
        _add_details_card(dialog, code)

        dialog.body.addWidget(QLabel(self.tr("Description"), dialog.panel))
        desc_edit = QTextEdit(dialog.panel)
        desc_edit.setPlainText(code.get("description", "") or "")
        desc_edit.setReadOnly(True)
        desc_edit.setFixedHeight(180)
        dialog.body.addWidget(desc_edit)
        dialog.description_text = desc_edit

        dialog.ok_button.setText(self.tr("Import"))
        dialog.cancel_button.setText(self.tr("Close"))
        return dialog


class CharacterCodeTab(CustomTab):
    # 工坊数据后台加载完成 → 主线程弹窗（跨线程直接建对话框会不显示/崩）
    workshop_loaded = Signal(object, str)
    current_team_loaded = Signal(object)

    def tr(self, message):
        # CustomTab.tr() only asks the host catalogue, which knows nothing about
        # this plugin's strings; translate_ui() adds the fallback tables.
        return translate_ui(message)



    def __init__(self):
        super().__init__()
        self.current_team_loaded.connect(self._on_current_team_loaded)
        self.workshop_loaded.connect(self._finish_open_workshop)

        self.characters = self._unique_characters()
        self.char_by_name = {char_cls.__name__: char_cls for char_cls in self.characters}
        self.current_team = None
        self.current_char_cls = None
        self.current_team_row = -1
        self.current_member_index = -1
        self.clean_code = ""
        self.loading_editor = False
        self.suppress_selection_guard = False
        self.current_code_state = TEAM_CODE_STATE_NONE
        self.char_label_by_cls = self._char_labels()
        self.char_feature_index = self._load_char_feature_index()
        self.char_feature_images = {}
        self.char_source_pixmaps = {}
        self.show_char_feature_image = False

        splitter = QSplitter(Qt.Horizontal, self.view)
        splitter.setChildrenCollapsible(False)
        left = QWidget(splitter)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.addWidget(QLabel(self.tr("Teams")))
        self.team_search_edit = QLineEdit(left)
        self.team_search_edit.setPlaceholderText(self.tr("Search teams..."))
        self.team_search_edit.setClearButtonEnabled(True)
        self.team_search_edit.textChanged.connect(self._apply_team_filter)
        left_layout.addWidget(self.team_search_edit)
        self.team_list = QListWidget(left)
        self.team_list.setMinimumWidth(230)
        self.team_list.setMaximumWidth(330)
        self.team_list.setItemDelegate(TeamListDelegate(self.team_list))
        self.team_list.currentRowChanged.connect(self._team_selected)
        left_layout.addWidget(self.team_list, 1)
        self.switch_all_button = Button(translate_ui("Switch All to Built In Code"))
        self.switch_all_button.setToolTip(
            translate_ui("Switch every team between imported and built in code"))
        self.switch_all_button.clicked.connect(self._switch_all_code_mode)
        left_layout.addWidget(self.switch_all_button)
        team_buttons = QVBoxLayout()
        first_team_button_row = QHBoxLayout()
        self.create_team_button = Button(self.tr("Create Team"), icon="plus", variant="primary")
        self.create_team_button.clicked.connect(self._create_team)
        self.delete_team_button = Button(self.tr("Delete Team"), icon="trash")
        self.delete_team_button.clicked.connect(self._delete_team)
        self.workshop_button = Button(self.tr("Workshop"), icon="layers")
        self.workshop_button.clicked.connect(self._open_workshop)
        first_team_button_row.addWidget(self.create_team_button)
        first_team_button_row.addWidget(self.delete_team_button)
        second_team_button_row = QHBoxLayout()
        self.import_team_button = Button(self.tr("Import Team"), icon="download")
        self.import_team_button.clicked.connect(self._import_team)
        self.export_team_button = Button(self.tr("Export Selected"), icon="export")
        self.export_team_button.clicked.connect(self._export_team)
        second_team_button_row.addWidget(self.workshop_button)
        second_team_button_row.addWidget(self.import_team_button)
        third_team_button_row = QHBoxLayout()
        self.upload_team_button = Button(self.tr("Upload Team"), icon="github")
        self.upload_team_button.clicked.connect(self._open_upload_team)
        third_team_button_row.addWidget(self.export_team_button)
        third_team_button_row.addWidget(self.upload_team_button)
        self.export_current_button = None
        if (getattr(og, "app", None) and getattr(og.app, "config", {}).get("debug", False)
                and (Path.cwd() / ".git").is_dir()):
            self.export_current_button = Button(self.tr("Export Current"), icon="export")
            self.export_current_button.clicked.connect(self._export_current_team)
            team_buttons.addWidget(self.export_current_button)
        team_buttons.addLayout(first_team_button_row)
        team_buttons.addLayout(second_team_button_row)
        team_buttons.addLayout(third_team_button_row)
        left_layout.addLayout(team_buttons)

        right = QWidget(splitter)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        top = QHBoxLayout()
        self.char_image_label = QLabel()
        self.char_image_label.setFixedSize(52, 52)
        self.char_image_label.setAlignment(Qt.AlignCenter)
        self.member_combo = ComboBox(parent=right)
        self.member_combo.setMinimumWidth(190)
        self.member_combo.currentIndexChanged.connect(self._member_selected)
        self.team_info_button = Button(self.tr("Team Info"), icon="info")
        self.team_info_button.clicked.connect(self._show_team_info)
        self.team_info_button.hide()
        self.ask_ai_button = Button(self.tr("Ask AI"), icon="chat")
        self.ask_ai_button.clicked.connect(self._copy_ask_ai_template)
        top.addWidget(self.char_image_label)
        top.addWidget(QLabel(self.tr("Character Code")))
        top.addWidget(self.member_combo)
        top.addStretch(1)
        top.addWidget(self.team_info_button)
        top.addWidget(self.ask_ai_button)
        right_layout.addLayout(top)

        archive_row = QHBoxLayout()
        archive_row.addWidget(QLabel(self.tr("Archives"), right))
        self.variant_combo = ComboBox(parent=right)
        self.variant_combo.setMinimumWidth(220)
        self.variant_combo.activated.connect(self._variant_chosen)
        self.variant_delete_button = Button(self.tr("Delete Archive"), icon="trash")
        self.variant_delete_button.clicked.connect(self._delete_variants)
        archive_row.addWidget(self.variant_combo, 1)
        archive_row.addWidget(self.variant_delete_button)
        right_layout.addLayout(archive_row)
        self.variants = []

        self.editor = CodeEditor(right)
        self.editor.setMinimumHeight(520)
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        font = self.editor.font()
        font.setFamily("Consolas")
        font.setPointSize(10)
        self.editor.setFont(font)
        self.highlighter = PythonHighlighter(self.editor.document())
        self.editor.textChanged.connect(self._editor_text_changed)
        right_layout.addWidget(self.editor, 1)

        bottom = QHBoxLayout()
        self.status_label = QLabel("")
        self.reset_button = Button(self.tr("Reset to Built In"), icon="refresh")
        self.reset_button.clicked.connect(self._switch_code_mode)
        self.save_button = Button(self.tr("Save"), icon="check", variant="primary")
        self.save_button.clicked.connect(self._save_current)
        bottom.addWidget(self.status_label, 1)
        bottom.addWidget(self.reset_button)
        bottom.addWidget(self.save_button)
        right_layout.addLayout(bottom)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        self.add_widget(splitter, stretch=1)
        self._set_editor_enabled(False)
        normalize_custom_teams()
        self._refresh_team_list()
        theme.changed.connect(self._refresh_theme)

    def _refresh_theme(self):
        self.team_list.viewport().update()
        self._update_switch_all_button()
        self._update_code_mode_button()

    @property
    def name(self):
        return "队伍工坊"

    @property
    def icon(self):
        return icon("code")

    def _unique_characters(self):
        return sorted({info["cls"] for info in char_dict.values()},
                      key=lambda cls: get_english_char_name(cls).casefold())

    def _char_labels(self):
        result = {}
        for label, info in char_dict.items():
            result.setdefault(info["cls"], self._label_name(label))
        return result

    def _team_search_extras(self, team):
        """队伍列表搜索/悬停附加信息: (定位文字, 定位/场景词表); 旧队伍没有配置就是空。"""
        try:
            details = read_details(read_team_manifest(team))
        except Exception:  # noqa: BLE001 旧队伍/读不了也照常列出
            details = None
        if not details:
            return "", []
        style = details.get("style")
        rotation = translate_ui(STYLE_TEXT[style]) if style in STYLE_TEXT else ""
        words = [rotation, style or "", STYLE_TEXT.get(style, ""), STYLE_ZH.get(style, "")] if style else []
        scenes = details.get("scenes") or ()
        words += [translate_ui(SCENE_TEXT[scene]) for scene in scenes if scene in SCENE_TEXT]
        words += [SCENE_ZH.get(scene, "") for scene in scenes] + [scene for scene in scenes]
        return rotation, words

    def _refresh_team_list(self, selected_team=None):
        selected_team = normalize_team(selected_team) if selected_team else self.current_team
        teams = list_custom_teams()
        states = {team: team_code_state(team) for team in teams}
        self.team_list.blockSignals(True)
        self.team_list.clear()
        for team, order, names in team_list_rows(teams, lambda name: self.tr(get_english_char_name(name))):
            rotation, extra = self._team_search_extras(team)
            item = QListWidgetItem(", ".join(names))
            item.setData(Qt.UserRole, list(team))
            item.setData(TEAM_ORDER_ROLE, order)
            item.setData(TEAM_NAMES_ROLE, names)
            item.setData(TEAM_SEARCH_ROLE, " ".join(extra).strip().lower())
            self._mark_team_state(item, states[team], rotation)
            self.team_list.addItem(item)
        self._apply_team_filter()
        selected_row = self._team_row(selected_team)
        if selected_row >= 0:
            # 刚新建、导入的队伍被搜索词挡住时把搜索清掉, 不然看着像没成功
            if selected_team != self.current_team and self.team_list.item(selected_row).isHidden():
                self.team_search_edit.clear()
        elif teams:
            visible = [row for row in range(self.team_list.count()) if not self.team_list.item(row).isHidden()]
            if not visible:
                self.team_search_edit.clear()
            selected_row = visible[0] if visible else 0
        self.team_list.blockSignals(False)
        if selected_row >= 0:
            self.team_list.setCurrentRow(selected_row)
        else:
            self.current_team = None
            self.current_char_cls = None
            self.member_combo.clear()
            self._set_editor_enabled(False)
            self._update_team_info_button()
            self._refresh_variants()
        self._update_switch_all_button(states)
        self._update_code_mode_button()

    def _team_row(self, team):
        """队伍在列表里的行号, 没有就是 -1。列表按主C分组排, 和 list_custom_teams 的顺序对不上。"""
        for row in range(self.team_list.count() if team else 0):
            if normalize_team(self.team_list.item(row).data(Qt.UserRole)) == team:
                return row
        return -1

    def _apply_team_filter(self, *_args):
        """按搜索框藏掉对不上的队, 分隔线按剩下的重画; 正在编辑的队伍不受影响。
        搜索词按空格/逗号分开都要命中: 角色中英文名、定位(轮椅/进阶/…)、场景(矩阵/深塔/…)都认。"""
        query = self.team_search_edit.text()
        previous_main = None
        for row in range(self.team_list.count()):
            item = self.team_list.item(row)
            order = item.data(TEAM_ORDER_ROLE) or ()
            names = item.data(TEAM_NAMES_ROLE) or ()
            extra = [str(item.data(TEAM_SEARCH_ROLE) or "")]
            matched = team_matches_search(query, order, names, extra)
            item.setHidden(not matched)
            if matched:
                main = order[0] if order else (names[0] if names else None)
                item.setData(TEAM_GROUP_START_ROLE, previous_main not in (None, main))
                previous_main = main
        # 有没有分隔线行高不一样, 要重新排一遍
        self.team_list.scheduleDelayedItemsLayout()
        current = self.team_list.currentItem()
        if current is not None and not current.isHidden():
            self.team_list.scrollToItem(current)
        else:
            self.team_list.scrollToTop()

    @staticmethod
    def _mark_team_state(item, state, rotation=""):
        """TeamListDelegate paints the dot of the state in front of the team name."""
        item.setData(TEAM_CODE_STATE_ROLE, state)
        lines = [item.text()]
        if rotation:
            lines.append(rotation)
        lines.append(team_state_tooltip(state))
        item.setToolTip("\n".join(lines))

    def _refresh_team_state_marker(self):
        """Patch the marker of the current row after a single team switch.

        Rebuilding the whole list would drop the scroll position and re-run
        every team on disk, while this only re-reads the states once."""
        teams = list_custom_teams()
        states = {team: team_code_state(team) for team in teams}
        team = self.current_team
        row = self._team_row(team) if team in states else -1
        if row >= 0:
            self._mark_team_state(self.team_list.item(row), states[team])
        self._update_switch_all_button(states)

    def _team_selected(self, row):
        if self.suppress_selection_guard:
            return
        if not self._guard_unsaved_changes():
            self.suppress_selection_guard = True
            self.team_list.setCurrentRow(self.current_team_row)
            self.suppress_selection_guard = False
            return
        item = self.team_list.item(row)
        if item is None:
            return
        team = normalize_team(item.data(Qt.UserRole))
        # A list rebuild re-selects the same team, which must not jump back to the first member.
        member_index = max(self.current_member_index, 0) if team == self.current_team else 0
        self.current_team = team
        self.current_team_row = row
        self.member_combo.blockSignals(True)
        self.member_combo.clear()
        for class_name in team_display_order(self.current_team, self.current_team):
            self.member_combo.addItem(self.tr(get_english_char_name(class_name)), userData=class_name)
        self.member_combo.setCurrentIndex(member_index)
        self.member_combo.blockSignals(False)
        self._set_editor_enabled(True)
        self._member_selected(member_index)
        self._refresh_variants()

    def _update_team_info_button(self):
        """The author's description belongs to the imported code, so it hides while built in code
        is in effect; a team created here has none. Teams imported before code modes existed
        never got imported copies and still show it."""
        visible = self.current_team is not None and self.current_code_state != TEAM_CODE_MODE_BUILTIN
        if visible:
            visible = bool(str(read_team_manifest(self.current_team).get("description") or "").strip())
        self.team_info_button.setVisible(visible)

    def _refresh_variants(self):
        """填「存档」下拉：第一项是生效中的那份（TeamVariants.list_variants）。"""
        variants = []
        if self.current_team is not None:
            try:
                variants = list_variants(self.current_team)
            except Exception as e:  # noqa: BLE001 存档库读不了不该挡页面
                self.logger.error(f"list team variants failed: {e}")
        self.variants = variants
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for variant in variants:
            label = variant["label"] + (" · " + translate_ui("Current") if variant["active"] else "")
            self.variant_combo.addItem(label, userData=variant["id"])
        self.variant_combo.setCurrentIndex(0 if variants else -1)
        self.variant_combo.blockSignals(False)
        self.variant_combo.setEnabled(self.current_team is not None and len(variants) > 1)
        self.variant_delete_button.setEnabled(len(variants) > 1)

    def _variant_chosen(self, index):
        if index <= 0 or self.current_team is None or self.current_char_cls is None:
            self._refresh_variants()
            return
        if not self._guard_unsaved_changes() or index >= len(self.variants):
            self._refresh_variants()
            return
        team = self.current_team
        variant = self.variants[index]
        box = confirmation_dialog(
            translate_ui("Archives"),
            translate_ui("Switch to archive {label}? The current code is kept in the archive.").format(
                label=variant["label"]),
            self.window(),
        )
        box.ok_button.setText(self.tr("Switch"))
        box.cancel_button.setText(self.tr("Cancel"))
        if not box.exec():
            self._refresh_variants()
            return
        try:
            activate_variant(team, variant["id"])
            self._refresh_team_list(team)
            self._reload_live_team_code(team)
            self._load_editor_code()
            self._update_code_mode_button()
            self._refresh_variants()
            show_info_bar(self.window(), translate_ui("Switched to archive {label}.").format(label=variant["label"]),
                          title=self.tr("Success"))
            self.logger.info(f"switched team variant to {variant['id']}: {team}")
        except Exception as e:  # noqa: BLE001
            self.logger.error(f"switch team variant failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            self._refresh_variants()

    def _delete_variants(self):
        if self.current_team is None:
            return
        team = self.current_team
        stored = [variant for variant in self.variants if not variant["active"]]
        if not stored:
            show_info_bar(self.window(),
                          translate_ui("This is the active code. Switch to another archive before deleting it."),
                          title=self.tr("Delete Archive"), error=True)
            return
        dialog = VariantDeleteDialog(stored, self.window())
        try:
            if not dialog.exec():
                return
            selected = dialog.selected_ids()
        finally:
            dialog.deleteLater()
        if not selected:
            show_info_bar(self.window(), translate_ui("No archive selected."),
                          title=self.tr("Delete Archive"), error=True)
            return
        try:
            for variant_id in selected:
                delete_variant(team, variant_id)
            self._refresh_variants()
            show_info_bar(self.window(), translate_ui("Archive deleted."), title=self.tr("Success"))
        except Exception as e:  # noqa: BLE001
            self.logger.error(f"delete team variant failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)

    def _show_team_info(self):
        item = self.team_list.currentItem()
        if self.current_team is None or item is None:
            return
        TeamInfoDialog(read_team_manifest(self.current_team), item.text(), self.window()).exec()

    def _member_selected(self, index):
        if index < 0 or self.current_team is None or self.suppress_selection_guard:
            return
        if not self._guard_unsaved_changes():
            self.suppress_selection_guard = True
            self.member_combo.setCurrentIndex(self.current_member_index)
            self.suppress_selection_guard = False
            return
        self.current_char_cls = self.char_by_name.get(self.member_combo.itemData(index))
        self.current_member_index = index
        self._load_editor_code()
        self._update_char_image()
        self._update_code_mode_button()

    def _set_editor_enabled(self, enabled):
        self.editor.setReadOnly(not enabled)
        for widget in (self.member_combo, self.delete_team_button,
                       self.export_team_button, self.ask_ai_button, self.reset_button, self.save_button):
            widget.setEnabled(enabled)
        # Workshop button should always remain enabled to allow browsing & importing any team
        self.workshop_button.setEnabled(True)
        if not enabled:
            self.loading_editor = True
            self.editor.clear()
            self.loading_editor = False
            self.status_label.setText(self.tr("Create or import a team to edit character code."))
            self.reset_button.setText(self.tr("Reset to Built In"))
            self._set_switch_icon(self.reset_button, TEAM_CODE_MODE_BUILTIN)

    def _load_editor_code(self):
        if self.current_team is None or self.current_char_cls is None:
            return
        code = read_team_char_code(self.current_team, self.current_char_cls)
        self.loading_editor = True
        self.editor.setPlainText(code)
        self.clean_code = code
        self.loading_editor = False
        self.status_label.setText("")
        self._highlight_changed_lines()

    def _editor_text_changed(self):
        if self.loading_editor:
            return
        self._highlight_changed_lines()
        self.status_label.setText(self.tr("Unsaved changes") if self._has_unsaved_changes() else "")
        self._update_reset_enabled()

    def _has_unsaved_changes(self):
        return self.current_team is not None and self.editor.toPlainText() != self.clean_code

    def _confirm_discard_changes(self):
        box = confirmation_dialog(self.tr("Unsaved Changes"), self.tr("Discard unsaved character code changes?"), self.window())
        return bool(box.exec())

    def _guard_unsaved_changes(self):
        """Ask before unsaved code gets dropped and return whether to go on.

        Discarding puts the saved code back into the editor right away, so the
        reloads that follow do not ask a second time."""
        if not self._has_unsaved_changes():
            return True
        if not self._confirm_discard_changes():
            return False
        self._load_editor_code()
        return True

    def _create_team(self):
        defaults = self._detected_team()
        if len(defaults) != 3:
            defaults = self.characters[:3]
        dialog = TeamSelectionDialog(self.characters, defaults, self.window())
        if not dialog.exec():
            return
        team = normalize_team(dialog.selected_names())
        try:
            create_custom_team(team)
            self._refresh_team_list(team)
            show_info_bar(self.window(), self.tr("Team created."), title=self.tr("Success"))
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)

    def _delete_team(self):
        if self.current_team is None:
            return
        team = self.current_team
        display_team = sorted(team, key=lambda name: get_english_char_name(name).casefold())
        team_name = ", ".join(self.tr(get_english_char_name(name)) for name in display_team)
        box = confirmation_dialog(
            self.tr("Delete Team"),
            self.tr("Permanently delete the team {team}?").format(team=team_name),
            self.window(),
        )
        if not box.exec():
            return
        try:
            delete_custom_team(team)
            forget_active(team)
            self._reload_live_team_code(team)
            self.current_team = None
            self.current_char_cls = None
            self._refresh_team_list()
            show_info_bar(self.window(), self.tr("Team deleted."), title=self.tr("Success"))
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)

    def _detected_team(self):
        if self.executor is None:
            return []
        tasks = list(getattr(self.executor, "onetime_tasks", [])) + list(getattr(self.executor, "trigger_tasks", []))
        for task in tasks:
            chars = getattr(task, "chars", None)
            if not chars or len(chars) != 3 or any(char is None for char in chars):
                continue
            classes = []
            for char in chars:
                info = char_dict.get(getattr(char, "char_name", None))
                if info is None:
                    break
                classes.append(info["cls"])
            if len(classes) == 3 and len(set(classes)) == 3:
                return classes
        return []

    def _save_current(self):
        """Save the editor and return whether it was written.

        Saving always makes the whole team's current code its imported code: a
        never imported team gets its first imported code, and a team running
        built in code first confirms replacing the imported code it keeps."""
        if self.current_team is None or self.current_char_cls is None:
            return False
        team = self.current_team
        code = self.editor.toPlainText()
        codes = {self.current_char_cls.__name__: code}
        try:
            state = team_code_state(team)
            if state == TEAM_CODE_MODE_BUILTIN and not self._confirm_replace_import(team, codes):
                return False
            save_team_code_as_import(team, codes)
            reloaded = self._reload_live_team_code(team)
            self.clean_code = code
            self.status_label.setText(self.tr("Saved and reloaded"))
            message = self.tr("Team character code saved.")
            if reloaded:
                message = self.tr("Team character code saved and reloaded for the matching team.")
            if state == TEAM_CODE_STATE_NONE:
                message += " " + translate_ui("The whole team's current code is now its imported code.")
            show_info_bar(self.window(), message, title=self.tr("Success"))
            self.logger.info(f"saved team char code {self.current_char_cls.__name__} as imported code: {team}")
        except Exception as e:
            self.logger.error(f"save team char code failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            return False
        self._update_code_mode_button()
        self._refresh_team_state_marker()
        self._refresh_variants()
        return True

    def _confirm_replace_import(self, team, codes):
        changed = changed_import_members(team, codes)
        if not changed:
            return True
        names = ", ".join(self.tr(get_english_char_name(name)) for name in changed)
        box = confirmation_dialog(
            translate_ui("Replace Imported Code"),
            translate_ui("This team runs built in code. Saving makes the whole team's current code "
                         "its imported code and replaces the imported code of: {names}").format(names=names),
            self.window(),
        )
        box.ok_button.setText(self.tr("Save"))
        box.cancel_button.setText(translate_ui("Cancel"))
        return bool(box.exec())

    @staticmethod
    def _switch_all_target(states):
        """Return (target, switchable teams). Only teams owning imported code can
        switch, and they decide which way the global button points."""
        switchable = [team for team, state in states.items() if state != TEAM_CODE_STATE_NONE]
        if switchable and all(states[team] == TEAM_CODE_MODE_IMPORT for team in switchable):
            return TEAM_CODE_MODE_BUILTIN, switchable
        return TEAM_CODE_MODE_IMPORT, switchable

    @staticmethod
    def _set_switch_icon(button, target_mode):
        """Color a switch button like the dot of the state it switches to, which
        turns the two buttons into the legend for the team list dots."""
        light, dark = _state_colors(target_mode)
        button.setIcon(icon("refresh", QColor(dark if theme.is_dark() else light)))

    def _update_switch_all_button(self, states=None):
        if states is None:
            states = {team: team_code_state(team) for team in list_custom_teams()}
        target, switchable = self._switch_all_target(states)
        self._set_switch_icon(self.switch_all_button, target)
        self.switch_all_button.setText(
            translate_ui("Switch All to Built In Code") if target == TEAM_CODE_MODE_BUILTIN
            else translate_ui("Switch All to Imported Code"))
        self.switch_all_button.setEnabled(bool(switchable))

    def _update_code_mode_button(self):
        if self.current_team is None or self.current_char_cls is None:
            return
        state = team_code_state(self.current_team)
        self.current_code_state = state
        if state == TEAM_CODE_MODE_IMPORT:
            target = TEAM_CODE_MODE_BUILTIN
            self.reset_button.setText(translate_ui("Switch to Built In Code"))
        elif state == TEAM_CODE_MODE_BUILTIN:
            target = TEAM_CODE_MODE_IMPORT
            self.reset_button.setText(translate_ui("Switch to Imported Code"))
        else:
            target = TEAM_CODE_MODE_BUILTIN
            self.reset_button.setText(translate_ui("Reset to Built In"))
        self._set_switch_icon(self.reset_button, target)
        self._update_reset_enabled()
        self._update_team_info_button()

    def _update_reset_enabled(self):
        """A never imported team has nothing to switch; its button only resets the
        editor, which is pointless while the editor already holds the built in code."""
        if self.current_team is None or self.current_char_cls is None:
            return
        enabled = True
        if self.current_code_state == TEAM_CODE_STATE_NONE:
            enabled = self.editor.toPlainText() != read_builtin_char_code(self.current_char_cls)
        self.reset_button.setEnabled(enabled)

    def _settle_unsaved_changes(self):
        """Let the user save or drop unsaved editor code before a switch rewrites it.
        Returns whether the switch may go on."""
        if not self._has_unsaved_changes():
            return True
        action = self._confirm_switch_changes()
        if action == "save":
            return self._save_current()
        if action == "discard":
            self._load_editor_code()
            return True
        return False

    def _switch_all_code_mode(self):
        if not self._settle_unsaved_changes():
            return
        states = {team: team_code_state(team) for team in list_custom_teams()}
        target, switchable = self._switch_all_target(states)
        if not switchable:
            show_info_bar(self.window(), translate_ui("No team has imported code to switch."),
                          title=self.tr("Team"))
            return
        content = (translate_ui("Switch all teams to built in code?")
                   if target == TEAM_CODE_MODE_BUILTIN
                   else translate_ui("Switch all teams to imported code?"))
        box = confirmation_dialog(translate_ui("Switch All Team Code"), content, self.window())
        box.ok_button.setText(translate_ui("Switch"))
        box.cancel_button.setText(translate_ui("Cancel"))
        if not box.exec():
            return
        try:
            summary = switch_all_teams_code_mode(target)
        except Exception as e:
            self.logger.error(f"switch all teams code mode failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            return
        target_text = translate_ui("built in code") if target == TEAM_CODE_MODE_BUILTIN else translate_ui("imported code")
        for team in summary["switched"]:
            self._reload_live_team_code(team)
        self._refresh_team_list()
        if self.current_team is not None and self.current_char_cls is not None:
            self._load_editor_code()
        self.logger.info(f"switched all teams char code to {target}: {len(summary['switched'])} switched, "
                         f"{len(summary['drifted'])} drifted, {len(summary['failed'])} failed")
        parts = [translate_ui("Switched {count} teams to {target}.").format(
            count=len(summary["switched"]), target=target_text)]
        skipped = len(states) - len(switchable)
        if skipped:
            parts.append(translate_ui("Skipped {count} teams that never imported code.").format(count=skipped))
        if summary["drifted"]:
            parts.append(translate_ui(
                "Skipped {count} teams whose current code is not kept as imported code, switch them one by one."
            ).format(count=len(summary["drifted"])))
        if summary["failed"]:
            parts.append(translate_ui("Failed {count} teams.").format(count=len(summary["failed"])))
            title = translate_ui("Partially Completed") if summary["switched"] else self.tr("Error")
        else:
            title = self.tr("Success")
        show_info_bar(self.window(), " ".join(parts), title=title, error=bool(summary["failed"]))

    def _switch_code_mode(self):
        if self.current_team is None or self.current_char_cls is None:
            return
        team = self.current_team
        state = team_code_state(team)
        if state == TEAM_CODE_STATE_NONE:
            self._reset_to_builtin_code()
            return
        target = TEAM_CODE_MODE_BUILTIN if state == TEAM_CODE_MODE_IMPORT else TEAM_CODE_MODE_IMPORT
        if not self._settle_unsaved_changes():
            return
        # saving from built in code lands the team on imported code already
        if team_code_state(team) == target:
            return
        target_text = translate_ui("built in code") if target == TEAM_CODE_MODE_BUILTIN else translate_ui("imported code")
        drifted = drifted_team_members(team)
        keep_drifted = False
        if drifted:
            names = ", ".join(self.tr(get_english_char_name(name)) for name in drifted)
            action = self._confirm_switch_changes(
                translate_ui("Switch Character Code"),
                translate_ui("The current code of {names} is neither the built in nor the imported code "
                             "of this team and is lost when switching.").format(names=names),
                translate_ui("Keep as Imported Code and Switch"),
            )
            if action == "cancel":
                return
            keep_drifted = action == "save"
        else:
            content = (translate_ui("Switch the whole team to built in code?")
                       if target == TEAM_CODE_MODE_BUILTIN
                       else translate_ui("Switch the whole team to imported code?"))
            box = confirmation_dialog(translate_ui("Switch Character Code"), content, self.window())
            box.ok_button.setText(translate_ui("Switch"))
            box.cancel_button.setText(translate_ui("Cancel"))
            if not box.exec():
                return
        try:
            if keep_drifted:
                save_team_code_as_import(team, {})
            if team_code_state(team) != target:
                switch_team_code_mode(team, target)
            reloaded = self._reload_live_team_code(team)
            message = translate_ui("Switched to {target}.").format(target=target_text)
            if reloaded:
                message = translate_ui("Switched to {target} and reloaded for the matching team.").format(target=target_text)
            show_info_bar(self.window(), message, title=self.tr("Success"))
            self.logger.info(f"switched team char code to {target}: {team}")
        except Exception as e:
            self.logger.error(f"switch team char code failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
        self._load_editor_code()
        self._update_code_mode_button()
        self._refresh_team_state_marker()
        self._refresh_variants()

    def _confirm_switch_changes(self, title=None, content=None, save_text=None):
        box = confirmation_dialog(
            title or translate_ui("Unsaved Changes"),
            content or translate_ui("Save the current character code changes before switching?"),
            self.window(),
        )
        box.ok_button.setText(save_text or translate_ui("Save and Switch"))
        box.cancel_button.setText(translate_ui("Cancel"))
        discard_button = box.add_button("discard", translate_ui("Discard and Switch"))
        buttons = [box.ok_button, discard_button, box.cancel_button]
        # Size the panel for all three translated action labels.
        text_width = max(box.title_label.sizeHint().width(), box.message_label.sizeHint().width()) + 48
        button_width = max(button.sizeHint().width() for button in buttons) * len(buttons) + 96
        box._width = max(text_width, button_width)  # Dialog._fit 按 _width 定宽，只设 panel 会被重置回 440
        try:
            if box.exec():
                return "save"
            return "discard" if box.choice == "discard" else "cancel"
        finally:
            box.deleteLater()

    def _reset_to_builtin_code(self):
        """Put the built in code of the current character into the editor. Nothing
        is written; saving it afterwards works like saving any other edit."""
        if self.current_char_cls is None:
            return
        box = confirmation_dialog(
            translate_ui("Reset Character Code"),
            translate_ui("Reset this character to built in code for this team?"),
            self.window())
        if not box.exec():
            return
        self.editor.setPlainText(read_builtin_char_code(self.current_char_cls))

    def _export_team(self):
        if self.current_team is None:
            return
        self._export_team_codes(self.current_team)

    def _export_current_team(self):
        if self.executor is None:
            self._on_current_team_loaded(None)
            return
        tasks = list(getattr(self.executor, "onetime_tasks", [])) + list(getattr(self.executor, "trigger_tasks", []))
        task = next((item for item in tasks if callable(getattr(item, "load_chars", None))), None)
        if task is None:
            self._on_current_team_loaded(None)
            return
        self.export_current_button.setEnabled(False)
        try:
            job = self.executor.submit(lambda: self._load_current_team(task), name="detect current team")
            job.future.add_done_callback(self.current_team_loaded.emit)
        except Exception as e:
            self.export_current_button.setEnabled(True)
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)

    @staticmethod
    def _load_current_team(task):
        if task.next_frame() is None or not task.load_chars():
            return None
        chars = getattr(task, "chars", ())
        if len(chars) != 3 or any(char is None for char in chars):
            return None
        classes = [char_dict.get(getattr(char, "char_name", None), {}).get("cls") for char in chars]
        if None in classes or len(set(classes)) != 3:
            return None
        return normalize_team(classes)

    def _on_current_team_loaded(self, future):
        if self.export_current_button is not None:
            self.export_current_button.setEnabled(True)
        try:
            team = future.result() if future is not None else None
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            return
        if not team:
            show_info_bar(self.window(), self.tr("No current team detected."), title=self.tr("Error"), error=True)
            return
        self._export_team_codes(team, allow_builtin=True)

    def _export_team_codes(self, team, allow_builtin=False):
        if team == self.current_team and self._has_unsaved_changes():
            show_info_bar(self.window(), self.tr("Save changes before exporting."), title=self.tr("Error"), error=True)
            return
        default_name = "_".join(get_english_char_name(name).replace(" ", "_") for name in team)
        dialog = ExportTeamDialog(default_name, team, self.window())
        if not dialog.exec():
            return
        destination = QFileDialog.getExistingDirectory(self.window(), self.tr("Choose Export Folder"))
        if not destination:
            return
        try:
            path = export_custom_team(team, destination, **dialog.values(), allow_builtin=allow_builtin)
            show_info_bar(self.window(), self.tr("Team exported to {path}").format(path=path), title=self.tr("Success"))
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)

    def _import_team(self):
        if not self._guard_unsaved_changes():
            return
        archive_path, _filter = QFileDialog.getOpenFileName(
            self.window(), self.tr("Import Team"), "", self.tr("Zip files (*.zip)"))
        if not archive_path:
            return
        self._preview_and_import_archive(archive_path)

    def _open_workshop(self):
        # An import selects the imported team, so ask before anything is downloaded.
        if not self._guard_unsaved_changes():
            return
        if getattr(self, "_workshop_loading", False):
            return
        # 缓存命中（12 小时内加载过）→ 毫秒级直接弹窗
        cached = _merged_cache_read()
        if isinstance(cached, list):
            self._show_workshop_dialog(cached)
            return
        # 否则后台线程拉取（v1.2.0 在主线程同步拉三源，界面直接未响应——实测）
        self._workshop_loading = True
        show_info_bar(self.window(),
                      "正在从多个数据源加载工坊列表（首次约需 10 秒，之后走缓存秒开）……",
                      title="队伍工坊")
        threading.Thread(target=self._load_workshop_async, daemon=True).start()

    def _load_workshop_async(self):
        codes = None
        error = ""
        try:
            codes = fetch_all_workshop_teams()
        except Exception as e:  # noqa: BLE001
            error = str(e)
        # 用 Signal 回主线程——QTimer.singleShot 在无事件循环的线程里不可靠，
        # 1.2.1 的"首次点击不弹窗"就是它
        self.workshop_loaded.emit(codes, error)

    def _finish_open_workshop(self, codes, error):
        self._workshop_loading = False
        if error or not isinstance(codes, list):
            show_info_bar(self.window(), str(error), title=self.tr("Workshop Error"), error=True)
            return
        self._show_workshop_dialog(codes)

    def _show_workshop_dialog(self, codes):
        dialog = WorkshopDialog(codes, parent=self.window())
        dialog.import_requested.connect(lambda code: self._import_workshop_code(code, dialog))
        dialog.exec()

    def _workshop_download_urls(self, code):
        """索引条目的下载地址候选：rawUrl / downloadUrl（旧服务器改写到主源 raw 完整路径）+ 主源 codes/<文件名> 兜底。"""
        base = urlparse(WORKSHOP_TEAMS_ALL_URL)
        prefix = base.path.rsplit("/", 1)[0]  # /<owner>/<repo>/<branch>
        urls = []
        for key in ("rawUrl", "downloadUrl"):
            url = str(code.get(key) or "").strip()
            if not url:
                continue
            parsed = urlparse(url)
            # 旧服务器已下线：文件实际在主源仓库 codes/ 下，缺仓库/分支前缀的地址会 404
            if parsed.hostname == "okwwcharcode.ok-script.com":
                parsed = parsed._replace(scheme="https", netloc=base.netloc, path=prefix + parsed.path)
                url = parsed.geturl()
            if url not in urls:
                urls.append(url)
        filename = Path(str(code.get("filename") or "")).name
        if filename.lower().endswith(".zip"):
            fallback = f"{base.scheme}://{base.netloc}{prefix}/codes/{quote(filename)}"
            if fallback not in urls:
                urls.append(fallback)
        return filename, urls

    def _import_workshop_code(self, code, parent):
        filename, urls = self._workshop_download_urls(code)
        if WORKSHOP_NET is not None:
            urls = [url for url in urls if WORKSHOP_NET.is_allowed(url)]
        else:
            urls = [url for url in urls
                    if urlparse(url).scheme == "https" and urlparse(url).hostname in WORKSHOP_ARCHIVE_HOSTS]
        if not urls:
            show_info_bar(parent, self.tr("Workshop download URL is invalid."), title=self.tr("Error"), error=True)
            return
        try:
            if WORKSHOP_NET is not None:
                # 索引里的地址可能指向已下线仓库/旧服务器：WorkshopNet 会换仓库/换镜像并发取第一个成功的
                content = WORKSHOP_NET.fetch_bytes(urls, 20_000_000)
            else:
                content = None
                last_error = None
                for url in urls:
                    try:
                        with urlopen(Request(url, headers={"User-Agent": WORKSHOP_USER_AGENT}), timeout=30) as response:
                            content = response.read(20_000_001)
                        break
                    except Exception as error:  # noqa: BLE001 单个地址失败继续试下一个
                        last_error = error
                if content is None:
                    raise last_error or ValueError(self.tr("Workshop download URL is invalid."))
            if len(content) > 20_000_000:
                raise ValueError(self.tr("Workshop archive is too large."))
            with tempfile.TemporaryDirectory() as temp_dir:
                archive_path = Path(temp_dir) / (filename or "team.zip")
                archive_path.write_bytes(content)
                self._preview_and_import_archive(archive_path, expected_team=None)
        except Exception as e:
            show_info_bar(parent, str(e), title=self.tr("Workshop Error"), error=True)

    def _precheck_team_archive(self, info):
        """导入前用 COCO 引擎加载器干跑 + 静态属性检查队伍代码（v1.3.0）；返回 False=用户选择取消。

        自动战斗 / 刷 4C 由 COCO 引擎执行后，队伍代码加载失败只会回退内置角色并写日志，
        开打才发现宏没生效。预检缺角色/缺模块/语法/类名/继承等导入期错误，并用 AST 静态检查
        宏里 `self.<属性/方法>` 是否在基类/类内存在（旧宏调用已改名成员这类 AttributeError），
        当场提示并让用户确认是否仍然导入。
        """
        if TEAM_CODE_PRECHECK is None:
            return True
        try:
            result = TEAM_CODE_PRECHECK.check_codes(info.get("codes") or {}, info.get("team") or [])
        except Exception as error:  # noqa: BLE001 预检自身故障不能拦导入
            logger.error(f"team code precheck failed: {error}")
            return True
        status = result.get("status")
        if status == "skipped":
            logger.info(f"team code precheck skipped: {result.get('reason')}")
            return True
        if status != "issues":
            return True
        lines = "\n".join(f"- {name}.py: {message}" for name, message in result.get("issues", []))
        content = ("导入前已用 COCO 引擎试加载并静态检查队伍代码，发现以下问题：\n" + lines +
                   "\n\n导入后该队伍在自动战斗 / 刷 4C 时可能加载不了自定义代码或运行时报错"
                   "（引擎会回退内置角色，只在日志里记错误）。仍要导入吗？")
        box = Dialog(self.window(), "队伍代码预检", content, width=620)
        box.ok_button.setText("仍然导入")
        box.cancel_button.setText("取消")
        try:
            return bool(box.exec())
        finally:
            box.deleteLater()

    def _preview_and_import_archive(self, archive_path, expected_team=None):
        try:
            info = inspect_team_archive(archive_path)
            if expected_team is not None and normalize_team(info["team"]) != normalize_team(expected_team):
                raise ValueError(self.tr("The archive is for a different team."))
        except Exception as e:
            box = confirmation_dialog(translate_ui("Invalid Team Archive"), str(e), self.window())
            box.ok_button.setText(translate_ui("Close"))
            box.cancel_button.hide()
            box.exec()
            return False
        if not self._precheck_team_archive(info):
            return False
        translated_team = ", ".join(
            self.tr(name.strip()) for name in info["manifest"]["team"].split(",")
        )
        dialog = ImportTeamDialog(info["manifest"], translated_team, self.window())
        if not dialog.exec():
            return False
        try:
            # coco-ww v4.0.18：原来的代码先收进存档库（custom_team_variants），新代码生效；随时能从「存档」换回
            _variant_id, stashed = import_archive_as_active(info)
            self._refresh_team_list(info["team"])
            reloaded = self._reload_live_team_code(info["team"])
            message = self.tr("Team imported.")
            if reloaded:
                message = self.tr("Team imported and reloaded for the matching team.")
            if stashed:
                message += " " + translate_ui(
                    "The previous code was kept in the archive; switch back from the archive list.")
            show_info_bar(self.window(), message, title=self.tr("Success"))
            self.logger.info(f"imported team code as active archive {_variant_id} (stashed previous: {stashed}): {info['team']}")
            return True
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            return False

    def _reload_live_team_code(self, team):
        if self.executor is None:
            return 0
        reloaded = 0
        expected_team = normalize_team(team)
        tasks = list(getattr(self.executor, "onetime_tasks", [])) + list(getattr(self.executor, "trigger_tasks", []))
        for task in tasks:
            chars = getattr(task, "chars", None)
            if not chars or len(chars) != 3 or any(char is None for char in chars):
                continue
            infos = [char_dict.get(char.char_name) for char in chars]
            if any(info is None for info in infos):
                continue
            if normalize_team(info["cls"] for info in infos) != expected_team:
                continue
            old_types = tuple(type(char) for char in chars)
            apply_team_char_classes(task, chars)
            reloaded += sum(old is not type(char) for old, char in zip(old_types, chars))
        return reloaded

    def _highlight_changed_lines(self):
        if self.current_char_cls is None:
            self.editor.setExtraSelections([])
            return
        builtin_lines = read_builtin_char_code(self.current_char_cls).splitlines()
        current_lines = self.editor.toPlainText().splitlines()
        changed_lines = set()
        for tag, _i1, _i2, j1, j2 in difflib.SequenceMatcher(None, builtin_lines, current_lines).get_opcodes():
            if tag != "equal":
                changed_lines.update(range(j1, max(j2, j1 + 1)))
        selections = []
        highlight = QColor(255, 230, 130, 80)
        for line in sorted(changed_lines):
            block = self.editor.document().findBlockByNumber(line)
            if block.isValid():
                selection = QTextEdit.ExtraSelection()
                selection.cursor = QTextCursor(block)
                selection.format.setBackground(highlight)
                selection.format.setProperty(QTextFormat.FullWidthSelection, True)
                selections.append(selection)
        self.editor.setExtraSelections(selections)

    def _copy_ask_ai_template(self):
        if self.current_char_cls is None:
            return
        class_name = self.current_char_cls.__name__
        # This text is a prompt for an external AI, so it stays in English on
        # purpose: translated instructions make the model answer in translation.
        template = (
            f'```python\n{self.editor.toPlainText()}\n```\n\n'
            'I want to implement:\n\n'
            f'Please modify the full {class_name} character automation code above.\n\n'
            'Return only the complete modified Python code for the whole file, '
            'not a patch and not an explanation.\n'
            f'Keep the class name as {class_name}. Preserve imports that are still needed.\n\n'
            'Use this BaseChar reference while reasoning about helper methods, task APIs, '
            f'state, switching, cooldowns, and combat flow:\n{BASE_CHAR_URL}\n'
        )
        QApplication.clipboard().setText(template)
        show_info_bar(self.window(), self.tr("Ask AI template copied. Paste it into an AI chatbot."), title=self.tr("Copied"))

    def _open_upload_team(self):
        QDesktopServices.openUrl(QUrl(UPLOAD_TEAM_URL))

    def _update_char_image(self):
        self.char_image_label.clear()
        if not self.show_char_feature_image:
            return
        pixmap = self._get_char_feature_image(self.char_label_by_cls.get(self.current_char_cls))
        if pixmap is not None and not pixmap.isNull():
            self.char_image_label.setPixmap(pixmap)

    def _load_char_feature_index(self):
        feature_index = {}
        coco_path = Path("assets") / "coco_annotations.json"
        if not coco_path.exists():
            return feature_index
        try:
            data = json.loads(coco_path.read_text(encoding="utf-8"))
            image_by_id = {image["id"]: image["file_name"] for image in data.get("images", [])}
            category_by_id = {category["id"]: category["name"] for category in data.get("categories", [])}
            for annotation in data.get("annotations", []):
                name = category_by_id.get(annotation.get("category_id"))
                image_name = image_by_id.get(annotation.get("image_id"))
                bbox = annotation.get("bbox", [])
                if name and image_name and len(bbox) == 4:
                    feature_index[name] = (coco_path.parent / image_name, tuple(round(value) for value in bbox))
        except Exception as e:
            self.logger.error(f"load char feature image index failed: {e}")
        return feature_index

    def _get_char_feature_image(self, label_name):
        if not label_name:
            return None
        if label_name in self.char_feature_images:
            return self.char_feature_images[label_name]
        image_info = self.char_feature_index.get(label_name)
        if not image_info:
            return None
        image_path, (x, y, width, height) = image_info
        pixmap = self.char_source_pixmaps.get(image_path)
        if pixmap is None:
            pixmap = QPixmap(str(image_path))
            self.char_source_pixmaps[image_path] = pixmap
        if pixmap.isNull():
            return None
        image = pixmap.copy(x, y, width, height).scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.char_feature_images[label_name] = image
        return image

    @staticmethod
    def _label_name(label):
        if isinstance(label, tuple):
            label = label[0]
        return getattr(label, "value", label)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.show_char_feature_image:
            self.show_char_feature_image = True
        self._update_char_image()

    def hideEvent(self, event):
        if self._has_unsaved_changes():
            self._confirm_discard_changes()
        super().hideEvent(event)

# >>> ok-workshop extras (kept by the self-update merge)
def _install_workshop_extras():
    if TEAM_CODE_COMPAT is None:
        return
    tab_class = TEAM_CODE_COMPAT.find_tab_class(globals())
    if tab_class is not None:
        TEAM_CODE_COMPAT.load_sibling('WorkshopExtras').install(tab_class)


try:
    _install_workshop_extras()
except Exception as extras_error:  # the page still works without the update button
    Logger.get_logger(__name__).error('workshop extras install failed', extras_error)

# <<< ok-workshop extras