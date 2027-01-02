"""插件页侧边栏收纳（借鉴 ok-plugin-workshop）策略与 apply_plugin_fold 回归。

- 默认策略：所有插件都保留侧边栏入口（pinned），收纳进插件页只是逐插件可选的 override
  （2027-01-02 修订：此前默认把纯任务插件收走，维护者反馈真机一开就不见插件页，改回默认不收）；
  逐插件 overrides（pinned/folded）覆盖默认值；坏值忽略；
- apply_plugin_fold：按策略隐藏/恢复 NavItem，记录 window._gb_folded_nav_keys，
  当前页刚被收走时切回插件页；收起后改 overrides 再应用能恢复显示；
- configs/plugin_nav.json 读写往返（临时路径，不碰工作区 configs）。

运行（宿主内嵌 python，offscreen）：
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s tools/tests -p test_plugin_fold.py -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))

from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

_APP = QApplication.instance() or QApplication([])

import ok.ui.qt.plugins.PluginTab as plugin_tab_mod  # noqa: E402


class FakeItem:
    def __init__(self):
        self.visible = True

    def setVisible(self, value):
        self.visible = bool(value)

    def isVisible(self):
        return self.visible


class FakeNav:
    def __init__(self, keys):
        self._items = {key: FakeItem() for key in keys}
        self._current = keys[0] if keys else None
        self.updated = 0

    def has_item(self, key):
        return key in self._items

    def item(self, key):
        return self._items[key]

    def current_key(self):
        return self._current

    def update(self):
        self.updated += 1


class FakeStack:
    def __init__(self, widgets):
        self.widgets = list(widgets)

    def indexOf(self, widget):
        return self.widgets.index(widget) if widget in self.widgets else -1


class FakeWindow:
    def __init__(self, nav, plugin_tab, imported_tabs, custom_tabs, stack_widgets):
        self.navigation = nav
        self.plugin_tab = plugin_tab
        self.imported_tabs = imported_tabs
        self._imported_tab_controller = types.SimpleNamespace(custom_tabs=custom_tabs)
        self.stack = FakeStack(stack_widgets)
        self.switched = []

    def switch_to(self, widget):
        self.switched.append(widget)


def _page(key):
    widget = QWidget()
    widget.setObjectName(key)
    return widget


class PluginFoldTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="okww_fold_test_")
        self.nav_path = Path(self._tmp.name) / "configs" / "plugin_nav.json"
        self._patch = mock.patch.object(plugin_tab_mod, "_nav_file", lambda: self.nav_path)
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmp.cleanup()

    def test_default_folded_policy(self):
        task_only = {"tasks": [object()], "custom_tabs": []}
        custom_only = {"tasks": [], "custom_tabs": [("WorkshopTab", "CharacterCodeTab")]}
        both = {"tasks": [object()], "custom_tabs": [("HomeTab", "HomeTab")]}
        page_task = {"tasks": [types.SimpleNamespace(visible=True, create_import_page=lambda *_: None)],
                     "custom_tabs": []}
        self.assertFalse(plugin_tab_mod.default_folded(task_only))
        self.assertFalse(plugin_tab_mod.default_folded(custom_only))
        self.assertFalse(plugin_tab_mod.default_folded(both))
        self.assertFalse(plugin_tab_mod.default_folded(page_task))
        self.assertFalse(plugin_tab_mod.default_folded({"tasks": [], "custom_tabs": []}))

    def test_overrides_and_sanitizing(self):
        task_only = {"tasks": [object()]}
        custom_only = {"tasks": [], "custom_tabs": [("WorkshopTab", "CharacterCodeTab")]}
        self.assertEqual(plugin_tab_mod.plugin_nav_state("a", task_only, {}), "pinned")
        self.assertEqual(plugin_tab_mod.plugin_nav_state("a", task_only, {"a": "folded"}), "folded")
        self.assertEqual(plugin_tab_mod.plugin_nav_state("b", custom_only, {}), "pinned")
        self.assertEqual(plugin_tab_mod.plugin_nav_state("b", custom_only, {"b": "folded"}), "folded")
        self.assertEqual(plugin_tab_mod.plugin_nav_state("a", task_only, {"a": "bad"}), "pinned")

        self.nav_path.parent.mkdir(parents=True, exist_ok=True)
        self.nav_path.write_text(json.dumps({"overrides": {"ok_cube_duel": "pinned", "x": "weird"}}),
                                 encoding="utf-8")
        self.assertEqual(plugin_tab_mod.load_nav_overrides(), {"ok_cube_duel": "pinned"})
        self.nav_path.write_text("not json", encoding="utf-8")
        self.assertEqual(plugin_tab_mod.load_nav_overrides(), {})
        plugin_tab_mod.save_nav_overrides({"ok_darts": "folded"})
        self.assertEqual(json.loads(self.nav_path.read_text(encoding="utf-8")),
                         {"overrides": {"ok_darts": "folded"}})

    def test_apply_plugin_fold_hides_and_restores(self):
        cube_tab = _page("tasks_page_ok_cube_duel")
        coco_tab = _page("tasks_page_ok_coco_battle")
        coco_home = _page("plugin_home")
        workshop_tab = _page("plugin_workshop")
        plugin_tab = _page("PluginTab")
        keys = ["TasksPage", "tasks_page_ok_cube_duel", "tasks_page_ok_coco_battle",
                "plugin_home", "plugin_workshop", "PluginTab"]
        nav = FakeNav(keys)
        window = FakeWindow(nav, plugin_tab,
                            imported_tabs={"ok_cube_duel": cube_tab, "ok_coco_battle": coco_tab},
                            custom_tabs={"ok_coco_battle": [coco_home], "ok_team_workshop": [workshop_tab]},
                            stack_widgets=[plugin_tab, cube_tab, coco_tab, coco_home, workshop_tab])
        entries = {
            "ok_cube_duel": {"tasks": [object()]},
            "ok_coco_battle": {"tasks": [object()], "custom_tabs": [("HomeTab", "HomeTab")]},
            "ok_team_workshop": {"tasks": [], "custom_tabs": [("WorkshopTab", "CharacterCodeTab")]},
        }
        fake_og = types.SimpleNamespace(task_manager=types.SimpleNamespace(imported_scripts=entries))
        with mock.patch.object(plugin_tab_mod, "og", fake_og):
            # 默认不收纳：所有插件页都留在侧边栏
            plugin_tab_mod.apply_plugin_fold(window)
            self.assertEqual(window._gb_folded_nav_keys, set())
            for key in keys:
                self.assertTrue(nav.item(key).isVisible(), key)
            self.assertGreaterEqual(nav.updated, 1)

            # 手动收纳一个纯任务插件 -> 只隐藏它
            plugin_tab_mod.save_nav_overrides({"ok_cube_duel": "folded"})
            plugin_tab_mod.apply_plugin_fold(window)
            self.assertFalse(nav.item("tasks_page_ok_cube_duel").isVisible())
            self.assertTrue(nav.item("tasks_page_ok_coco_battle").isVisible())
            self.assertTrue(nav.item("plugin_home").isVisible())
            self.assertTrue(nav.item("plugin_workshop").isVisible())
            self.assertEqual(window._gb_folded_nav_keys, {"tasks_page_ok_cube_duel"})

            # 当前页正好被收走 -> 切回插件页
            nav._current = "tasks_page_ok_cube_duel"
            plugin_tab_mod.apply_plugin_fold(window)
            self.assertEqual(window.switched, [plugin_tab])

            # 覆盖为 pinned -> 恢复显示并从隐藏集合移除
            plugin_tab_mod.save_nav_overrides({"ok_cube_duel": "pinned", "ok_team_workshop": "folded"})
            plugin_tab_mod.apply_plugin_fold(window)
            self.assertTrue(nav.item("tasks_page_ok_cube_duel").isVisible())
            self.assertFalse(nav.item("plugin_workshop").isVisible())
            self.assertEqual(window._gb_folded_nav_keys, {"plugin_workshop"})

            # 覆盖清空 -> 回到默认（全部显示）
            plugin_tab_mod.save_nav_overrides({})
            plugin_tab_mod.apply_plugin_fold(window)
            self.assertTrue(nav.item("tasks_page_ok_cube_duel").isVisible())
            self.assertTrue(nav.item("plugin_workshop").isVisible())
            self.assertEqual(window._gb_folded_nav_keys, set())

        # 没有 navigation 的窗口（单元测试/独立组件）应安全跳过
        plugin_tab_mod.apply_plugin_fold(types.SimpleNamespace())


if __name__ == "__main__":
    unittest.main()
