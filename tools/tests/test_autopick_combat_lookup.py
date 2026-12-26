"""自动拾取 / 宿主战斗任务查找回归（2026-12-26 群友反馈：自动拾取开启后自动被关掉）。

根因：v4.0.1.13 起自动战斗由 ok_coco_battle 的 coco 任务接管（战斗提供者把宿主原生 AutoCombatTask 原地
换成 coco_src.combat_tasks.AutoCombatTask，类对象不同）：AutoPickTask.run 里
`get_task_by_class(AutoCombatTask)` 返回 None → `combat.check_abyss_start(False)` 抛 AttributeError →
TaskExecutor 把触发器任务 disable（界面上的「自动拾取」开关被自动关掉）。
修复：AutoPickTask.combat_task() 按类找不到时按类名兜底 executor.get_task_by_class_name('AutoCombatTask')，
_check_abyss_start 在 combat 为 None 时返回 False；BaseCombatTask.switch_healer_enabled 同法兜底。

运行（宿主内嵌 python，offscreen）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_autopick_combat_lookup.py" -v
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))


class _CocoCombatTask:
    """替身：coco 版归一化任务（类名也叫 AutoCombatTask，但与宿主类对象不同）。"""

    def __init__(self, switch_healer=True):
        self.calls = []
        self.config = {'Switch to Healer before and after Combat': switch_healer}

    def check_abyss_start(self, has_f):
        self.calls.append(has_f)
        return 'checked'


AutoCombatTask = _CocoCombatTask
AutoCombatTask.__name__ = 'AutoCombatTask'


class _HostCombatTask:
    def __init__(self):
        self.config = {'Switch to Healer before and after Combat': False}

    def check_abyss_start(self, has_f):
        return 'host-checked'


class AutoPickCombatLookupTest(unittest.TestCase):

    def setUp(self):
        from src.task.AutoPickTask import AutoPickTask
        self.AutoPickTask = AutoPickTask

    def _task(self, by_class=None, by_name=None):
        task = object.__new__(self.AutoPickTask)
        # Task.executor 是只读属性（返回 _executor）；真 get_task_by_class 委派给 executor.get_task_by_class
        task._executor = SimpleNamespace(
            get_task_by_class=lambda cls: by_class,
            get_task_by_class_name=(lambda name: by_name if name == 'AutoCombatTask' else None))
        return task

    def test_falls_back_to_class_name_when_provider_replaced_task(self):
        coco = _CocoCombatTask()
        task = self._task(by_class=None, by_name=coco)
        self.assertIs(task.combat_task(), coco)

    def test_prefers_host_class_lookup_when_native_task_active(self):
        host = _HostCombatTask()
        task = self._task(by_class=host, by_name=_CocoCombatTask())
        self.assertIs(task.combat_task(), host)

    def test_check_abyss_start_calls_combat_and_tolerates_none(self):
        coco = _CocoCombatTask()
        self.assertEqual(self.AutoPickTask._check_abyss_start(None, False), False)
        self.assertEqual(self.AutoPickTask._check_abyss_start(None, True), False)
        self.assertEqual(self.AutoPickTask._check_abyss_start(coco, True), 'checked')
        self.assertEqual(coco.calls, [True])

    def test_no_combat_task_at_all_returns_none_without_raising(self):
        task = self._task(by_class=None, by_name=None)
        self.assertIsNone(task.combat_task())
        # 模拟 run 里 f 找不到时走到的分支：不再抛 AttributeError
        self.assertEqual(self.AutoPickTask._check_abyss_start(task.combat_task(), False), False)

    def test_switch_healer_enabled_uses_name_fallback_for_host_tasks(self):
        from src.task.BaseCombatTask import BaseCombatTask
        fake = SimpleNamespace(owns_switch_healer_config=False,
                               get_task_by_class=lambda cls: None,
                               executor=SimpleNamespace(get_task_by_class_name=lambda name: coco if name == 'AutoCombatTask' else None))
        coco = _CocoCombatTask(switch_healer=True)
        self.assertTrue(BaseCombatTask.switch_healer_enabled(fake))
        coco.config['Switch to Healer before and after Combat'] = False
        self.assertFalse(BaseCombatTask.switch_healer_enabled(fake))
        fake.executor = SimpleNamespace(get_task_by_class_name=lambda name: None)
        self.assertFalse(BaseCombatTask.switch_healer_enabled(fake))


if __name__ == '__main__':
    unittest.main()
