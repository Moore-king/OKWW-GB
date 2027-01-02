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
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QAbstractItemView, QFrame, QGridLayout, QHBoxLayout,
    QComboBox, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QScrollArea,
    QSizePolicy,
    QSplitter, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)
from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.cards import Card
from ok.ui.qt.kit.dialogs import Dialog
from ok.ui.qt.kit.feedback import show_toast
from ok.ui.qt.kit.icons import icon
from ok.ui.qt.kit.inputs import ComboBox
from ok.ui.qt.kit.labels import Label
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
    export_custom_team, get_custom_team_folder, get_english_char_name, get_team_key,
    import_custom_team, inspect_team_archive, keep_drifted_code_as_import, list_custom_teams,
    normalize_custom_teams, normalize_team, normalize_team_code, read_builtin_char_code,
    read_team_char_code, read_team_manifest, save_team_code_as_import, switch_all_teams_code_mode,
    switch_team_code_mode, team_code_state, team_runs_custom_code,
)
# coco-ww v4.0.18 队伍数据模型（v1.4.0）：定位/场景/号位 details + 同一队多份代码的存档库
from src.char.TeamDetails import (
    DETAILS_KEY, MAX_CHAIN, MAX_REFINE, MAX_WEAPON_NAME, ROVER, ROVER_FORMS, ROVER_FORM_TEXT, ROVER_FORM_ZH,
    SCENES, SCENE_GENERAL, SCENE_TEXT, SCENE_ZH, STYLES, STYLE_TEXT, STYLE_ZH, WEAPON_ANY, WEAPON_OTHER,
    WEAPON_SIGNATURE, DetailsError, bump_version, card_html, clean_details as clean_team_details, code_scenes,
    code_style,
    compose_description, guess_rover_form, has_signature, load_export_drafts, parse_legacy_description,
    read_details, rover_form_element, save_export_draft,
)
from src.char.TeamVariants import (
    activate_variant, add_variant_from_archive, delete_variant, forget_active, import_archive_as_active,
    list_variants,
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


def resolve_class_name(name):
    """工坊索引里写的是英文显示名(如 Lynae), 头像/角色类名是 Linnai: 转回类名; 认不出就原样返回。"""
    text = str(name or "").strip()
    if not text:
        return text
    key = text.casefold()
    for info in char_dict.values():
        cls_name = info["cls"].__name__
        if cls_name.casefold() == key or get_english_char_name(cls_name).casefold() == key:
            return cls_name
    return text


def team_head_pixmap(class_name, size, form=None, widget=None):
    """assets/char_heads/<类名>.png 的头像(和自动打本页同一套); 没这张图返回空图。"""
    class_name = resolve_class_name(class_name)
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


TEAM_DOT_CUSTOM = "custom"
TEAM_DOT_EDITED = "edited"


def team_dot_state(team, state):
    """圆点按实际在跑的代码画: 导入的、或者直接写在队伍目录里和内置不一样的, 都算自定义(蓝);
    只有真在跑内置代码才红。state 仍是 team_code_state 的结果, 切换按钮照旧只认它。

    内置模式下的内置代码副本比现在的内置代码旧了也跑现在的内置代码, 照样红; 副本被手改过、跑的是改过的代码才蓝。"""
    if state == TEAM_CODE_MODE_IMPORT:
        return state
    if state == TEAM_CODE_MODE_BUILTIN:
        return TEAM_DOT_EDITED if team_runs_custom_code(team) else state
    return TEAM_DOT_CUSTOM if team_runs_custom_code(team) else TEAM_CODE_MODE_BUILTIN


def team_state_tooltip(state):
    if state == TEAM_DOT_CUSTOM:
        return "自定义代码生效中（直接写在队伍目录里，没有导入副本）"
    if state == TEAM_DOT_EDITED:
        return "内置模式下改过的代码生效中"
    if state == TEAM_CODE_MODE_IMPORT:
        return translate_ui("Imported code is in effect")
    if state == TEAM_CODE_MODE_BUILTIN:
        return translate_ui("Built in code is in effect")
    return translate_ui("Never imported code, skipped by Switch All")


def run_dialog(dialog):
    """开着弹窗等它关, 返回点没点确定, 关了就销毁(和上游 CharacterCodeTab.run_dialog 同款)。"""
    try:
        return dialog.exec()
    finally:
        dialog.deleteLater()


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
            "Search characters, e.g. {name}": "搜索角色名, 比如 {name}",
            "Untagged": "未标注",
            "Pick": "选择",
            "Notes": "说明",
            "The first line shows in the workshop list": "第一行显示在工坊列表里",
            "Preview": "预览",
            "Workshop Preview": "工坊预览",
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
            "Imported": "已导入",
            "Already imported this version. Click to re-import.": "本地已导入该版本，点击可重新导入。",
            "Local team already has code ({info}). Importing will override it.": "本地已有该队伍代码（{info}），导入将覆盖。",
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
            "Imported": "已匯入",
            "Already imported this version. Click to re-import.": "本機已匯入此版本，點擊可重新匯入。",
            "Local team already has code ({info}). Importing will override it.": "本機已有該隊伍程式碼（{info}），匯入將覆蓋。",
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
            "Imported": "インポート済み",
            "Already imported this version. Click to re-import.": "このバージョンはインポート済みです。クリックして再インポートできます。",
            "Local team already has code ({info}). Importing will override it.": "このチームのコードはローカルにあります（{info}）。インポートすると上書きされます。",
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
            "Imported": "가져옴",
            "Already imported this version. Click to re-import.": "이 버전을 이미 가져왔습니다. 클릭하여 다시 가져올 수 있습니다.",
            "Local team already has code ({info}). Importing will override it.": "이 팀 코드가 이미 로컬에 있습니다({info}). 가져오면 덮어씁니다.",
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
            "Imported": "Importado",
            "Already imported this version. Click to re-import.": "Ya importaste esta versión. Haz clic para volver a importar.",
            "Local team already has code ({info}). Importing will override it.": "El equipo local ya tiene código ({info}). Importar lo sobrescribirá.",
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
        # 弹窗最高不超过窗口可用高度（上下各留 24px）: 内容放得下就按内容高, 放不下就滚动看
        max_panel = max(320, available)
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


CARD_HEAD_SIZE = 52
CARD_COMBO_STYLE = "QComboBox { padding: 0 4px 0 8px; min-height: 30px; }"


def details_card_text(details, notes_limit=None):
    return _details_card_html(details, heads=True)


def details_description(details):
    return compose_description(details, translate_ui, _details_member_name)


def details_card_label(details, parent):
    label = QLabel(parent)
    label.setTextFormat(Qt.RichText)
    label.setWordWrap(True)
    label.setText(details_card_text(details))
    return label


def details_error_text(error, team_names=None):
    message = translate_ui(error.args[0] if error.args else "")
    if error.member:
        name = (team_names or {}).get(error.member) or translate_ui(get_english_char_name(error.member))
        message = translate_ui("{name}: {message}").format(name=name, message=message)
    return message


def rover_form_button_text(form):
    """形态按钮上的字: 中文界面「光主」取「光」, 别的语言用英文首字母(悬停看全名)。"""
    full = translate_ui(ROVER_FORM_TEXT[form])
    return full[0] if full.endswith("主") else ROVER_FORM_TEXT[form][0]


class MemberCard(Card):
    """一个角色: 号位、头像、名字(漂泊者多一排形态)、命座、武器+精炼、武器名(选「其他」才有)、共效。"""

    slot_picked = Signal(object, int)

    def __init__(self, class_name, slot, prefill, parent=None):
        super().__init__(parent, look="inset")
        # 三张卡一样宽: 宽度只按布局里的份数分, 不看里面控件想要多宽
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.class_name = class_name
        self.form = prefill.get("form") if prefill.get("form") in ROVER_FORMS else None
        tr = translate_ui
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(6)

        self.slot_combo = ComboBox(parent=self)
        self.slot_combo.setStyleSheet(CARD_COMBO_STYLE)
        for index in range(3):
            self.slot_combo.addItem(tr("Slot {slot}").format(slot=index + 1), userData=index)
        self.slot_combo.setCurrentIndex(slot)
        self.slot_combo.currentIndexChanged.connect(lambda index: self.slot_picked.emit(self, index))
        self.slot_label = Label(tr("Any order"), "caption", self)
        self.slot_label.hide()
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self.slot_combo)
        top.addWidget(self.slot_label)
        top.addStretch(1)
        layout.addLayout(top)

        self.head = QLabel(self)
        self.head.setFixedSize(CARD_HEAD_SIZE, CARD_HEAD_SIZE)
        layout.addWidget(self.head, 0, Qt.AlignHCenter)
        self.name_label = Label(tr(get_english_char_name(class_name)), "strong", self)
        self.name_label.setAlignment(Qt.AlignHCenter)
        layout.addWidget(self.name_label)

        self.form_buttons = {}
        if class_name == "Rover":
            forms = QHBoxLayout()
            forms.setSpacing(4)
            forms.addStretch(1)
            group = QButtonGroup(self)
            group.setExclusive(True)
            for form in ROVER_FORMS:
                button = Button(rover_form_button_text(form), size="small")
                button.setCheckable(True)
                button.setFixedWidth(34)
                button.setToolTip(tr(ROVER_FORM_TEXT[form]))
                button.setChecked(form == self.form)
                button.clicked.connect(lambda _checked=False, value=form: self._set_form(value))
                group.addButton(button)
                forms.addWidget(button)
                self.form_buttons[form] = button
            forms.addStretch(1)
            layout.addLayout(forms)
        self._update_head()

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)

        self.chain_combo = self._combo()
        self.chain_combo.addItem(tr("Pick"), userData=None)
        for chain in range(MAX_CHAIN + 1):
            self.chain_combo.addItem(tr("C{chain}").format(chain=chain), userData=chain)
        self._select(self.chain_combo, prefill.get("chain"))

        self.weapon_combo = self._combo()
        self.weapon_combo.addItem(tr("Pick"), userData=None)
        if has_signature(class_name):
            self.weapon_combo.addItem(tr("Signature"), userData=WEAPON_SIGNATURE)
        self.weapon_combo.addItem(tr("Other"), userData=WEAPON_OTHER)
        self.weapon_combo.addItem(tr("Any"), userData=WEAPON_ANY)
        self._select(self.weapon_combo, prefill.get("weapon"))
        self.refine_combo = self._combo()
        for refine in range(1, MAX_REFINE + 1):
            self.refine_combo.addItem(tr("R{refine}").format(refine=refine), userData=refine)
        self.refine_combo.setFixedWidth(72)
        self.refine_combo.setToolTip(tr("Rank"))
        self._select(self.refine_combo, prefill.get("refine") or 1)
        weapon_row = QHBoxLayout()
        weapon_row.setSpacing(6)
        weapon_row.addWidget(self.weapon_combo, 1)
        weapon_row.addWidget(self.refine_combo)

        self.weapon_name_edit = QLineEdit(self)
        self.weapon_name_edit.setPlaceholderText(tr("Weapon name"))
        self.weapon_name_edit.setText(str(prefill.get("weapon_name") or ""))
        self.weapon_name_edit.setMaxLength(MAX_WEAPON_NAME)

        self.er_combo = self._combo()
        self.er_combo.setEditable(True)
        self.er_combo.setInsertPolicy(QComboBox.NoInsert)
        self.er_combo.addItem(tr("No requirement"))
        self.er_combo.lineEdit().setPlaceholderText("125")
        er = prefill.get("er")
        if "er" in prefill and er is None:
            self.er_combo.setCurrentIndex(0)
        else:
            self.er_combo.setCurrentIndex(-1)
            self.er_combo.setEditText("" if er is None else str(er))

        for row, (label, field) in enumerate((
                (tr("Chain"), self.chain_combo), (tr("Weapon"), weapon_row),
                (None, self.weapon_name_edit), (tr("Energy Regen"), self.er_combo))):
            if label:
                grid.addWidget(Label(label, "caption", self), row, 0)
            if isinstance(field, QHBoxLayout):
                grid.addLayout(field, row, 1)
            else:
                grid.addWidget(field, row, 1)
        layout.addLayout(grid)
        layout.addStretch(1)
        self.weapon_combo.currentIndexChanged.connect(self._sync_weapon)
        self._sync_weapon()

    def _combo(self):
        combo = ComboBox(parent=self)
        combo.setStyleSheet(CARD_COMBO_STYLE)
        return combo

    @staticmethod
    def _select(combo, value):
        index = combo.findData(value) if value is not None else 0
        combo.setCurrentIndex(max(0, index))

    def _set_form(self, form):
        self.form = form
        self._update_head()

    def _update_head(self):
        self.head.setPixmap(team_head_pixmap(self.class_name, CARD_HEAD_SIZE, self.form, self))

    def _sync_weapon(self, *_args):
        weapon = self.weapon_combo.currentData()
        self.refine_combo.setVisible(weapon in (WEAPON_SIGNATURE, WEAPON_OTHER))
        self.weapon_name_edit.setVisible(weapon == WEAPON_OTHER)

    def set_slot(self, slot):
        self.slot_combo.blockSignals(True)
        self.slot_combo.setCurrentIndex(slot)
        self.slot_combo.blockSignals(False)

    def set_any_slot(self, any_slot):
        self.slot_combo.setVisible(not any_slot)
        self.slot_label.setVisible(any_slot)

    def values(self):
        """这张卡填的; 共效空着或填的不是数字就抛 DetailsError(「不要求」要选出来, 不能空着)。"""
        text = self.er_combo.currentText().strip()
        if text == translate_ui("No requirement"):
            er = None
        elif text.isdigit():
            er = int(text)
        else:
            raise DetailsError("Energy Regen must be a number", "er", self.class_name)
        weapon = self.weapon_combo.currentData()
        values = {
            "char": self.class_name,
            "chain": self.chain_combo.currentData(),
            "weapon": weapon,
            "refine": self.refine_combo.currentData() if weapon in (WEAPON_SIGNATURE, WEAPON_OTHER) else None,
            "weapon_name": self.weapon_name_edit.text().strip(),
            "er": er,
        }
        if self.class_name == "Rover":
            values["form"] = self.form
        return values

    def display_name(self):
        if self.class_name == "Rover" and self.form:
            return translate_ui(ROVER_FORM_TEXT[self.form])
        return self.name_label.text()


class ExportTeamDialog(TranslatedDialog):
    """导出队伍: 名称/作者/版本 + 三张角色卡(卡片顺序就是号位) + 场景 + 定位 + 说明。

    prefill: {"name", "author", "version", "details"}; details 可以不全(上次导出的、本地 team.json 里的、
    旧说明里认出来的), 没认出来的项空着让作者选。"""

    def __init__(self, team, prefill, parent=None):
        # 整个正文在滚动区里: 小窗口下也能滚动看全, 按钮固定可见
        super().__init__(parent, width=720, scroll_body=True)
        tr = self.tr
        self.set_dialog_title(tr("Export Team"))
        self.team = list(normalize_team(team))
        prefill = prefill or {}
        details = prefill.get("details") or {}
        self._details = None

        basic = QGridLayout()
        basic.setHorizontalSpacing(10)
        basic.setVerticalSpacing(4)
        self.name_edit = QLineEdit(self.panel)
        self.name_edit.setText(str(prefill.get("name") or ""))
        self.author_edit = QLineEdit(self.panel)
        self.author_edit.setText(str(prefill.get("author") or ""))
        self.version_edit = QLineEdit(self.panel)
        self.version_edit.setText(str(prefill.get("version") or "1.0.0"))
        for column, (label, field) in enumerate((
                (tr("Name"), self.name_edit), (tr("Author"), self.author_edit), (tr("Version"), self.version_edit))):
            basic.addWidget(Label(label, "secondary", self.panel), 0, column)
            basic.addWidget(field, 1, column)
        basic.setColumnStretch(0, 2)
        basic.setColumnStretch(1, 1)
        basic.setColumnStretch(2, 1)
        self.body.addLayout(basic)

        header = QHBoxLayout()
        header.addWidget(Label(tr("Team Setup"), "secondary", self.panel))
        header.addStretch(1)
        self.any_slot_check = QCheckBox(tr("Any slot order"), self.panel)
        self.any_slot_check.setChecked(bool(details.get("any_slot")))
        header.addWidget(self.any_slot_check)
        self.body.addSpacing(6)
        self.body.addLayout(header)

        known = [member for member in details.get("members") or [] if isinstance(member, dict)]
        order = [member.get("char") for member in known if member.get("char") in self.team]
        order = list(dict.fromkeys(order)) + [name for name in self.team if name not in order]
        by_name = {member.get("char"): member for member in known}
        self.cards = []
        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(10)
        for slot, name in enumerate(order):
            card = MemberCard(name, slot, by_name.get(name, {}), self.panel)
            card.slot_picked.connect(self._move_card)
            self.cards.append(card)
            self.cards_layout.addWidget(card, 1)
        self.body.addLayout(self.cards_layout)
        self.any_slot_check.toggled.connect(self._sync_any_slot)
        self._sync_any_slot(self.any_slot_check.isChecked())

        self.body.addSpacing(6)
        self.body.addWidget(Label(tr("Scene"), "secondary", self.panel))
        scenes_row = QHBoxLayout()
        scenes_row.setSpacing(6)
        self.scene_buttons = {}
        chosen = set(details.get("scenes") or [])
        for scene in SCENES:
            button = Button(tr(SCENE_TEXT[scene]), size="small")
            button.setCheckable(True)
            button.setChecked(scene in chosen)
            button.toggled.connect(lambda checked, value=scene: self._on_scene(value, checked))
            self.scene_buttons[scene] = button
            scenes_row.addWidget(button)
        scenes_row.addStretch(1)
        self.body.addLayout(scenes_row)

        self.body.addSpacing(6)
        self.body.addWidget(Label(tr("Rotation type"), "secondary", self.panel))
        styles_row = QHBoxLayout()
        styles_row.setSpacing(6)
        self.style_buttons = {}
        for style in STYLES:
            button = Button(tr(STYLE_TEXT[style]), size="small")
            button.setCheckable(True)
            button.setChecked(style == details.get("style"))
            button.toggled.connect(lambda checked, value=style: self._on_style(value, checked))
            self.style_buttons[style] = button
            styles_row.addWidget(button)
        styles_row.addStretch(1)
        self.body.addLayout(styles_row)

        self.body.addSpacing(6)
        notes_header = QHBoxLayout()
        notes_header.addWidget(Label(tr("Notes"), "secondary", self.panel))
        notes_header.addWidget(Label(tr("The first line shows in the workshop list"), "caption", self.panel))
        notes_header.addStretch(1)
        self.body.addLayout(notes_header)
        self.notes_edit = QPlainTextEdit(self.panel)
        self.notes_edit.setPlaceholderText(tr("One line about this rotation\nTested: …\nReminder: …"))
        self.notes_edit.setPlainText(str(details.get("notes") or ""))
        self.notes_edit.setFixedHeight(96)
        self.body.addWidget(self.notes_edit)

        self.preview_button = Button(tr("Preview"), variant="subtle", parent=self.panel)
        self.preview_button.clicked.connect(self._preview)
        self._buttons.insertWidget(0, self.preview_button)
        self.ok_button.setText(tr("Export"))
        self.cancel_button.setText(tr("Cancel"))

    # ---- 号位 / 场景 / 定位 ----

    def _move_card(self, card, slot):
        """一张卡选了别的号位: 和那个号位上的卡对调。"""
        current = self.cards.index(card)
        if slot == current or not 0 <= slot < len(self.cards):
            return
        self.cards[current], self.cards[slot] = self.cards[slot], self.cards[current]
        for index, item in enumerate(self.cards):
            self.cards_layout.removeWidget(item)
            item.set_slot(index)
        for item in self.cards:
            self.cards_layout.addWidget(item, 1)

    def _sync_any_slot(self, any_slot):
        for card in self.cards:
            card.set_any_slot(any_slot)

    def _on_scene(self, scene, checked):
        """「通用」和具体场景不同时选。"""
        if not checked:
            return
        others = [key for key in SCENES if key != scene] if scene == SCENE_GENERAL else [SCENE_GENERAL]
        for key in others:
            button = self.scene_buttons[key]
            if button.isChecked():
                button.blockSignals(True)
                button.setChecked(False)
                button.blockSignals(False)

    def _on_style(self, style, checked):
        """定位只能选一个。"""
        if not checked:
            return
        for key, button in self.style_buttons.items():
            if key != style and button.isChecked():
                button.blockSignals(True)
                button.setChecked(False)
                button.blockSignals(False)

    # ---- 校验 / 结果 ----

    def _collect(self):
        return {
            "scenes": [scene for scene in SCENES if self.scene_buttons[scene].isChecked()],
            "style": next((style for style in STYLES if self.style_buttons[style].isChecked()), None),
            "any_slot": self.any_slot_check.isChecked(),
            "members": [card.values() for card in self.cards],
            "notes": self.notes_edit.toPlainText(),
        }

    def _checked_details(self):
        """填全了返回整理好的 details, 没填全提示一句返回 None。"""
        try:
            return clean_team_details(self._collect(), self.team, need_style=True)
        except DetailsError as e:
            names = {card.class_name: card.display_name() for card in self.cards}
            show_info_bar(self.window(), details_error_text(e, names),
                          title=self.tr("Missing Information"), error=True)
            return None

    def validate(self):
        values = (self.name_edit.text(), self.author_edit.text(), self.version_edit.text())
        if not all(value.strip() for value in values):
            show_info_bar(self.window(), self.tr("All fields are required."),
                          title=self.tr("Missing Information"), error=True)
            return False
        self._details = self._checked_details()
        return self._details is not None

    def _preview(self):
        details = self._checked_details()
        if details is None:
            return
        dialog = TranslatedDialog(self.window(), width=560, scroll_body=True)
        dialog.set_dialog_title(self.tr("Workshop Preview"))
        dialog.body.addWidget(details_card_label(details, dialog.panel))
        dialog.ok_button.setText(self.tr("Close"))
        dialog.set_cancel_visible(False)
        run_dialog(dialog)

    def values(self):
        details = self._details or clean_team_details(self._collect(), self.team, need_style=True)
        return {
            "name": self.name_edit.text().strip(),
            "description": details_description(details),
            "author": self.author_edit.text().strip(),
            "version": self.version_edit.text().strip(),
            "details": details,
        }


class ImportTeamDialog(TranslatedDialog):
    def __init__(self, manifest, translated_team, parent=None):
        super().__init__(parent, width=560, scroll_body=True)
        self.set_dialog_title(self.tr("Import Team"))
        self.add_field(self.tr("Name"), manifest["name"])
        details = read_details(manifest)
        self.description_text = None
        if details is not None:
            # 新版导出窗口填了配置的: 和工坊悬停一样的卡片
            self.body.addWidget(details_card_label(details, self.panel))
        else:
            # Description: 固定高度的只读滚动区域，避免长说明撑开导入对话框。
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

    def __init__(self, manifest, translated_team, parent=None, details=None):
        """details: 调用方找好的配置(本地 team.json 没存时借工坊里同一份的); 不给就只看 manifest 自己的。"""
        super().__init__(parent, width=560, scroll_body=True)
        self.set_dialog_title(self.tr("Team Info"))
        self.add_field(self.tr("Name"), manifest.get("name", ""))
        self.add_field(self.tr("Author"), manifest.get("author", ""))
        self.add_field(self.tr("Version"), manifest.get("version", ""))
        self.add_field(self.tr("Team"), translated_team)
        self.description_text = None
        if details is None:
            details = read_details(manifest)
        if details is not None:
            self.body.addWidget(details_card_label(details, self.panel))
        else:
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


def self_named(name, class_names):
    """team.json 里作者自己起的名字; 只是三个英文名拼起来的(老版本自动填的)返回空。"""
    name = str(name or "").strip()
    members = {get_english_char_name(cls).casefold().replace(" ", "") for cls in class_names}
    members |= {str(cls).casefold() for cls in class_names}
    tokens = [token.casefold() for token in re.split(r"[\s,，_、]+", name) if token]
    if not tokens or all(token in members for token in tokens):
        return ""
    return name


def workshop_code_members(code):
    """工坊索引里一条代码的队伍成员(英文显示名, 小写排序), 用来和本地队伍对上号。"""
    members = code.get("members")
    if not isinstance(members, list) or not members:
        members = str(code.get("team") or "").split(",")
    return sorted(str(member).strip().casefold() for member in members if str(member).strip())


def team_workshop_members(team):
    return sorted(get_english_char_name(name).casefold() for name in normalize_team(team))


WORKSHOP_HEAD_SIZE = 26
WORKSHOP_UNTAGGED = "untagged"


def local_team_import_status(code, team_classes):
    """Compare a workshop code against the local imported team (custom_teams/<key>/team.json).

    Returns ``(exact_match, local_info)``: exact when version matches (case-insensitive,
    optional leading v) and author matches when both sides have one; ``local_info`` is
    ``"v<version> <author>"`` for the overwrite tooltip.
    """
    try:
        if len(team_classes) != 3:
            return False, None
        folder = get_custom_team_folder(team_classes)
        if not (folder / "team.json").is_file():
            return False, None
        manifest = read_team_manifest(team_classes)
    except Exception:  # noqa: BLE001 本地队伍目录读不到时不做标注
        return False, None
    if not isinstance(manifest, dict):
        return False, None
    local_author = str(manifest.get("author") or "").strip()
    local_version = str(manifest.get("version") or "").strip()
    code_author = str(code.get("author") or "").strip()
    code_version = str(code.get("version") or "").strip()

    def _norm_version(value):
        return value.casefold().lstrip("v")

    exact = bool(
        local_version and code_version
        and _norm_version(local_version) == _norm_version(code_version)
        and (not local_author or not code_author or local_author.casefold() == code_author.casefold())
    )
    parts = [p for p in (f"v{local_version}" if local_version else "", local_author) if p]
    return exact, (" ".join(parts) or None)


class WorkshopDialog(TranslatedDialog):
    import_requested = Signal(object)

    def __init__(self, codes, team_name=None, parent=None, team=None):
        super().__init__(parent, width=1100)
        self.all_codes = list(codes)
        self.filtered_codes = list(codes)
        # 新版导出窗口填的配置(场景/号位/样本/共效), 旧包没有
        self._details = {id(code): read_details(code) for code in self.all_codes if isinstance(code, dict)}
        # 页签里选中的队伍: 工坊里有这支队伍的代码时默认只看它, 不用每次再搜
        self.team_members = team_workshop_members(team) if team else None
        self.team_only_check = None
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

        self.scene_filter_combo = ComboBox(parent=self.panel)
        self.scene_filter_combo.setMinimumWidth(120)
        self.scene_filter_combo.addItem(self.tr("All Scenes"), userData="")
        for scene in SCENES:
            self.scene_filter_combo.addItem(self.tr(SCENE_TEXT[scene]), userData=scene)
        self.scene_filter_combo.addItem(self.tr("Untagged"), userData=WORKSHOP_UNTAGGED)
        self.scene_filter_combo.currentIndexChanged.connect(self._apply_filter)

        self.count_label = QLabel("", self.panel)

        filter_layout.addWidget(self.search_edit, 1)
        if self.team_members:
            same_team = sum(workshop_code_members(code) == self.team_members for code in self.all_codes)
            self.team_only_check = QCheckBox(f"只看当前队伍({same_team})", self.panel)
            self.team_only_check.setChecked(same_team > 0)
            self.team_only_check.setEnabled(same_team > 0)
            self.team_only_check.toggled.connect(self._apply_filter)
            filter_layout.addWidget(self.team_only_check)
        filter_layout.addWidget(QLabel(self.tr("Character:"), self.panel))
        filter_layout.addWidget(self.char_filter_combo)
        filter_layout.addWidget(self.scene_filter_combo)
        filter_layout.addWidget(self.count_label)
        self.body.addLayout(filter_layout)

        self.table = QTableWidget(self.panel)
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            self.tr("Team"), self.tr("Scene"), self.tr("Rotation type"), self.tr("Description"), self.tr("Author"),
            self.tr("Version"), self.tr("Modified"), self.tr("Action"),
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setIconSize(QSize(WORKSHOP_HEAD_SIZE * 3 + 4, WORKSHOP_HEAD_SIZE))
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for column, mode in enumerate((QHeaderView.Interactive, QHeaderView.Interactive, QHeaderView.Interactive,
                                       QHeaderView.Stretch, QHeaderView.Interactive, QHeaderView.Interactive,
                                       QHeaderView.Interactive, QHeaderView.Fixed)):
            header.setSectionResizeMode(column, mode)
        for column, width in ((0, 250), (1, 110), (2, 90), (4, 110), (5, 70), (6, 100), (7, 80)):
            self.table.setColumnWidth(column, width)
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

    def _code_details(self, code):
        return self._details.get(id(code))

    def _team_classes(self, code):
        """这份代码的三个人(类名), 有配置的按号位排, 没有的按 主C→副C→辅助。"""
        details = self._code_details(code)
        if details is not None:
            return [member["char"] for member in details["members"]]
        raw = code.get("members") or str(code.get("team") or "").split(",")
        names = [resolve_class_name(member) for member in raw if str(member).strip()]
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

    def _team_icon(self, code, classes):
        try:
            return self._team_icon_from_classes(classes)
        except Exception as error:  # noqa: BLE001 头像画不出来就只显示名字
            logger.debug(f"workshop team icon failed {classes}: {error}")
            return QIcon()

    def _team_icon_from_classes(self, classes):
        return QIcon(self._team_strip(classes, WORKSHOP_HEAD_SIZE))

    def _team_display_text(self, code):
        details = self._code_details(code)
        if details is not None:
            return ", ".join(_details_member_name(member) for member in details["members"])
        members = code.get("members")
        if members and isinstance(members, list):
            names = [self.tr(get_english_char_name(m))
                     for m in team_display_order([m.strip() for m in members if m.strip()])]
            return ", ".join(names)
        raw_team = code.get("team", "")
        if raw_team:
            names = [self.tr(get_english_char_name(m))
                     for m in team_display_order([m.strip() for m in raw_team.split(",") if m.strip()])]
            return ", ".join(names)
        return ""

    def _apply_filter(self):
        query = self.search_edit.text().strip().lower()
        selected_char = self.char_filter_combo.currentData()
        team_only = self.team_only_check is not None and self.team_only_check.isChecked()
        selected_scene = self.scene_filter_combo.currentData()

        matched = []
        for code in self.all_codes:
            if team_only and workshop_code_members(code) != self.team_members:
                continue
            if selected_char:
                members = [str(m).casefold() for m in code.get("members", [])]
                if selected_char.casefold() not in members:
                    continue
            if selected_scene:
                scenes = code_scenes(code, self._code_details(code))
                if selected_scene == WORKSHOP_UNTAGGED:
                    if scenes:
                        continue
                elif selected_scene not in scenes and SCENE_GENERAL not in scenes:
                    continue

            if query:
                name = str(code.get("name", "")).lower()
                author = str(code.get("author", "")).lower()
                description = str(code.get("description", "")).lower()
                raw_team = str(code.get("team", "")).lower()
                display_team = self._team_display_text(code).lower()
                member_names = " ".join(str(m).lower() for m in code.get("members", []))
                style = code_style(code) or ""
                detail_words = f"{style} {translate_ui(STYLE_TEXT[style]) if style else ''} " \
                               f"{translate_ui(STYLE_ZH[style]) if style else ''} " \
                               f"{self._scenes_text(code)} {self._rotation_text(code)}".lower()
                search_target = (f"{name} {author} {description} {raw_team} {display_team} "
                                 f"{member_names} {detail_words}")
                if query not in search_target:
                    continue

            matched.append(code)

        self.filtered_codes = matched
        self._update_table()

    def _rotation_text(self, code):
        """定位（椰果/进阶/轮椅/海墟上半）；旧条目只有说明文字时返回空。"""
        style = code_style(code)
        return translate_ui(STYLE_TEXT[style]) if style else ""

    def _scenes_text(self, code):
        scenes = code_scenes(code, self._code_details(code))
        return "/".join(translate_ui(SCENE_TEXT[scene]) for scene in scenes if scene in SCENE_TEXT)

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
            details = self._code_details(code)
            raw_desc = str(code.get("description", "") or "")
            # Take only the first non-empty line for a crisp single-line preview in table
            lines = [line.strip() for line in raw_desc.splitlines() if line.strip()]
            desc = lines[0] if lines else ""
            scenes = "/".join(self.tr(SCENE_TEXT[scene]) for scene in code_scenes(code, details)) or "—"
            style = code_style(code)
            style = self.tr(STYLE_TEXT[style]) if style else "—"
            # 悬停: 有配置的是卡片(头像+号位+链数+共效+武器+说明), 旧包照旧是整段原文
            tooltip = details_card_text(details) if details is not None else raw_desc
            values = (
                display_team,
                scenes,
                style,
                desc,
                code.get("author", ""),
                code.get("version", ""),
                format_workshop_local_time(code, date_only=True),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                if column == 0:
                    item.setIcon(self._team_icon(code, self._team_classes(code)))
                if column in (0, 1, 2, 3):
                    item.setToolTip(tooltip)
                self.table.setItem(row, column, item)

            # Cell widget with container and layout to ensure button is neatly centered
            container = QWidget(self.table)
            container_layout = QHBoxLayout(container)
            container_layout.setContentsMargins(0, 2, 0, 2)
            container_layout.setAlignment(Qt.AlignCenter)
            exact_imported, local_info = local_team_import_status(code, self._team_classes(code))
            btn_text = self.tr("Imported") if exact_imported else self.tr("Import")
            btn_variant = "secondary" if exact_imported else "primary"
            button = Button(btn_text, variant=btn_variant, parent=container)
            button.setFixedSize(66, 28)
            if exact_imported:
                button.setToolTip(self.tr("Already imported this version. Click to re-import."))
            elif local_info:
                button.setToolTip(self.tr(
                    "Local team already has code ({info}). Importing will override it.").format(info=local_info))
            button.clicked.connect(lambda _checked=False, item=code: self.import_requested.emit(item))
            container_layout.addWidget(button)
            self.table.setCellWidget(row, 7, container)

    def refresh_import_status(self):
        """导入成功后刷新列表按钮的「已导入 / 将覆盖」标注。"""
        self._apply_filter()

    def _on_row_double_clicked(self, row, _col):
        if 0 <= row < len(self.filtered_codes):
            dialog = self._build_details_dialog(self.filtered_codes[row], self.window())
            if dialog.exec():
                self.import_requested.emit(dialog._code)

    def _build_details_dialog(self, code, parent):
        """双击工坊行的「配置详情」弹窗。

        字段 + 队伍配置卡片 + 说明可能非常长: 整个正文放进整页滚动区（scroll_body=True），
        由 _fit 按窗口可用高度限高并出滚动条，底部按钮固定在屏幕内。"""
        dialog = TranslatedDialog(parent, width=560, scroll_body=True)
        dialog._code = code
        dialog.set_dialog_title(self.tr("Configuration Details"))
        dialog.add_field(self.tr("Team"), self._team_display_text(code))
        dialog.add_field(self.tr("Name"), code.get("name", ""))
        dialog.add_field(self.tr("Author"), code.get("author", ""))
        dialog.add_field(self.tr("Version"), code.get("version", ""))
        dialog.add_field(self.tr("Modified"), format_workshop_local_time(code))
        details = self._code_details(code)
        if details is not None:
            dialog.body.addWidget(details_card_label(details, dialog.panel))
        else:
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
    background_done = Signal(object, object, object)

    def tr(self, message):
        # CustomTab.tr() only asks the host catalogue, which knows nothing about
        # this plugin's strings; translate_ui() adds the fallback tables.
        return translate_ui(message)



    def __init__(self):
        super().__init__()
        self.current_team_loaded.connect(self._on_current_team_loaded)
        self.background_done.connect(self._on_background_done)
        self.workshop_busy = False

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
        self.team_search_edit.setPlaceholderText(
            translate_ui("Search characters, e.g. {name}").format(name=self.tr(get_english_char_name("Mornye"))))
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
        # 六个按钮排成 3 行 2 列的等宽格子, 宽度跟着左栏走
        team_buttons = QGridLayout()
        team_buttons.setColumnStretch(0, 1)
        team_buttons.setColumnStretch(1, 1)
        self.create_team_button = Button(self.tr("Create Team"), icon="plus", variant="primary")
        self.create_team_button.clicked.connect(self._create_team)
        self.delete_team_button = Button(self.tr("Delete Team"), icon="trash")
        self.delete_team_button.clicked.connect(self._delete_team)
        self.workshop_button = Button(self.tr("Workshop"), icon="layers")
        self.workshop_button.clicked.connect(self._open_workshop)
        self.import_team_button = Button(self.tr("Import Team"), icon="download")
        self.import_team_button.clicked.connect(self._import_team)
        self.export_team_button = Button(self.tr("Export Selected"), icon="export")
        self.export_team_button.clicked.connect(self._export_team)
        self.upload_team_button = Button(self.tr("Upload Team"), icon="github")
        self.upload_team_button.clicked.connect(self._open_upload_team)
        grid_buttons = (
            self.create_team_button, self.delete_team_button,
            self.workshop_button, self.import_team_button,
            self.export_team_button, self.upload_team_button,
        )
        for index, button in enumerate(grid_buttons):
            # 宽度不看各自的字数, 只按格子平分, 六个才会一样大
            button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            team_buttons.addWidget(button, 1 + index // 2, index % 2)
        # 左栏至少留出两个最宽按钮的位置, 字不会被截
        # 这时候主题样式还没套上, 量出来的宽度比实际显示的(粗体字、内边距)小, 每个再留 12 的余量
        widest = max(button.sizeHint().width() for button in grid_buttons) + 12
        buttons_width = 2 * widest + max(team_buttons.horizontalSpacing(), 6)
        self.team_list.setMinimumWidth(max(230, buttons_width))
        self.team_list.setMaximumWidth(max(330, buttons_width))
        self.team_search_edit.setMaximumWidth(self.team_list.maximumWidth())
        self.switch_all_button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.export_current_button = None
        if (getattr(og, "app", None) and getattr(og.app, "config", {}).get("debug", False)
                and (Path.cwd() / ".git").is_dir()):
            self.export_current_button = Button(self.tr("Export Current"), icon="export")
            self.export_current_button.clicked.connect(self._export_current_team)
            team_buttons.addWidget(self.export_current_button, 0, 0, 1, 2)
        left_layout.addLayout(team_buttons)

        right = QWidget(splitter)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        top = QHBoxLayout()
        self.char_image_label = QLabel()
        self.char_image_label.setFixedSize(52, 52)
        self.char_image_label.setAlignment(Qt.AlignCenter)
        self.member_combo = ComboBox(parent=right)
        # 窗口缩到最小时这一行也要放得下: 两个下拉都允许被压窄, 不按内容撑宽
        self.member_combo.setSizeAdjustPolicy(ComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.member_combo.setMinimumContentsLength(4)
        self.member_combo.setMinimumWidth(120)
        self.member_combo.setMaximumWidth(200)
        self.member_combo.currentIndexChanged.connect(self._member_selected)
        self.team_info_button = Button(self.tr("Team Info"), icon="info")
        self.team_info_button.clicked.connect(self._show_team_info)
        self.team_info_button.hide()
        # 同一支队伍的多份代码: 下拉里选哪份就换成哪份, 当前那份自动收回存档库
        # 顶栏从左到右: 选角色 / 选存档(占掉剩余宽度) / 删存档 / 拉取 / 队伍说明, 右边缘和下面的保存按钮对齐
        self.variant_combo = ComboBox(parent=right)
        # 存档名很长, 不能让它把整行撑出窗口: 宽度跟着窗口走, 放不下就截断, 全名看悬停提示
        self.variant_combo.setSizeAdjustPolicy(ComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.variant_combo.setMinimumContentsLength(4)
        self.variant_combo.setMinimumWidth(110)
        self.variant_combo.setToolTip("这支队伍存着的几份代码, 选一份立刻换过去; 现在这份会自动存起来, 随时能换回")
        self.variant_combo.currentIndexChanged.connect(self._variant_selected)
        self.fetch_variants_button = Button("拉取同队", icon="download")
        self.fetch_variants_button.setToolTip("把工坊里这支队伍的所有代码一次下到存档里, 之后在左边的下拉里直接换")
        self.fetch_variants_button.clicked.connect(self._fetch_team_variants)
        self.delete_variant_button = Button("", icon="trash")
        self.delete_variant_button.setToolTip("删除不要的存档")
        self.delete_variant_button.clicked.connect(self._delete_variants)
        self.ask_ai_button = Button(self.tr("Ask AI"), icon="chat")
        self.ask_ai_button.clicked.connect(self._copy_ask_ai_template)
        self.ask_ai_button.setToolTip(self.tr("Copy a template asking AI to write a team macro"))
        top.addWidget(self.char_image_label)
        top.addWidget(self.member_combo)
        top.addWidget(QLabel("存档"))
        top.addWidget(self.variant_combo, 1)
        top.addWidget(self.delete_variant_button)
        top.addWidget(self.fetch_variants_button)
        top.addWidget(self.team_info_button)
        top.addWidget(self.ask_ai_button)
        right_layout.addLayout(top)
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
            self._mark_team_state(item, team_dot_state(team, states[team]), rotation)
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
            self._mark_team_state(self.team_list.item(row), team_dot_state(team, states[team]))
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
        """重填存档下拉; 第一项永远是生效中的那份。"""
        variants = []
        if self.current_team is not None:
            try:
                variants = list_variants(self.current_team)
            except Exception as e:
                self.logger.error(f"list team variants failed: {e}")
        self.variants = variants
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for variant in variants:
            self.variant_combo.addItem(variant["label"], userData=variant["id"])
        self.variant_combo.setCurrentIndex(0 if variants else -1)
        self.variant_combo.blockSignals(False)
        self.variant_combo.setToolTip(
            (f"现在生效: {variants[0]['label']}\n" if variants else "")
            + "这支队伍存着的几份代码, 选一份立刻换过去; 现在这份会自动存起来, 随时能换回")
        has_team = self.current_team is not None
        self.variant_combo.setEnabled(has_team and len(variants) > 1)
        if hasattr(self, "fetch_variants_button"):
            self.fetch_variants_button.setEnabled(has_team and not self.workshop_busy)
        if hasattr(self, "delete_variant_button"):
            self.delete_variant_button.setEnabled(len(variants) > 1)

    def _variant_selected(self, index):
        if index <= 0 or self.current_team is None:
            return
        team = self.current_team
        variant_id = self.variant_combo.itemData(index)
        label = self.variant_combo.itemText(index)
        if not self._guard_unsaved_changes():
            self._refresh_variants()
            return
        try:
            activate_variant(team, variant_id)
        except Exception as e:
            self.logger.error(f"switch team variant failed: {e}")
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            self._refresh_variants()
            return
        self._refresh_team_list(team)
        reloaded = self._reload_live_team_code(team)
        message = f"已换成「{label}」, 原来那份已存进存档。"
        if reloaded:
            message += "当前队伍已重新加载。"
        show_info_bar(self.window(), message, title=self.tr("Success"))

    def _delete_variants(self):
        if self.current_team is None:
            return
        team = self.current_team
        stored = [variant for variant in list_variants(team) if not variant["active"]]
        if not stored:
            return
        dialog = VariantDeleteDialog(stored, self.window())
        try:
            if not dialog.exec():
                return
            selected = dialog.selected_ids()
        finally:
            dialog.deleteLater()
        deleted = 0
        try:
            for variant_id in selected:
                delete_variant(team, variant_id)
                deleted += 1
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
        self._refresh_variants()
        if deleted:
            show_info_bar(self.window(), f"删掉了 {deleted} 份存档。", title=self.tr("Success"))

    def _run_in_background(self, work, done):
        """联网的活放后台线程, 界面不卡; done(结果, 异常) 回到界面线程执行。"""
        def runner():
            try:
                result, error = work(), None
            except Exception as e:
                result, error = None, e
            self.background_done.emit(done, result, error)

        threading.Thread(target=runner, name="char_code_workshop", daemon=True).start()

    @staticmethod
    def _on_background_done(done, result, error):
        done(result, error)

    def _set_workshop_busy(self, busy):
        self.workshop_busy = busy
        self.workshop_button.setEnabled(not busy)
        self.workshop_button.setText("连接中…" if busy else self.tr("Workshop"))
        if hasattr(self, "fetch_variants_button"):
            self.fetch_variants_button.setEnabled(not busy and self.current_team is not None)
            self.fetch_variants_button.setText("下载中…" if busy else "拉取同队")

    def _fetch_team_variants(self):
        if self.current_team is None or self.workshop_busy:
            return
        team = self.current_team
        members = team_workshop_members(team)

        def work():
            codes = [code for code in fetch_all_workshop_teams() if workshop_code_members(code) == members]
            infos, failed = [], []
            for code in codes:
                try:
                    info = self._download_workshop_info(code)
                    if normalize_team(info["team"]) != team:
                        raise ValueError("压缩包里不是这支队伍")
                    infos.append(info)
                except Exception as e:
                    logger.warning(f"fetch workshop variant {code.get('filename')} failed: {e}")
                    failed.append(str(code.get("filename") or code.get("name") or "?"))
            return infos, failed

        def done(result, error):
            self._set_workshop_busy(False)
            if error is not None:
                show_info_bar(self.window(), str(error), title=self.tr("Workshop Error"), error=True)
                return
            infos, failed = result
            added = 0
            for info in infos:
                try:
                    added += bool(add_variant_from_archive(info)[1])
                except Exception as e:
                    self.logger.error(f"store workshop variant failed: {e}")
                    failed.append(str(info["manifest"].get("name") or "?"))
            if team == self.current_team:
                self._refresh_variants()
            if not infos and not failed:
                show_info_bar(self.window(), "工坊里还没有这支队伍的代码。", title="存档")
                return
            message = f"工坊里这支队伍有 {len(infos) + len(failed)} 份代码: 新存了 {added} 份, 已有 {len(infos) - added} 份。"
            if failed:
                message += f" {len(failed)} 份没下成: {', '.join(failed[:3])}"
            else:
                message += "在「存档」下拉里选一份就能换。"
            show_info_bar(self.window(), message, title="存档", error=bool(failed) and not added)

        self._set_workshop_busy(True)
        self._run_in_background(work, done)

    def _manifest_details(self, team, manifest):
        """本地 team.json 没存配置(旧版导出)时, 工坊里同一份(名称+作者+版本)补过的照样显示卡片。"""
        details = read_details(manifest, team)
        if details is not None:
            return details
        try:
            codes = _merged_cache_read() or []
            name = str(manifest.get("name") or "").strip()
            author = str(manifest.get("author") or "").strip()
            version = str(manifest.get("version") or "").strip()
            members = team_workshop_members(team)
            for code in codes:
                if (workshop_code_members(code) == members and str(code.get("name") or "").strip() == name
                        and str(code.get("author") or "").strip() == author
                        and str(code.get("version") or "").strip() == version):
                    return read_details(code)
        except Exception as e:  # noqa: BLE001 找不到就显示原说明
            logger.warning(f"team info details lookup failed: {e}")
        return None

    def _show_team_info(self):
        item = self.team_list.currentItem()
        if self.current_team is None or item is None:
            return
        manifest = read_team_manifest(self.current_team)
        details = self._manifest_details(self.current_team, manifest)
        run_dialog(TeamInfoDialog(manifest, item.text(), self.window(), details=details))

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
        dialog = ExportTeamDialog(team, self._export_prefill(team, default_name), self.window())
        try:
            if not dialog.exec():
                return
            values = dialog.values()
        finally:
            dialog.deleteLater()
        destination = QFileDialog.getExistingDirectory(self.window(), self.tr("Choose Export Folder"))
        if not destination:
            return
        try:
            path = export_custom_team(team, destination, **values, allow_builtin=allow_builtin)
            show_info_bar(self.window(), self.tr("Team exported to {path}").format(path=path), title=self.tr("Success"))
        except Exception as e:
            show_info_bar(self.window(), str(e), title=self.tr("Error"), error=True)
            return
        try:
            save_export_draft(get_team_key(team), values)
        except Exception as e:  # noqa: BLE001 记不下来只是下次不预填
            logger.warning(f"save team export draft failed: {e}")

    def _export_prefill(self, team, default_name):  # noqa: C901
        """导出窗口预填: 上次导出这队填的 > 本地 team.json 的配置 > 工坊里同一份代码(名称+作者+版本)的配置
        > 从它的旧说明里认 > 空的。

        作者记全局上次填的; 版本号在上一版上加 0.0.1; 命座没认出来的从自动打本的角色库补, 漂泊者形态按队友猜。
        """
        class_names = list(normalize_team(team))
        drafts = load_export_drafts()
        prefill = {"name": default_name, "author": str(drafts.get("author") or ""), "version": "1.0.0"}
        details = None
        draft = (drafts.get("teams") or {}).get(get_team_key(class_names))
        if isinstance(draft, dict):
            details = read_details({"details": draft.get("details")}, class_names)
            if details is not None:
                prefill["name"] = str(draft.get("name") or default_name)
                prefill["version"] = bump_version(draft.get("version")) or "1.0.0"
        if details is None:
            try:
                manifest = read_team_manifest(class_names)
            except Exception as e:  # noqa: BLE001
                logger.debug(f"export prefill read manifest failed: {e}")
                manifest = {}
            description = str(manifest.get("description") or "")
            try:
                details = self._manifest_details(class_names, manifest)
            except Exception as e:  # noqa: BLE001 找不到就从旧说明里认
                logger.debug(f"export prefill workshop details failed: {e}")
                details = read_details(manifest, class_names)
            if details is None and description.strip():
                details = parse_legacy_description(description, class_names)
                if not details.get("slot_known"):
                    # 旧说明没写号位: 先按 主C→副C→辅助 摆, 作者自己调
                    by_name = {member["char"]: member for member in details["members"]}
                    details["members"] = [by_name[name] for name in team_display_order(class_names, class_names)]
            if details is not None:
                prefill["name"] = self_named(manifest.get("name"), class_names) or default_name
                prefill["version"] = bump_version(manifest.get("version")) or "1.0.0"
                prefill["author"] = prefill["author"] or str(manifest.get("author") or "")
        if details is None:
            details = {"members": [{"char": name} for name in team_display_order(class_names, class_names)]}
        details = json.loads(json.dumps(details, ensure_ascii=False))
        roster = None
        try:
            from coco_src.endgame.roster import load_roster
            roster = load_roster()
        except Exception as e:  # noqa: BLE001 没有角色库(或没装 coco 插件)就不补
            logger.debug(f"export prefill roster failed: {e}")
        for member in details.get("members") or []:
            if member.get("char") == "Rover" and not member.get("form"):
                member["form"] = guess_rover_form(class_names)
            if member.get("chain") is None and roster is not None:
                form = rover_form_element(member.get("form")) if member.get("char") == "Rover" else None
                chain = roster.chain(member.get("char"), form)
                if chain is not None:
                    member["chain"] = chain
        prefill["details"] = details
        return prefill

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
        if self.workshop_busy or not self._guard_unsaved_changes():
            return
        cached = _merged_cache_read()
        if isinstance(cached, list):
            self._show_workshop_dialog(cached)
            return

        def done(codes, error):
            self._set_workshop_busy(False)
            if error is not None:
                show_info_bar(self.window(), str(error), title=self.tr("Workshop Error"), error=True)
                return
            self._show_workshop_dialog(codes)

        # 拉索引要联网(最坏每个入口等 8 秒), 放后台, 拉到了再开对话框
        self._set_workshop_busy(True)
        self._run_in_background(fetch_all_workshop_teams, done)

    def _show_workshop_dialog(self, codes):
        dialog = WorkshopDialog(codes, parent=self.window(), team=self.current_team)
        dialog.import_requested.connect(lambda code: self._import_workshop_code(code, dialog))
        run_dialog(dialog)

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

    def _download_workshop_info(self, code):
        """下载一份工坊队伍的压缩包并检查成档案信息(inspect_team_archive); 失败抛异常。"""
        filename, urls = self._workshop_download_urls(code)
        if WORKSHOP_NET is not None:
            urls = [url for url in urls if WORKSHOP_NET.is_allowed(url)]
        else:
            urls = [url for url in urls
                    if urlparse(url).scheme == "https" and urlparse(url).hostname in WORKSHOP_ARCHIVE_HOSTS]
        if not urls:
            raise ValueError(self.tr("Workshop download URL is invalid."))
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
            return inspect_team_archive(archive_path)

    def _import_workshop_code(self, code, parent):
        if self.workshop_busy:
            return

        def done(info, error):
            self._set_workshop_busy(False)
            parent.setEnabled(True)
            if error is not None:
                show_info_bar(parent, str(error), title=self.tr("Workshop Error"), error=True)
                return
            if self._confirm_and_import(info) and hasattr(parent, "refresh_import_status"):
                parent.refresh_import_status()

        # 下载也放后台; 等的时候把工坊对话框置灰, 免得连点
        self._set_workshop_busy(True)
        parent.setEnabled(False)
        self._run_in_background(lambda: self._download_workshop_info(code), done)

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

    def _confirm_and_import(self, info):
        if not self._precheck_team_archive(info):
            return False
        translated_team = ", ".join(
            self.tr(name.strip()) for name in info["manifest"]["team"].split(",")
        )
        dialog = ImportTeamDialog(info["manifest"], translated_team, self.window())
        if not run_dialog(dialog):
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

    def _preview_and_import_archive(self, archive_path, expected_team=None):
        try:
            info = inspect_team_archive(archive_path)
            if expected_team is not None and normalize_team(info["team"]) != normalize_team(expected_team):
                raise ValueError(self.tr("The archive is for a different team."))
        except Exception as e:
            box = confirmation_dialog(translate_ui("Invalid Team Archive"), str(e), self.window())
            box.ok_button.setText(translate_ui("Close"))
            box.cancel_button.hide()
            run_dialog(box)
            return False
        return self._confirm_and_import(info)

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
        pixmap = self._get_char_head_image(self.current_char_cls)
        if pixmap is None:
            pixmap = self._get_char_feature_image(self.char_label_by_cls.get(self.current_char_cls))
        if pixmap is not None and not pixmap.isNull():
            self.char_image_label.setPixmap(pixmap)

    def _get_char_head_image(self, char_cls):
        """游戏内的角色头像 assets/char_heads/<类名>.png; 没有这张图就返回 None, 退回特性参考图。"""
        name = getattr(char_cls, "__name__", char_cls)
        if not name:
            return None
        key = ("head", str(name))
        if key in self.char_feature_images:
            return self.char_feature_images[key]
        image = None
        path = Path("assets") / "char_heads" / f"{name}.png"
        if path.exists():
            source = QPixmap(str(path))
            if not source.isNull():
                ratio = self.devicePixelRatioF()
                side = round(52 * ratio)
                image = source.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                image.setDevicePixelRatio(ratio)
        self.char_feature_images[key] = image
        return image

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
