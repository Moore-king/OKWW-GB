"""Mutual exclusion between official SquareUpTask and ok-cube-duel trigger task."""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

WORKING = Path(__file__).resolve().parents[2] / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))

from ok.core.task_manager import TaskManager  # noqa: E402
from ok.task.task import BaseTask, TriggerTask  # noqa: E402


class _Cfg(dict):
    def __init__(self, path=None):
        super().__init__()
        self.config_file = path


class _Trigger(TriggerTask):
    """Lightweight TriggerTask that skips heavy BaseTask init/disable."""

    def __init__(self, name, group="square_up", enabled=False, path=None, imported=False):
        self.name = name
        self._enabled = bool(enabled)
        self.exclusive_group = group
        self.config = _Cfg(path)
        self.config["_enabled"] = bool(enabled)
        self.import_namespace = "ok_cube_duel" if imported else None
        self._executor = None

    def disable(self):
        self._enabled = False
        self.config["_enabled"] = False


def _enable(task):
    """Run real TriggerTask.enable with BaseTask.enable stubbed to just flip the flag."""
    orig = BaseTask.enable
    BaseTask.enable = lambda self: setattr(self, "_enabled", True)
    try:
        task.enable()
    finally:
        BaseTask.enable = orig


class TriggerExclusiveTest(unittest.TestCase):
    def _pair(self, theirs=True, ours=True):
        a = _Trigger("方块对决·命运博弈", enabled=theirs)
        b = _Trigger("自动对局", enabled=ours, imported=True)
        ex = types.SimpleNamespace(trigger_tasks=[a, b])
        a._executor = b._executor = ex
        return a, b, ex

    def test_enable_one_disables_peer(self):
        a, b, _ = self._pair(theirs=True, ours=True)
        _enable(b)
        self.assertTrue(b.enabled)
        self.assertFalse(a.enabled)
        self.assertFalse(a.config["_enabled"])
        self.assertTrue(b.config["_enabled"])

    def test_enable_official_disables_plugin(self):
        a, b, _ = self._pair(theirs=False, ours=True)
        _enable(a)
        self.assertTrue(a.enabled)
        self.assertFalse(b.enabled)
        self.assertFalse(b.config["_enabled"])

    def test_other_group_and_ungrouped_untouched(self):
        a, b, ex = self._pair(theirs=True, ours=False)
        c = _Trigger("其它任务", group="other", enabled=True)
        d = _Trigger("无组任务", group=None, enabled=True)
        c._executor = d._executor = ex
        ex.trigger_tasks += [c, d]
        _enable(b)
        self.assertFalse(a.enabled)
        self.assertTrue(c.enabled)
        self.assertTrue(d.enabled)

    def test_startup_keeps_most_recently_enabled(self):
        with tempfile.TemporaryDirectory() as td:
            pa = Path(td) / "Official.json"
            pb = Path(td) / "Cube.json"
            pa.write_text("{}", encoding="utf-8")
            pb.write_text("{}", encoding="utf-8")
            now = 1_700_000_000
            os.utime(pa, (now, now))
            os.utime(pb, (now + 100, now + 100))
            a = _Trigger("官方", enabled=True, path=str(pa))
            b = _Trigger("插件", enabled=True, path=str(pb), imported=True)
            mgr = object.__new__(TaskManager)
            mgr.task_executor = types.SimpleNamespace(trigger_tasks=[a, b])
            mgr._enforce_exclusive_triggers()
            self.assertFalse(a.enabled)
            self.assertTrue(b.enabled)
            # 反向：官方更新 → 保留官方
            os.utime(pb, (now, now))
            os.utime(pa, (now + 200, now + 200))
            a._enabled = b._enabled = True
            a.config["_enabled"] = b.config["_enabled"] = True
            mgr._enforce_exclusive_triggers()
            self.assertTrue(a.enabled)
            self.assertFalse(b.enabled)
            self.assertFalse(b.config["_enabled"])

    def test_startup_tie_prefers_builtin(self):
        a = _Trigger("官方", enabled=True, path=None)
        b = _Trigger("插件", enabled=True, path=None, imported=True)
        mgr = object.__new__(TaskManager)
        mgr.task_executor = types.SimpleNamespace(trigger_tasks=[a, b])
        mgr._enforce_exclusive_triggers()
        self.assertTrue(a.enabled)
        self.assertFalse(b.enabled)

    def test_single_enabled_noop(self):
        a, b, _ = self._pair(theirs=False, ours=False)
        b._enabled = True
        b.config["_enabled"] = True
        mgr = object.__new__(TaskManager)
        mgr.task_executor = a.executor
        mgr._enforce_exclusive_triggers()
        self.assertTrue(b.enabled)
        self.assertFalse(a.enabled)


if __name__ == "__main__":
    unittest.main()
