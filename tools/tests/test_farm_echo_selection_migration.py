"""刷 4C 选 Boss：GB 旧配置迁移 + 特异梦魇按名字选（v4.0.3.00 合并上游头像图鉴后的回归）。

v4.0.3 上游给战歌重奏/讨伐强敌加了「头像图鉴」选择（`boss_picker`：`_weekly_portrait`/`_field_portrait`
存图鉴编号），GB 自 v3.8.37.04 起按名字选（`Weekly Boss Name`/`Boss Challenge Name`/`Special Nightmare Name`）。
合并口径：
- 战歌重奏/讨伐强敌：以头像图鉴为主，旧名字配置在 `post_init` 自动迁移为图鉴编号（规范化名字对应）；
- 特异梦魇：上游无图鉴，保留 GB 按名字选（`Special Nightmare Name` + `BossBook/BookSelect`），旧序号自动换算，
  外文客户端按序号兜底。

运行（宿主内嵌 python，offscreen）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_farm_echo_selection_migration.py" -v
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))


class FarmEchoSelectionMigrationTest(unittest.TestCase):

    def setUp(self):
        from src.task import BossBook, boss_picker
        from src.task.FarmEchoTask import FarmEchoTask
        self.BossBook = BossBook
        self.boss_picker = boss_picker
        self.FarmEchoTask = FarmEchoTask

    def _task(self, config, game_lang="zh_CN"):
        base = self.FarmEchoTask

        class _Task(base):
            pass

        _Task.game_lang = game_lang  # 覆盖只读 property（子类类属性优先）
        task = object.__new__(_Task)
        task.config = dict(config)
        return task

    def _code(self, mode, label):
        names = self.boss_picker.NAMES[mode]
        return next(i for i, name in enumerate(names, start=1) if self.BossBook.norm(name) == self.BossBook.norm(label))

    def test_weekly_field_name_config_migrates_to_portrait_code(self):
        task = self._task({
            "Weekly Boss Name": "沙多里斯（划定时代之锚）",
            "Boss Challenge Name": "芬莱克",
            "Special Nightmare Name": "",
            "Which Special Nightmare to Teleport": 2,
            "_weekly_portrait": 0,
            "_field_portrait": 0,
        })
        self.FarmEchoTask._migrate_legacy_selection(task)
        self.assertEqual(task.config["_weekly_portrait"], self._code("Weekly Challenge", "划定时代之锚"))
        self.assertEqual(task.config["_field_portrait"], self._code("Boss Challenge", "芬莱克"))
        self.assertEqual(task.config["Special Nightmare Name"], "梦魇·凯尔匹")

    def test_existing_portrait_choice_is_not_overwritten(self):
        task = self._task({
            "Boss Challenge Name": "芬莱克",
            "_field_portrait": 5,
            "_weekly_portrait": 3,
        })
        self.FarmEchoTask._migrate_legacy_selection(task)
        self.assertEqual(task.config["_field_portrait"], 5)
        self.assertEqual(task.config["_weekly_portrait"], 3)

    def test_nightmare_selection_by_name_and_legacy_serial(self):
        task = self._task({"Special Nightmare Name": "梦魇·赫卡忒", "Which Special Nightmare to Teleport": 1})
        label, target, serial = self.FarmEchoTask._configured_nightmare_selection(task)
        self.assertEqual((label, target, serial), ("梦魇·赫卡忒", "梦魇·赫卡忒", 1))

        task = self._task({"Special Nightmare Name": "", "Which Special Nightmare to Teleport": 3})
        label, target, serial = self.FarmEchoTask._configured_nightmare_selection(task)
        self.assertEqual(label, "梦魇·辉萤军势")
        self.assertEqual(target, "梦魇·辉萤军势")
        self.assertEqual(task.config["Special Nightmare Name"], "梦魇·辉萤军势")

        # 外文客户端不按名字找（列表是外文）：target 为空，按序号兜底
        task = self._task({"Special Nightmare Name": "梦魇·赫卡忒", "Which Special Nightmare to Teleport": 2},
                          game_lang="en_US")
        label, target, serial = self.FarmEchoTask._configured_nightmare_selection(task)
        self.assertEqual((target, serial), ("", 2))

    def test_special_nightmare_routes_to_name_path(self):
        calls = []
        task = self._task({"Special Nightmare Name": "梦魇·赫卡忒", "Which Special Nightmare to Teleport": 1})
        task._portrait_target = None
        task._teleport_mode = lambda: "Special Nightmare"
        task.ensure_main = lambda **kwargs: calls.append("ensure_main")
        task._teleport_special_nightmare_by_name = lambda: calls.append("by_name") or "OK"
        self.assertEqual(self.FarmEchoTask.teleport_to_configured_boss(task), "OK")
        self.assertEqual(calls, ["ensure_main", "by_name"])

    def test_legacy_config_keys_hidden_but_present_in_defaults(self):
        src = (WORKING / "src" / "task" / "FarmEchoTask.py").read_text(encoding="utf-8")
        for needle in (
            "'Special Nightmare Name'", "'Weekly Boss Name'", "'Boss Challenge Name'",
            "self.config_type['Which Special Nightmare to Teleport'] = {'hidden': True}",
            "self.config_type['Weekly Boss Name'] = {'hidden': True}",
            "self.config_type['Boss Challenge Name'] = {'hidden': True}",
            "boss_picker.install_ui(self)",
        ):
            self.assertIn(needle, src)


if __name__ == "__main__":
    unittest.main()
