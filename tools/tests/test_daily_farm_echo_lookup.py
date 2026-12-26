"""每日任务附加「传送并刷 4C 声骸」在 coco 提供者接管后的任务查找回归。

根因：v4.0.1.13 起刷 4C 由 ok_coco_battle 的 coco 任务接管（战斗提供者把宿主原生
FarmEchoTask 原地换成 coco_src.combat_tasks.FarmEchoTask，类对象不同）：
DailyTask.validate_additional_tasks / run_additional_tasks 里
`get_task_by_class(FarmEchoTask)` 返回 None → `.config` / `run_task_by_class` 抛
AttributeError，每日任务启用「Teleport and Farm 4C Echo」时直接失败。
修复：DailyTask.farm_echo_task() 按类找不到时退回 executor.get_task_by_class_name('FarmEchoTask')；
validate 对 None 容错；run_additional_tasks 改为 run_farm_echo_task()（用解析到的实例运行，
`info` 共享/还原与 run_task_by_class 一致）。

运行（宿主内嵌 python，offscreen）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_daily_farm_echo_lookup.py" -v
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


class _CocoFarmEchoTask:
    """替身：coco 版刷 4C 任务（类名也叫 FarmEchoTask，但与宿主类对象不同）。"""

    def __init__(self, teleport="No"):
        self.config = {"Teleport to Boss": teleport}
        self.info = {"old": 1}
        self.ran = 0
        self.info_during_run = None

    def run(self):
        self.ran += 1
        self.info_during_run = self.info


class _HostFarmEchoTask:
    def __init__(self):
        self.config = {"Teleport to Boss": "Teleport to Boss in F2 Menu"}
        self.info = {}
        self.ran = 0

    def run(self):
        self.ran += 1


class DailyFarmEchoLookupTest(unittest.TestCase):

    def setUp(self):
        from src.task.DailyTask import DailyTask
        self.DailyTask = DailyTask

    def _task(self, by_class=None, by_name=None, config=None):
        task = object.__new__(self.DailyTask)
        task._executor = SimpleNamespace(
            get_task_by_class=lambda cls: by_class,
            get_task_by_class_name=(lambda name: by_name if name == "FarmEchoTask" else None))
        # 实例上直接挂方法替身（不经 Qt/app）
        task.get_task_by_class = lambda cls: by_class
        task.config = config or {}
        task.info = {"shared": 1}
        task.tr = lambda message: message
        task.log_info = lambda *a, **k: None
        task.log_error = lambda *a, **k: None
        return task

    def test_falls_back_to_class_name_when_provider_replaced_task(self):
        coco = _CocoFarmEchoTask()
        task = self._task(by_class=None, by_name=coco)
        self.assertIs(task.farm_echo_task(), coco)

    def test_prefers_class_lookup_when_native_task_active(self):
        host = _HostFarmEchoTask()
        task = self._task(by_class=host, by_name=_CocoFarmEchoTask())
        self.assertIs(task.farm_echo_task(), host)

    def test_validate_uses_fallback_and_keeps_the_teleport_check(self):
        from src.task.DailyTask import ADDITIONAL_TASKS, TELEPORT_AND_FARM_4C_ECHO
        cfg = {ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO]}
        coco = _CocoFarmEchoTask(teleport="No")
        task = self._task(by_class=None, by_name=coco, config=cfg)
        with self.assertRaises(Exception) as ctx:
            task.validate_additional_tasks()
        self.assertIn("Teleport to Boss", str(ctx.exception))
        coco.config["Teleport to Boss"] = "Teleport to Boss in F2 Menu"
        self.assertTrue(task.validate_additional_tasks())

    def test_validate_tolerates_no_task_found(self):
        from src.task.DailyTask import ADDITIONAL_TASKS, TELEPORT_AND_FARM_4C_ECHO
        task = self._task(by_class=None, by_name=None,
                          config={ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO]})
        self.assertTrue(task.validate_additional_tasks())

    def test_run_additional_tasks_runs_coco_task_and_restores_info(self):
        from src.task.DailyTask import ADDITIONAL_TASKS, TELEPORT_AND_FARM_4C_ECHO
        coco = _CocoFarmEchoTask(teleport="Teleport to Boss in F2 Menu")
        task = self._task(by_class=None, by_name=coco,
                          config={ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO]})
        task.run_additional_tasks()
        self.assertEqual(coco.ran, 1)
        self.assertIs(coco.info_during_run, task.info)   # 运行期间共享 info
        self.assertEqual(coco.info, {"old": 1})          # 结束后还原

    def test_run_additional_tasks_without_task_logs_instead_of_crashing(self):
        from src.task.DailyTask import ADDITIONAL_TASKS, TELEPORT_AND_FARM_4C_ECHO
        errors = []
        task = self._task(by_class=None, by_name=None,
                          config={ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO]})
        task.log_error = lambda *a, **k: errors.append(a)
        task.run_additional_tasks()  # 不抛
        self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
