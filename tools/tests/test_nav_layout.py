"""侧边栏分组与栏目移动（导航 kit）回归测试。

- 分组：原版/插件分组各自归位；空分组自动隐藏（含收纳后整组看不见的情况）；
- 移动：move_item 支持跨分组与组内排序；reset_layout 还原默认分组/顺序；
- 持久化：snapshot/load/save/apply_nav_layout 往返一致，未知 key/分组忽略。

运行：
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s tools/tests -p test_nav_layout.py -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from ok.ui.qt.kit.navigation import (  # noqa: E402
    NavigationView, apply_nav_layout, load_nav_layout, save_nav_layout, snapshot_nav_layout,
)


class NavLayoutTest(unittest.TestCase):

    def setUp(self):
        self.nav = NavigationView()
        self.nav.add_section("run", "原版运行")
        self.nav.add_section("plugin_run", "插件运行")
        self.nav.add_section("game", "游戏")
        for key in ("tasks", "schedule"):
            self.nav.add_item(key, key, section="run")
        for key in ("cube", "darts"):
            self.nav.add_item(key, key, section="plugin_run")
        self.nav.add_item("chars", "chars", section="game")

    def tearDown(self):
        self.nav.deleteLater()

    def test_sections_and_titles(self):
        self.assertEqual(self.nav.section_items("run"), ["tasks", "schedule"])
        self.assertEqual(self.nav.section_items("plugin_run"), ["cube", "darts"])
        self.assertEqual(self.nav.section_title("run"), "原版运行")
        self.assertEqual(self.nav.section_title("plugin_run"), "插件运行")
        self.assertEqual(self.nav.item_section("cube"), "plugin_run")

    def test_move_between_and_inside_sections(self):
        self.assertTrue(self.nav.move_item("cube", "run", before="schedule"))
        self.assertEqual(self.nav.section_items("run"), ["tasks", "cube", "schedule"])
        self.assertEqual(self.nav.section_items("plugin_run"), ["darts"])
        # 组内排序：把 schedule 挪到 tasks 之前
        self.assertTrue(self.nav.move_item("schedule", "run", before="tasks"))
        self.assertEqual(self.nav.section_items("run"), ["schedule", "tasks", "cube"])
        # 挪到末尾
        self.assertTrue(self.nav.move_item("tasks", "run"))
        self.assertEqual(self.nav.section_items("run"), ["schedule", "cube", "tasks"])
        # 挪到别的分组末尾
        self.assertTrue(self.nav.move_item("cube", "game"))
        self.assertEqual(self.nav.section_items("game"), ["chars", "cube"])
        self.assertFalse(self.nav.move_item("nope", "run"))
        self.assertFalse(self.nav.move_item("cube", "nope"))

    def test_reset_restores_defaults(self):
        self.nav.move_item("cube", "game")
        self.nav.move_item("tasks", "plugin_run")
        self.nav.move_item("schedule", "run", before="tasks")
        self.nav.reset_layout()
        self.assertEqual(self.nav.section_items("run"), ["tasks", "schedule"])
        self.assertEqual(self.nav.section_items("plugin_run"), ["cube", "darts"])
        self.assertEqual(self.nav.section_items("game"), ["chars"])

    def test_empty_section_hidden_and_restored(self):
        box_plugin = self.nav._sections["plugin_run"][0]
        self.assertTrue(box_plugin.isVisible() or not box_plugin.isHidden())
        self.nav.item("cube").setVisible(False)
        self.nav.item("darts").setVisible(False)
        self.nav.refresh_sections()
        self.assertTrue(box_plugin.isHidden())
        self.nav.item("cube").setVisible(True)
        self.nav.refresh_sections()
        self.assertFalse(box_plugin.isHidden())

    def test_snapshot_save_load_apply_roundtrip(self):
        self.nav.move_item("cube", "game")
        self.nav.move_item("schedule", "run", before="tasks")
        snap = snapshot_nav_layout(self.nav)
        self.assertEqual(snap["sections"]["game"], ["chars", "cube"])
        self.assertEqual(snap["sections"]["run"], ["schedule", "tasks"])
        with tempfile.TemporaryDirectory(prefix="okww_nav_layout_") as tmp:
            path = Path(tmp) / "configs" / "nav_layout.json"
            save_nav_layout(path, snap)
            loaded = load_nav_layout(path)
            self.assertEqual(loaded, snap)
            # 新导航按默认顺序建好后应用布局
            other = NavigationView()
            try:
                other.add_section("run", "原版运行")
                other.add_section("plugin_run", "插件运行")
                other.add_section("game", "游戏")
                for key in ("tasks", "schedule"):
                    other.add_item(key, key, section="run")
                for key in ("cube", "darts"):
                    other.add_item(key, key, section="plugin_run")
                other.add_item("chars", "chars", section="game")
                changed = apply_nav_layout(other, loaded)
                self.assertTrue(changed)
                self.assertEqual(other.section_items("game"), ["chars", "cube"])
                self.assertEqual(other.section_items("run"), ["schedule", "tasks"])
                self.assertEqual(other.section_items("plugin_run"), ["darts"])
                # 未知 key / 分组忽略，不抛错
                self.assertFalse(apply_nav_layout(other, {"sections": {"nope": ["x"], "run": ["ghost"]}}))
            finally:
                other.deleteLater()
            # 坏文件 -> 空布局
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(load_nav_layout(path), {})
            self.assertEqual(load_nav_layout(path.with_name("missing.json")), {})


if __name__ == "__main__":
    unittest.main()
