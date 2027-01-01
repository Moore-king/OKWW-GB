"""Boss 名字自动学习过滤 + 脏名字自动剔除（2026-12-31「日日」事件）。

根因：`BossBook.learn_names` 靠「读到 ≥2 次」学新名字，而同屏连读两帧（frames=2，相隔 0.3s）
就把同一次 OCR 误读计了两次；战歌重奏列表里误读的「日日」被学进下拉框并写进选中值（12-26）。
修复：按滚动位置（按钮高度序列）去重，同一屏只算 1 次；≥3 字名要 2 个不同滚动位置、2 字名要 3 个；
按名字翻完列表找不到时把学到的名字自动剔除（种子表不删）。

运行：ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_boss_book_learning.py" -v
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))


class BossBookLearningFilterTest(unittest.TestCase):

    def setUp(self):
        from src.task import BossBook, BookSelect
        self.BossBook = BossBook
        self.BookSelect = BookSelect

    def test_forget_name_removes_learned_but_not_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            learned = Path(tmp) / "boss_book_names.json"
            with mock.patch.object(self.BossBook, "LEARNED_FILE", str(learned)):
                self.BossBook.learn_names("zhange", ["日日", "新首领名"])
                self.assertTrue(learned.is_file())
                self.assertTrue(self.BossBook.forget_name("zhange", "日日"))
                names = self.BossBook.known_names("zhange")
                self.assertNotIn("日日", names)
                self.assertIn("新首领名", names)
                # 种子表里的名字删不掉
                self.assertFalse(self.BossBook.forget_name("zhange", "划定时代之锚"))
                self.assertIn("划定时代之锚", self.BossBook.known_names("zhange"))

    def _learn(self, seen, screens, nests=()):
        stable_seen = []
        task = type("T", (), {"game_lang": "zh_CN", "learned_calls": []})()

        def capture(category, stable):
            task.learned_calls.append(list(stable))
            return []

        scan = {"seen": list(seen), "reads": {}, "screens": screens, "nests": set(nests)}
        with mock.patch.object(self.BossBook, "learn_names", side_effect=capture):
            self.BookSelect._learn_book_names(task, "zhange", scan)
        return task.learned_calls[-1] if task.learned_calls else []

    def test_same_screen_double_read_is_not_learned(self):
        key = self.BossBook.norm("日日")
        self.assertEqual(self._learn(["日日"], {key: {((0.3, 0.45),)}}), [])

    def test_three_char_name_on_two_screens_is_learned(self):
        key = self.BossBook.norm("新首领名")
        self.assertEqual(self._learn(["新首领名"], {key: {((0.3, 0.45),), ((0.1, 0.25),)}}), ["新首领名"])

    def test_two_char_name_needs_three_screens(self):
        key = self.BossBook.norm("刻托")
        self.assertEqual(self._learn(["刻托"], {key: {((0.3,),), ((0.1,),)}}), [])
        self.assertEqual(self._learn(["刻托"], {key: {((0.3,),), ((0.1,),), ((0.6,),)}}), ["刻托"])

    def test_nests_never_learned(self):
        key = self.BossBook.norm("新首领名")
        self.assertEqual(self._learn(["新首领名"], {key: {((1,),), ((2,),)}}, nests={key}), [])

    def test_not_found_prunes_learned_target(self):
        src = (WORKING / "src" / "task" / "BookSelect.py").read_text(encoding="utf-8")
        self.assertIn("BossBook.forget_name(category, BossBook.realm_of(target))", src)
        self.assertIn("scan['screens'].setdefault(key, set()).add(page.sig[0]", src)


if __name__ == "__main__":
    unittest.main()
