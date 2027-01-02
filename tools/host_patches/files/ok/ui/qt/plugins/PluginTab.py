"""Plugins page: installed plugins, their tasks/settings and sidebar folding.

Left list selects a plugin; the right pane reuses the host ``TaskDetail`` (run /
stop / trigger switch / config form / live info) for a plugin's tasks and embeds
its custom pages (one pill strip per plugin: tasks first, then custom pages), with
a full-width focus mode and a jump to the page's own sidebar entry.  Install /
update / delete / enable-disable actions stay in the header.

Sidebar folding (ideas from Ryshcyn/ok-plugin-workshop, MIT, rewritten for this
host) is opt-in: every plugin keeps its sidebar pages by default and each plugin
can be folded into this page individually (button in the header).  Overrides live
in ``configs/plugin_nav.json`` (user data, never shipped), so plugin folders stay
untouched and plugin updates keep the choice.
"""

from __future__ import annotations

import functools
import json
import os
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)
from shiboken6 import isValid

from ok import Logger, og
from ok.core.events import communicate
from ok.core.plugins import (
    download_plugin, github_asset_source, github_release_assets, newer_plugin_version,
    plugin_enabled, plugin_update_assets, prepare_local_plugin, read_plugin_source,
)
from ok.core.plugin_staging import (
    cancel_pending_plugin_change, install_or_stage_plugin, pending_plugin_changes,
)
from ok.core.script_packager import get_ok_import_folder, scan_import_folders
from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.cards import Card
from ok.ui.qt.kit.dialogs import Dialog, confirm
from ok.ui.qt.kit.feedback import Pill
from ok.ui.qt.kit.icons import icon
from ok.ui.qt.kit.inputs import ComboBox
from ok.ui.qt.kit.labels import Label
from ok.ui.qt.kit.motion import paint_rounded_border
from ok.ui.qt.kit.tabs import TabStrip
from ok.ui.qt.kit.theme import set_style_property, theme
from ok.ui.qt.tasks.tasks_page import TaskDetail, display_name
from ok.ui.qt.widget.ImportWarningDialog import ImportWarningDialog

logger = Logger.get_logger(__name__)


def _t(text: str) -> str:
    """Translate UI text through the application catalog (ok.mo, zh_CN)."""
    try:
        app = getattr(og, 'app', None)
        if app is not None:
            return app.tr(text)
    except Exception:
        pass
    return text


# 侧边栏收纳（用户数据）：{"overrides": {namespace: "pinned" | "folded"}}
PLUGIN_NAV_FILE = 'plugin_nav.json'
NAV_STATES = ('pinned', 'folded')
LEFT_COLUMN_WIDTH = 300


def _nav_file() -> Path:
    return Path(get_ok_import_folder()).resolve().parent / 'configs' / PLUGIN_NAV_FILE


def load_nav_overrides() -> dict:
    try:
        raw = json.loads(_nav_file().read_text(encoding='utf-8'))
        overrides = raw.get('overrides') if isinstance(raw, dict) else None
        if isinstance(overrides, dict):
            return {str(k): v for k, v in overrides.items() if v in NAV_STATES}
    except Exception:
        pass
    return {}


def save_nav_overrides(overrides: dict) -> None:
    path = _nav_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps({'overrides': overrides}, ensure_ascii=False, indent=2) + '\n',
                       encoding='utf-8')
        os.replace(tmp, path)
    except Exception as error:
        logger.error('Failed to save plugin nav overrides', error)


def _visible_tasks(entry: dict) -> list:
    return [task for task in (entry.get('tasks') or ()) if getattr(task, 'visible', True)]


def _custom_tab_specs(entry: dict, tasks: list) -> list:
    tabs = list(entry.get('custom_tabs') or ())
    if not tabs:
        tabs = [task for task in tasks if callable(getattr(task, 'create_import_page', None))]
    return tabs


def default_folded(entry: dict) -> bool:
    """Plugins keep their sidebar pages by default; folding into this page is opt-in."""
    return False


def plugin_nav_state(namespace: str, entry: dict, overrides: dict | None = None) -> str:
    overrides = load_nav_overrides() if overrides is None else overrides
    state = overrides.get(namespace)
    if state in NAV_STATES:
        return state
    return 'folded' if default_folded(entry) else 'pinned'


def plugin_pages(window, namespace: str) -> list:
    """Widgets a plugin contributes to the sidebar: its task tab and custom tabs."""
    pages = []
    task_tab = (getattr(window, 'imported_tabs', None) or {}).get(namespace)
    if task_tab is not None:
        pages.append(task_tab)
    controller = getattr(window, '_imported_tab_controller', None)
    if controller is not None:
        pages.extend(getattr(controller, 'custom_tabs', {}).get(namespace, ()) or ())
    return [page for page in pages if page is not None]


def apply_plugin_fold(window) -> None:
    """Hide/show imported plugins' sidebar entries according to the folding policy."""
    if window is None:
        return
    nav = getattr(window, 'navigation', None)
    if nav is None or not hasattr(nav, 'has_item'):
        return
    try:
        entries = dict(getattr(og.task_manager, 'imported_scripts', {}) or {})
    except Exception:
        entries = {}
    overrides = load_nav_overrides()
    desired = set()
    for namespace, entry in entries.items():
        if plugin_nav_state(namespace, entry, overrides) != 'folded':
            continue
        for widget in plugin_pages(window, namespace):
            try:
                if not isValid(widget):
                    continue
                key = widget.objectName()
                if key and nav.has_item(key):
                    desired.add(key)
            except Exception:
                continue
    previous = set(getattr(window, '_gb_folded_nav_keys', ()) or ())
    for key in previous - desired:
        try:
            if nav.has_item(key):
                nav.item(key).setVisible(True)
        except Exception:
            pass
    current = None
    try:
        current = nav.current_key()
    except Exception:
        pass
    for key in desired:
        try:
            if nav.has_item(key):
                nav.item(key).setVisible(False)
        except Exception:
            pass
    window._gb_folded_nav_keys = desired
    if current in desired:
        plugin_tab = getattr(window, 'plugin_tab', None)
        stack = getattr(window, 'stack', None)
        if (plugin_tab is not None and isValid(plugin_tab) and stack is not None
                and stack.indexOf(plugin_tab) >= 0):
            try:
                window.switch_to(plugin_tab)
            except Exception:
                pass
    try:
        nav.update()
    except Exception:
        pass


def _is_trigger_task(task) -> bool:
    from ok.task.task import TriggerTask
    return isinstance(task, TriggerTask)


def _manifest_meta(folder) -> dict:
    try:
        return json.loads((Path(folder) / 'manifest.json').read_text(encoding='utf-8'))
    except Exception:
        return {}


class _JobSignals(QObject):
    finished = Signal(object, object, object)


class _Job(QRunnable):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.signals = _JobSignals()

    def run(self):
        try:
            result = self.operation()
        except Exception as error:
            self.signals.finished.emit(self, None, str(error))
        else:
            self.signals.finished.emit(self, result, None)


class PluginRow(QFrame):
    """One installed plugin in the left list (selectable)."""

    clicked = Signal(str)

    def __init__(self, namespace: str, name: str, version: str = '', parent=None):
        super().__init__(parent)
        self.namespace = namespace
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("selected", False)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.title_label = Label(name, "strong", self)
        self.title_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.title_label.setToolTip(name)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        top.addWidget(self.title_label, 1)
        self.version_pill = None
        if version:
            self.version_pill = Pill(version, "neutral", self)
            top.addWidget(self.version_pill, 0)
        self.notes_layout = QVBoxLayout()
        self.notes_layout.setContentsMargins(0, 0, 0, 0)
        self.notes_layout.setSpacing(2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(3)
        layout.addLayout(top)
        layout.addLayout(self.notes_layout)

    def add_note(self, text, tone=None):
        label = Label(text, "caption", self, word_wrap=True)
        if tone:
            set_style_property(label, "tone", tone)
        self.notes_layout.addWidget(label)
        return label

    def set_selected(self, selected: bool) -> None:
        if bool(self.property("selected")) != bool(selected):
            set_style_property(self, "selected", bool(selected))

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.property("selected"):
            paint_rounded_border(self, 10, theme.accent(), 0.55)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.namespace)
        super().mouseReleaseEvent(event)


class PluginTab(QWidget):
    """Manage installed plugins; downloads and archive work run off the GUI thread."""

    def __init__(self):
        super().__init__()
        self.setObjectName("PluginTab")
        self._jobs = {}
        self._busy = False
        self._entries = []
        self._rows = {}
        self._selected = None
        self._selected_task = None
        self._selected_page_ref = None
        self._detail_entries = []
        self._current_ns = None
        self._current_tasks = []
        self._action_buttons = []
        self._update_timers = {}
        self._plugin_tokens = {}
        self._updates = {}
        self._check_errors = {}
        self._pending = {}
        self._embedded_widget = None
        self._embedded_ns = None
        self._embedded_restore_ops = []
        self._full_width = False
        self._nav_connected = False

        self._build_ui()
        theme.install(self)

        communicate.task_list_updated.connect(self.refresh)
        communicate.plugin_changes_updated.connect(self.refresh)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._restore_embed)
        self._hook_imported_tabs()
        self.refresh()
        QTimer.singleShot(0, self._connect_navigation)

    # --- UI construction ------------------------------------------------------

    def _build_ui(self) -> None:
        self.local_button = Button(_t('Add from ZIP'), "plus", "primary")
        self.github_button = Button(_t('Add from GitHub'), "github")
        self.local_button.clicked.connect(self.add_local)
        self.github_button.clicked.connect(self.add_github)
        self.top_bar = QWidget(self)
        header = QHBoxLayout(self.top_bar)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        title = QVBoxLayout()
        title.setSpacing(4)
        title.addWidget(Label(_t('Plugins'), "display", self.top_bar))
        self.status_label = Label('', "secondary", self.top_bar, word_wrap=True)
        title.addWidget(self.status_label)
        header.addLayout(title, 1)
        header.addWidget(self.github_button, 0, Qt.AlignmentFlag.AlignTop)
        header.addWidget(self.local_button, 0, Qt.AlignmentFlag.AlignTop)

        # Shown while staged changes wait for a restart.
        self.restart_label = QFrame(self)
        self.restart_label.setObjectName("noticeBanner")
        banner_icon = QLabel(self.restart_label)
        banner_icon.setPixmap(icon("alert").pixmap(QSize(18, 18), self.devicePixelRatioF()))
        banner_text = Label(_t('Restart the application to apply plugin changes.'), "body",
                            self.restart_label, word_wrap=True)
        banner = QHBoxLayout(self.restart_label)
        banner.setContentsMargins(14, 10, 14, 10)
        banner.setSpacing(10)
        banner.addWidget(banner_icon)
        banner.addWidget(banner_text, 1)
        self.restart_label.hide()

        self.body = QWidget(self)
        body_layout = QHBoxLayout(self.body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(16)

        # Left: search + plugin list
        self.left_panel = Card(self.body)
        self.left_panel.setFixedWidth(LEFT_COLUMN_WIDTH)
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)
        self.search_edit = QLineEdit(self.left_panel)
        self.search_edit.setPlaceholderText(_t('Search plugins'))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filter)
        left_layout.addWidget(self.search_edit)
        self.list_scroll = QScrollArea(self.left_panel)
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        list_contents = QWidget()
        list_contents.setObjectName("scrollContents")
        self.list_layout = QVBoxLayout(list_contents)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(4)
        self.list_layout.addStretch(1)
        self.list_scroll.setWidget(list_contents)
        left_layout.addWidget(self.list_scroll, 1)
        body_layout.addWidget(self.left_panel)

        # Right: plugin header card + adaptive body
        right = QWidget(self.body)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)
        self.plugin_header_card = Card(right)
        hdr = QVBoxLayout(self.plugin_header_card)
        hdr.setContentsMargins(18, 14, 18, 14)
        hdr.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.hdr_back_btn = Button(_t('Plugin list'), "chevron-left", "subtle", "small",
                                   parent=self.plugin_header_card)
        self.hdr_back_btn.setToolTip(_t('Show the plugin list again'))
        self.hdr_back_btn.clicked.connect(lambda: self._set_full_width(False))
        self.hdr_back_btn.hide()
        self.hdr_title = Label('', "title", self.plugin_header_card)
        self.hdr_version = Pill('', "neutral", self.plugin_header_card)
        self.hdr_version.hide()
        self.hdr_source = Pill('', "neutral", self.plugin_header_card)
        self.hdr_source.hide()
        self.hdr_expand_btn = Button(_t('Expand'), "window-maximize", "secondary", "small",
                                     parent=self.plugin_header_card)
        self.hdr_expand_btn.setToolTip(_t('Hide the plugin list and widen this page'))
        self.hdr_expand_btn.clicked.connect(lambda: self._set_full_width(not self._full_width))
        self.hdr_expand_btn.hide()
        top.addWidget(self.hdr_back_btn)
        top.addWidget(self.hdr_title)
        top.addWidget(self.hdr_version)
        top.addWidget(self.hdr_source)
        top.addStretch(1)
        top.addWidget(self.hdr_expand_btn)
        hdr.addLayout(top)
        self.hdr_desc = Label('', "secondary", self.plugin_header_card, word_wrap=True)
        self.hdr_desc.hide()
        hdr.addWidget(self.hdr_desc)
        self.hdr_notice = Label('', "secondary", self.plugin_header_card, word_wrap=True)
        self.hdr_notice.hide()
        hdr.addWidget(self.hdr_notice)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.hdr_toggle_btn = Button(_t('Disable plugin'), "pause", "subtle", "small",
                                     parent=self.plugin_header_card)
        self.hdr_toggle_btn.clicked.connect(self._on_toggle_clicked)
        self.hdr_fold_btn = Button(_t('Fold to sidebar'), "panel", "subtle", "small",
                                   parent=self.plugin_header_card)
        self.hdr_fold_btn.clicked.connect(self._on_fold_clicked)
        self.hdr_open_btn = Button(_t('Open page'), "link", "secondary", "small",
                                   parent=self.plugin_header_card)
        self.hdr_open_btn.setToolTip(_t('Open this plugin on its own page'))
        self.hdr_open_btn.clicked.connect(self._on_open_clicked)
        self.hdr_update_btn = Button(_t('Check for updates'), "refresh", "secondary", "small",
                                     parent=self.plugin_header_card)
        self.hdr_update_btn.clicked.connect(self._on_update_clicked)
        self.hdr_delete_btn = Button(_t('Delete plugin'), "trash", "subtle", "small",
                                     parent=self.plugin_header_card)
        self.hdr_delete_btn.clicked.connect(self._on_delete_clicked)
        for button in (self.hdr_toggle_btn, self.hdr_fold_btn, self.hdr_open_btn,
                       self.hdr_update_btn, self.hdr_delete_btn):
            actions.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        actions.addStretch(1)
        hdr.addLayout(actions)
        right_layout.addWidget(self.plugin_header_card)

        self.task_tabs = TabStrip("pill", right)
        self.task_tabs.current_changed.connect(self._on_task_tab_changed)
        self.task_tabs.hide()
        right_layout.addWidget(self.task_tabs)

        self.detail_stack = QStackedWidget(right)
        task_page = QWidget(self.detail_stack)
        task_layout = QVBoxLayout(task_page)
        task_layout.setContentsMargins(0, 0, 0, 0)
        task_layout.setSpacing(10)
        self.task_detail = TaskDetail(task_page)
        task_layout.addWidget(self.task_detail, 1)
        self.detail_stack.addWidget(task_page)

        self.custom_page = Card(self.detail_stack)
        custom_layout = QVBoxLayout(self.custom_page)
        custom_layout.setContentsMargins(2, 2, 2, 2)
        custom_layout.setSpacing(0)
        self.custom_hint = Label(_t('This plugin page cannot be embedded here. Use “Open page”.'),
                                 "secondary", self.custom_page, word_wrap=True)
        custom_layout.addWidget(self.custom_hint)
        self.embed_host = QWidget(self.custom_page)
        self.embed_host.setObjectName("scrollContents")
        self.embed_layout = QVBoxLayout(self.embed_host)
        self.embed_layout.setContentsMargins(0, 0, 0, 0)
        self.embed_layout.setSpacing(0)
        custom_layout.addWidget(self.embed_host, 1)
        self.detail_stack.addWidget(self.custom_page)

        overview_card = Card(self.detail_stack)
        overview_layout = QVBoxLayout(overview_card)
        overview_layout.setContentsMargins(28, 32, 28, 32)
        overview_layout.setSpacing(10)
        overview_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.overview_title = Label(_t('No plugins installed.'), "title", overview_card)
        self.overview_body = Label(_t('Add a plugin from a ZIP file or a GitHub release.'),
                                   "secondary", overview_card, word_wrap=True)
        overview_layout.addWidget(self.overview_title)
        overview_layout.addWidget(self.overview_body)
        overview_layout.addStretch(1)
        self.detail_stack.addWidget(overview_card)
        right_layout.addWidget(self.detail_stack, 1)
        body_layout.addWidget(right, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 18, 28, 20)
        layout.setSpacing(16)
        layout.addWidget(self.top_bar)
        layout.addWidget(self.restart_label)
        layout.addWidget(self.body, 1)

        self._action_buttons = [self.hdr_toggle_btn, self.hdr_fold_btn, self.hdr_open_btn,
                                self.hdr_expand_btn, self.hdr_update_btn, self.hdr_delete_btn,
                                self.local_button, self.github_button]

    def _hook_imported_tabs(self) -> None:
        """Re-apply sidebar folding whenever the host rebuilds imported plugin pages."""
        try:
            from ok.ui.qt.plugins.imported_tabs import ImportedTabs
        except Exception:
            return
        if getattr(ImportedTabs, '_ok_plugin_fold_hooked', False):
            return
        original = ImportedTabs.refresh

        @functools.wraps(original)
        def _wrapped(ctrl, *args, **kwargs):
            result = original(ctrl, *args, **kwargs)
            try:
                apply_plugin_fold(getattr(ctrl, 'window', None))
            except Exception as error:
                logger.error('apply_plugin_fold failed', error)
            return result

        ImportedTabs.refresh = _wrapped
        ImportedTabs._ok_plugin_fold_hooked = True

    def _connect_navigation(self) -> None:
        if self._nav_connected:
            return
        window = self.window()
        nav = getattr(window, 'navigation', None)
        if nav is None or not hasattr(nav, 'current_changed'):
            return
        try:
            nav.current_changed.connect(self._on_nav_changed)
            self._nav_connected = True
        except Exception:
            pass

    def _on_nav_changed(self, key: str) -> None:
        """Clicking a sidebar item whose page is embedded here returns the page first."""
        widget = self._embedded_widget
        if widget is None or not isValid(widget) or widget.objectName() != key:
            return
        self._restore_embed()
        window = self.window()
        if hasattr(window, 'switch_to') and getattr(window, 'stack', None) is not None:
            try:
                if window.stack.indexOf(widget) >= 0:
                    window.switch_to(widget)
            except Exception:
                pass

    # --- embedded custom page -------------------------------------------------

    def _custom_widgets(self, namespace: str) -> list:
        controller = getattr(self.window(), '_imported_tab_controller', None)
        return list((getattr(controller, 'custom_tabs', {}) or {}).get(namespace, ()) or ())

    def _adapt_embedded(self, widget) -> None:
        self._embedded_restore_ops = []
        try:
            vbox = getattr(widget, "vBoxLayout", None)
            if vbox is not None:
                margins = vbox.contentsMargins()
                self._embedded_restore_ops.append(lambda v=vbox, m=margins: v.setContentsMargins(m))
                vbox.setContentsMargins(10, 8, 10, 8)
        except Exception:
            pass
        try:
            for editor in widget.findChildren(QPlainTextEdit):
                minimum = editor.minimumHeight()
                if minimum > 160:
                    editor.setMinimumHeight(160)
                    self._embedded_restore_ops.append(lambda e=editor, h=minimum: e.setMinimumHeight(h))
        except Exception:
            pass
        try:
            from PySide6.QtWidgets import QSplitter
            for splitter in widget.findChildren(QSplitter):
                if splitter.count() == 2:
                    sizes = list(splitter.sizes())
                    if any(sizes):
                        self._embedded_restore_ops.append(lambda s=splitter, sz=sizes: s.setSizes(sz))
                        splitter.setSizes([195, 520])
        except Exception:
            pass

    def _embed_page(self, namespace: str, widget=None) -> bool:
        if widget is None:
            widgets = self._custom_widgets(namespace)
            widget = next((w for w in widgets if isValid(w)), None)
        if widget is None or not isValid(widget):
            self._restore_embed()
            self.embed_host.hide()
            self.custom_hint.show()
            return False
        if self._embedded_widget is widget and self._embedded_ns == namespace and isValid(widget):
            self.embed_host.show()
            self.custom_hint.hide()
            return True
        self._restore_embed()
        window = self.window()
        stack = getattr(window, 'stack', None)
        if stack is not None and stack.indexOf(widget) >= 0:
            stack.removeWidget(widget)
        self._adapt_embedded(widget)
        widget.setParent(self.embed_host)
        self.embed_layout.addWidget(widget, 1)
        widget.show()
        self._embedded_widget = widget
        self._embedded_ns = namespace
        self.embed_host.show()
        self.custom_hint.hide()
        return True

    def _restore_embed(self) -> None:
        widget = self._embedded_widget
        self._embedded_widget = None
        self._embedded_ns = None
        ops, self._embedded_restore_ops = self._embedded_restore_ops, []
        if widget is None:
            return
        try:
            if not isValid(widget):
                return
            for operation in ops:
                try:
                    operation()
                except Exception:
                    pass
            self.embed_layout.removeWidget(widget)
            window = self.window()
            stack = getattr(window, 'stack', None)
            if stack is not None and isValid(window) and stack.indexOf(widget) < 0:
                widget.hide()
                stack.addWidget(widget)
        except Exception as error:
            logger.debug(f'restore embedded page failed: {error}')

    def _set_full_width(self, enabled: bool) -> None:
        self._full_width = bool(enabled)
        self.left_panel.setVisible(not self._full_width)
        self.top_bar.setVisible(not self._full_width)
        self.hdr_back_btn.setVisible(self._full_width)
        self.hdr_expand_btn.setText(_t('Restore layout') if self._full_width else _t('Expand'))
        layout = self.layout()
        if layout is not None:
            if self._full_width:
                layout.setContentsMargins(12, 10, 12, 10)
            else:
                layout.setContentsMargins(28, 18, 28, 20)

    def _open_custom_widget(self) -> None:
        namespace = self._selected
        if not namespace:
            return
        widget = self._embedded_widget
        if widget is None or not isValid(widget):
            widget = next((w for w in self._custom_widgets(namespace) if isValid(w)), None)
        if widget is None:
            return
        self._restore_embed()
        window = self.window()
        if hasattr(window, 'switch_to'):
            window.switch_to(widget)

    # --- layout helpers ---------------------------------------------------------

    def _manifest_description(self, folder: str) -> str:
        return str(_manifest_meta(folder).get('description') or '').strip()

    def _change_message(self, change):
        if change['phase'] in ('failed', 'recovery'):
            return _t('Plugin change failed: {}').format(change.get('error', '')), "danger"
        if change['phase'] == 'rollback':
            return _t('Update failed. Restart to restore the previous version.'), "danger"
        if change['phase'] == 'committed':
            return _t('Backup cleanup pending. Restart to retry.'), "warning"
        if change['action'] == 'delete':
            return _t('Deletion staged. Restart to apply.'), "warning"
        return _t('Update staged: {}. Restart to apply.').format(change.get('version', '')), "warning"

    def _apply_filter(self, *_args) -> None:
        text = (self.search_edit.text() or '').strip().lower()
        for namespace, row in self._rows.items():
            entry = self._find_entry(namespace) or {}
            haystack = f"{entry.get('script_name', '')} {namespace}".lower()
            row.setVisible(not text or text in haystack)

    def select_plugin(self, namespace: str) -> None:
        if namespace not in self._rows or self._selected == namespace:
            return
        if self._selected != namespace:
            self._selected = namespace
            self._selected_task = None
            self._restore_embed()
        self._render_detail()

    # --- refresh / render -------------------------------------------------------

    @Slot()
    def refresh(self):
        entries = scan_import_folders()
        self._pending = pending_plugin_changes()
        installed = {entry['file_name'] for entry in entries}
        for namespace, change in self._pending.items():
            if namespace not in installed:
                entries.append({'file_name': namespace, 'script_name': change.get('script_name', namespace),
                                'folder': str(Path(get_ok_import_folder()) / namespace), 'version': ''})
        self._entries = entries
        self.restart_label.setVisible(any(
            change['phase'] != 'failed' for change in self._pending.values()))
        self._schedule_update_checks(entries)
        self._rebuild_rows()
        names = [entry['file_name'] for entry in entries]
        if self._selected not in names:
            self._selected = names[0] if names else None
            self._selected_task = None
            self._restore_embed()
        self._render_detail()
        self._apply_filter()
        apply_plugin_fold(self.window())

    def _find_entry(self, namespace):
        for entry in self._entries:
            if entry['file_name'] == namespace:
                return entry
        return None

    def _rebuild_rows(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._rows = {}
        manager = og.task_manager
        container = self.list_scroll.widget()
        for entry in self._entries:
            namespace = entry['file_name']
            row = PluginRow(namespace, entry.get('script_name', namespace), entry.get('version', '') or '', container)
            loaded = manager.imported_scripts.get(namespace, {})
            errors = list(loaded.get('errors', ()) or []) + list((loaded.get('tab_errors') or {}).values())
            if errors:
                row.add_note('\n'.join(str(error) for error in errors), "danger")
            change = self._pending.get(namespace)
            if change is not None:
                message, tone = self._change_message(change)
                row.add_note(message, tone)
            elif not plugin_enabled(namespace):
                row.add_note(_t('Disabled: tasks and pages are not loaded until you enable it.'), "warning")
            if namespace in self._check_errors:
                row.add_note(_t('Update check failed: {}').format(self._check_errors[namespace]), "warning")
            elif namespace in self._updates and change is None:
                row.add_note(_t('Update available for {}: {}').format(
                    entry.get('script_name', namespace), self._updates[namespace][0]['tag']))
            row.clicked.connect(self.select_plugin)
            row.set_selected(namespace == self._selected)
            self._rows[namespace] = row
            self.list_layout.addWidget(row)
        if not self._entries:
            empty = Card(container, look="inset")
            layout = QVBoxLayout(empty)
            layout.setContentsMargins(14, 14, 14, 14)
            layout.addWidget(Label(_t('No plugins installed.'), "secondary", empty, word_wrap=True))
            self.list_layout.addWidget(empty)
        self.list_layout.addStretch(1)

    def _render_detail(self) -> None:
        for namespace, row in self._rows.items():
            row.set_selected(namespace == self._selected)
        entry = self._find_entry(self._selected) if self._selected else None
        if entry is None:
            self.plugin_header_card.hide()
            self.task_tabs.hide()
            self._detail_entries = []
            self._current_ns = None
            self._restore_embed()
            self._set_full_width(False)
            self.detail_stack.setCurrentIndex(2)
            self.overview_title.setText(_t('No plugins installed.'))
            self.overview_body.setText(_t('Add a plugin from a ZIP file or a GitHub release.'))
            return
        namespace = entry['file_name']
        folder = entry.get('folder', '')
        manager = og.task_manager
        loaded = manager.imported_scripts.get(namespace, {})
        is_loaded = namespace in manager.imported_scripts
        tasks = _visible_tasks(loaded) if is_loaded else []
        custom_tabs = [w for w in (self._custom_widgets(namespace) if is_loaded else []) if isValid(w)]
        has_tabs = bool(custom_tabs)
        has_tasks = bool(tasks)
        self._current_ns = namespace
        pending = self._pending.get(namespace)
        update = self._updates.get(namespace)
        check_error = self._check_errors.get(namespace)
        enabled = plugin_enabled(namespace)
        source = read_plugin_source(folder) if folder else None

        self.plugin_header_card.show()
        self.hdr_title.setText(entry.get('script_name') or namespace)
        version = entry.get('version') or ''
        self.hdr_version.setText(version)
        self.hdr_version.setVisible(bool(version))
        if source:
            self.hdr_source.setText(_t('From GitHub: {}').format(source['repository']))
            self.hdr_source.setToolTip(source.get('tag') or source['repository'])
        else:
            self.hdr_source.setText(_t('Local import'))
            self.hdr_source.setToolTip(folder)
        self.hdr_source.show()
        description = self._manifest_description(folder)
        self.hdr_desc.setText(description)
        self.hdr_desc.setVisible(bool(description))

        errors = list(loaded.get('errors', ()) or []) + list((loaded.get('tab_errors') or {}).values())
        if errors:
            self.hdr_notice.setText(_t('Load error: ') + '; '.join(str(e) for e in errors))
            set_style_property(self.hdr_notice, "tone", "danger")
            self.hdr_notice.show()
        elif pending is not None:
            message, tone = self._change_message(pending)
            self.hdr_notice.setText(message)
            set_style_property(self.hdr_notice, "tone", tone)
            self.hdr_notice.show()
        elif check_error:
            self.hdr_notice.setText(_t('Update check failed: {}').format(check_error))
            set_style_property(self.hdr_notice, "tone", "warning")
            self.hdr_notice.show()
        else:
            self.hdr_notice.hide()

        # toggle enable / disable
        if enabled:
            self.hdr_toggle_btn.setText(_t('Disable plugin'))
            self.hdr_toggle_btn.set_icon("pause")
            self.hdr_toggle_btn.set_variant("subtle")
        else:
            self.hdr_toggle_btn.setText(_t('Enable plugin'))
            self.hdr_toggle_btn.set_icon("power")
            self.hdr_toggle_btn.set_variant("primary")
        self.hdr_toggle_btn.setEnabled(not self._busy)

        # fold / pin sidebar entry
        has_pages = is_loaded and (has_tasks or has_tabs)
        self.hdr_fold_btn.setVisible(has_pages)
        if has_pages:
            overrides = load_nav_overrides()
            folded = plugin_nav_state(namespace, loaded, overrides) == 'folded'
            self.hdr_fold_btn.setText(_t('Show in sidebar') if folded else _t('Hide from sidebar'))
            self.hdr_fold_btn.setToolTip(
                _t('This plugin is currently listed only in this page. Click to show it in the sidebar again.')
                if folded else _t('This plugin currently has its own sidebar entry. Click to list it only in this page.'))
            self.hdr_fold_btn.setEnabled(not self._busy)

        self.hdr_open_btn.setVisible(False)
        self.hdr_open_btn.setEnabled(not self._busy)

        # update / cancel pending
        if pending is not None:
            self.hdr_update_btn.setText(_t('Cancel pending change'))
            self.hdr_update_btn.set_icon("x")
            self.hdr_update_btn.set_variant("secondary")
            locked = pending.get('phase') not in ('pending', 'failed')
            self.hdr_update_btn.setEnabled(not self._busy and not locked)
            self.hdr_update_btn.show()
        elif source:
            if update:
                self.hdr_update_btn.setText(_t('Update to {}').format(update[0]['tag']))
                self.hdr_update_btn.set_icon("download")
                self.hdr_update_btn.set_variant("primary")
            else:
                self.hdr_update_btn.setText(_t('Check for updates'))
                self.hdr_update_btn.set_icon("refresh")
                self.hdr_update_btn.set_variant("secondary")
            self.hdr_update_btn.setEnabled(not self._busy)
            self.hdr_update_btn.show()
        else:
            self.hdr_update_btn.hide()

        if pending is not None:
            self.hdr_delete_btn.hide()
        else:
            self.hdr_delete_btn.show()
            self.hdr_delete_btn.setEnabled(not self._busy)

        # body: one pill strip for the plugin's tasks (first) and custom pages
        entries = [('task', task) for task in tasks] + [('page', page) for page in custom_tabs]
        if not entries:
            self.task_tabs.hide()
            self._detail_entries = []
            self._set_full_width(False)
            self.detail_stack.setCurrentIndex(2)
            self._restore_embed()
            self.hdr_expand_btn.hide()
            self.overview_title.setText(entry.get('script_name') or namespace)
            if is_loaded:
                self.overview_body.setText(_t('This plugin declares no visible tasks or custom pages.'))
            elif enabled:
                self.overview_body.setText(_t('The plugin pages are not loaded yet.'))
            else:
                self.overview_body.setText(_t('Plugin disabled: enable it to load its tasks and pages.'))
            return
        self._show_detail_entries(namespace, entries)

    def _sync_expand_label(self) -> None:
        self.hdr_expand_btn.setText(_t('Restore layout') if self._full_width else _t('Expand'))
        self.hdr_expand_btn.set_icon("window-restore" if self._full_width else "window-maximize")

    def _page_label(self, widget, namespace: str) -> str:
        try:
            nav = getattr(self.window(), 'navigation', None)
            key = widget.objectName()
            if nav is not None and key and hasattr(nav, 'has_item') and nav.has_item(key):
                return nav.item(key).text()
        except Exception:
            pass
        name = getattr(widget, 'name', None)
        if callable(name):
            try:
                name = name()
            except Exception:
                name = None
        return str(name or namespace)

    def _show_detail_entries(self, namespace: str, entries: list) -> None:
        self._detail_entries = list(entries)
        self._current_tasks = [item for kind, item in entries if kind == 'task']
        self.task_tabs.blockSignals(True)
        self.task_tabs.clear()
        for index, (kind, item) in enumerate(entries):
            label = display_name(item) if kind == 'task' else self._page_label(item, namespace)
            self.task_tabs.add_tab(str(index), label)
        self.task_tabs.setVisible(len(entries) > 1)
        target = 0
        if self._selected_task is not None:
            for index, (kind, item) in enumerate(entries):
                if kind == 'task' and item is self._selected_task:
                    target = index
                    break
        elif self._selected_page_ref is not None:
            for index, (kind, item) in enumerate(entries):
                if kind == 'page' and item is self._selected_page_ref:
                    target = index
                    break
        self.task_tabs.set_current(str(target))
        self.task_tabs.blockSignals(False)
        self._show_detail_entry(target)

    def _show_detail_entry(self, index: int) -> None:
        if not (0 <= index < len(self._detail_entries)):
            return
        kind, item = self._detail_entries[index]
        if kind == 'task':
            self._selected_task = item
            self._selected_page_ref = None
            if self._embedded_widget is not None:
                self._restore_embed()
            self._set_full_width(False)
            self.detail_stack.setCurrentIndex(0)
            self.hdr_expand_btn.hide()
            self.hdr_open_btn.hide()
            self._select_task(item)
        else:
            self._selected_task = None
            self._selected_page_ref = item
            self._set_full_width(False)
            self.detail_stack.setCurrentIndex(1)
            embedded = self._embed_page(self._current_ns, item)
            self.hdr_expand_btn.setVisible(embedded)
            self.hdr_open_btn.setVisible(embedded)
            self._sync_expand_label()

    def _on_task_tab_changed(self, key: str) -> None:
        try:
            index = int(key)
        except ValueError:
            return
        if 0 <= index < len(self._detail_entries):
            self._show_detail_entry(index)

    def _select_task(self, task) -> None:
        self._selected_task = task
        self.task_detail.show_task(task, _is_trigger_task(task) if task is not None else False)

    # --- header actions ---------------------------------------------------------

    def _on_toggle_clicked(self) -> None:
        entry = self._find_entry(self._selected)
        if entry is not None:
            self.toggle_plugin(entry, not plugin_enabled(entry['file_name']))

    def _on_fold_clicked(self) -> None:
        namespace = self._selected
        entry = self._find_entry(namespace)
        if entry is None:
            return
        loaded = og.task_manager.imported_scripts.get(namespace) or entry
        overrides = load_nav_overrides()
        current = plugin_nav_state(namespace, loaded, overrides)
        overrides[namespace] = 'pinned' if current == 'folded' else 'folded'
        save_nav_overrides(overrides)
        apply_plugin_fold(self.window())
        self._render_detail()

    def _on_open_clicked(self) -> None:
        self._open_custom_widget()

    def _on_update_clicked(self) -> None:
        namespace = self._selected
        entry = self._find_entry(namespace)
        if entry is None:
            return
        if namespace in self._pending:
            self.cancel_change(namespace)
            return
        if namespace in self._updates:
            if self._busy or not self._confirm_import():
                return
            self._select_release(self._updates[namespace], namespace=namespace)
        else:
            self.check_updates(entry)

    def _on_delete_clicked(self) -> None:
        entry = self._find_entry(self._selected)
        if entry is not None:
            self.delete_plugin(entry)

    def showEvent(self, event):
        self._connect_navigation()
        self.refresh()
        super().showEvent(event)

    # --- enable / disable -------------------------------------------------------

    def toggle_plugin(self, entry, enable):
        """Enable or disable one plugin in place, without deleting its files."""
        from ok.core.plugins import set_plugin_enabled
        namespace = entry['file_name']
        if plugin_enabled(namespace) == enable:
            return
        set_plugin_enabled(namespace, enable)
        manager = og.task_manager
        try:
            if enable and namespace not in manager.imported_scripts:
                for imp in scan_import_folders():
                    if imp['file_name'] == namespace:
                        manager._load_import_entry(imp)
                        break
                else:
                    raise ValueError('Plugin folder does not contain a valid manifest')
            elif not enable and namespace in manager.imported_scripts:
                manager.unload_imported_script(namespace)
        except Exception as error:
            logger.error(f'Failed to {"enable" if enable else "disable"} plugin {namespace}', error)
            self.status_label.setText(
                _t('Failed to enable plugin: {}').format(error) if enable
                else _t('Failed to disable plugin: {}').format(error))
            return
        self.status_label.setText(
            _t('Plugin enabled: {}').format(entry['script_name']) if enable
            else _t('Plugin disabled: {}').format(entry['script_name']))
        self.refresh()

    # --- background jobs ----------------------------------------------------------

    def _set_busy(self, busy, quiet=False):
        self._busy = busy
        for button in self._action_buttons:
            try:
                button.setEnabled(not busy)
            except Exception:
                pass
        if busy and not quiet:
            self.status_label.setText(_t('Working…'))
        if not busy:
            self._render_detail()

    def _start_job(self, operation, callback, on_error=None, quiet=False):
        self._set_busy(True, quiet=quiet)
        worker = _Job(operation)
        self._jobs[worker] = (callback, on_error)
        worker.signals.finished.connect(self._job_finished)
        QThreadPool.globalInstance().start(worker)

    @Slot(object, object, object)
    def _job_finished(self, worker, result, error):
        callback, on_error = self._jobs.pop(worker)
        self._set_busy(bool(self._jobs), quiet=True)
        try:
            if error:
                if on_error is not None:
                    on_error(error)
                    return
                raise ValueError(error)
            callback(result)
        except Exception as failure:
            self.status_label.setText(_t('Plugin operation failed: {}').format(failure))

    def add_local(self):
        if self._busy or not self._confirm_import():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self.window(), _t('Install plugin'), '', _t('Plugins') + ' (*.zip *.okscript)')
        if path:
            self._start_job(lambda: prepare_local_plugin(path), self._install_prepared)

    def add_github(self):
        if self._busy or not self._confirm_import():
            return
        dialog = Dialog(self, _t('GitHub repository'), ok_text=_t('Add from GitHub'), width=480)
        try:
            repository = QLineEdit(dialog.panel)
            repository.setPlaceholderText('https://github.com/owner/repository')
            dialog.body.addWidget(repository)
            dialog.ok_button.setEnabled(False)
            repository.textChanged.connect(lambda text: dialog.ok_button.setEnabled(bool(text.strip())))
            QTimer.singleShot(0, repository.setFocus)
            if dialog.exec():
                value = repository.text()
                self._start_job(lambda: github_release_assets(value), self._select_release)
        finally:
            dialog.deleteLater()

    def _confirm_import(self):
        dialog = ImportWarningDialog(self)
        try:
            return bool(dialog.exec())
        finally:
            dialog.deleteLater()

    def _select_release(self, assets, namespace=None):
        if len(assets) == 1:
            selected = assets[0]
        else:
            dialog = Dialog(self, _t('Release asset'), ok_text=_t('Install plugin'))
            try:
                choices = ComboBox([asset['name'] for asset in assets], dialog.panel)
                dialog.body.addWidget(choices)
                if not dialog.exec():
                    self.status_label.clear()
                    return
                selected = assets[choices.currentIndex()]
            finally:
                dialog.deleteLater()
        self._start_job(lambda: download_plugin(selected),
                        lambda prepared: self._install_release(prepared, selected, namespace))

    def _install_release(self, prepared, asset, namespace=None):
        try:
            prepared.source = github_asset_source(asset)
            if namespace is not None:
                if prepared.manifest['file_name'] != namespace:
                    raise ValueError(_t('The release archive belongs to a different plugin'))
                installed = next(entry for entry in scan_import_folders() if entry['file_name'] == namespace)
                source = read_plugin_source(installed['folder'])
                current = installed['version'] or (source or {}).get('tag', '')
                candidate = prepared.manifest.get('version') or prepared.source['tag']
                if not newer_plugin_version(candidate, current):
                    raise ValueError(_t('The release archive is not a newer plugin version'))
        except Exception:
            prepared.close()
            raise
        self._install_prepared(prepared)

    def _install_prepared(self, prepared):
        manager = og.task_manager

        def install():
            try:
                return install_or_stage_plugin(prepared.path, source=prepared.source)
            finally:
                prepared.close()

        def complete(result):
            if result['restart_required']:
                self.status_label.clear()
            else:
                manager.load_import_folder(result['folder'])
                self.status_label.setText(_t('Plugin installed.'))
            self.refresh()

        self._start_job(install, complete)

    def _schedule_update_checks(self, entries):
        now = time.monotonic()
        tokens = {}
        for entry in entries:
            namespace = entry['file_name']
            loaded = og.task_manager.imported_scripts.get(namespace)
            source = read_plugin_source(entry['folder'])
            if loaded is None or source is None or namespace in self._pending:
                continue
            token = (id(loaded), entry['version'], source['repository'], source.get('tag', ''))
            tokens[namespace] = token
            if self._plugin_tokens.get(namespace) == token:
                continue
            old_timer = self._update_timers.pop(namespace, None)
            if old_timer is not None:
                old_timer.stop()
                old_timer.deleteLater()
            self._updates.pop(namespace, None)
            self._check_errors.pop(namespace, None)
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda namespace=namespace, token=token: self._automatic_check(namespace, token))
            self._update_timers[namespace] = timer
            elapsed = max(0, now - loaded.get('loaded_at', now))
            timer.start(max(0, 10_000 - int(elapsed * 1000)))
        for namespace in self._plugin_tokens.keys() - tokens.keys():
            timer = self._update_timers.pop(namespace, None)
            if timer is not None:
                timer.stop()
                timer.deleteLater()
            self._updates.pop(namespace, None)
            self._check_errors.pop(namespace, None)
        self._plugin_tokens = tokens

    def _automatic_check(self, namespace, token):
        if self._plugin_tokens.get(namespace) != token:
            return
        if self._busy:
            self._update_timers[namespace].start(1000)
            return
        entry = next((entry for entry in scan_import_folders() if entry['file_name'] == namespace), None)
        if entry is not None:
            self.check_updates(entry, automatic=True)

    def check_updates(self, entry, automatic=False):
        if self._busy or entry['file_name'] in self._pending:
            return
        namespace = entry['file_name']
        token = self._plugin_tokens.get(namespace)
        timer = self._update_timers.get(namespace)
        if timer is not None:
            timer.stop()

        def complete(assets):
            if self._plugin_tokens.get(namespace) != token:
                return
            self._check_errors.pop(namespace, None)
            if assets:
                self._updates[namespace] = assets
                self.status_label.setText(_t('Update available for {}: {}').format(
                    entry['script_name'], assets[0]['tag']))
            else:
                self._updates.pop(namespace, None)
                if not automatic:
                    self.status_label.setText(_t('Plugin is up to date.'))
            self.refresh()

        def failed(error):
            if self._plugin_tokens.get(namespace) != token:
                return
            self._check_errors[namespace] = error
            if not automatic:
                self.status_label.setText(_t('Update check failed: {}').format(error))
            self.refresh()

        self._start_job(lambda: plugin_update_assets(entry), complete, on_error=failed, quiet=automatic)
        if not automatic:
            self.status_label.setText(_t('Checking for updates…'))

    def update_plugin(self, entry):
        if self._busy or not self._confirm_import():
            return
        assets = self._updates.get(entry['file_name'])
        if assets:
            self._select_release(assets, namespace=entry['file_name'])

    def delete_plugin(self, entry):
        if self._busy:
            return
        if not confirm(self, _t('Delete plugin'), _t('Delete plugin "{}"?').format(entry['script_name']),
                       ok_text=_t('Delete plugin'), danger=True):
            return
        try:
            og.task_manager.delete_imported_script(entry['file_name'])
            self.refresh()
            self.status_label.clear()
        except Exception as error:
            self.status_label.setText(_t('Plugin operation failed: {}').format(error))

    def cancel_change(self, namespace):
        if self._busy:
            return
        try:
            cancel_pending_plugin_change(namespace)
            self.status_label.clear()
            self.refresh()
        except Exception as error:
            self.status_label.setText(_t('Plugin operation failed: {}').format(error))
