"""ok-darts 内置副本适配回归（2027-01-02 内置第 5 个第三方插件）。

- 内置副本 ok_import/ok_darts 与本地仓 ../ok-darts HEAD 逐文件一致（忽略 .git/.gitignore/__pycache__/settings.json）；
- manifest（file_name=ok_darts / tasks=[["DartsBattleTask","DartsBattleTask"]] / author=Ryshcyn / version=1.0.3）
  + 上游仓库 main 的 MIT LICENSE 在位；宿主 import_plugin_class 能加载任务类且为 TriggerTask；
- input_driver 不再依赖 Playwright 已移除的私有接口：用只提供 move() 的假 Mouse 走 _move_cdp_relative，
  验证 page.mouse.move 按步调用、虚拟光标留在安全区、桥接 setDelta/clearDelta 成对、recenter 只改驱动字段；
- geometry 抽查：choose_target 收尾（60→T20 / 40→D20 / 170→T20）与 score_at_pixel 落点（靶心 / T20）。

运行（宿主内嵌 python，offscreen）：
    QT_QPA_PLATFORM=offscreen PYTHONPATH="<working>" python -m unittest discover -s tools/tests -p test_ok_darts_adapter.py -v
"""
from __future__ import annotations

import asyncio
import importlib
import json
import os
import subprocess
import sys
import types
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
BUNDLED = WORKING / "ok_import" / "ok_darts"
LOCAL_REPO = ROOT.parent / "ok-darts"
if str(WORKING) not in sys.path:
    sys.path.insert(0, str(WORKING))

IGNORED = {".git", ".gitignore", "__pycache__", "settings.json"}


class OkDartsAdapterTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from ok.core.plugins import import_plugin_class
        cls.task_cls = import_plugin_class(str(BUNDLED), ("DartsBattleTask", "DartsBattleTask"))
        pkg = cls.task_cls.__module__.split(".")[0]
        cls.driver_mod = importlib.import_module(pkg + ".input_driver")
        cls.geom = importlib.import_module(pkg + ".geometry")

    def test_manifest_and_license(self):
        manifest = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["file_name"], "ok_darts")
        self.assertEqual(manifest["author"], "Ryshcyn")
        self.assertEqual(manifest["version"], "1.0.3")
        self.assertEqual(manifest["tasks"], [["DartsBattleTask", "DartsBattleTask"]])
        license_text = (BUNDLED / "LICENSE").read_text(encoding="utf-8")
        self.assertTrue(license_text.startswith("MIT License"))
        self.assertIn("Ryshcyn", license_text)
        self.assertIn("OKWW-GB 适配版说明", (BUNDLED / "README.md").read_text(encoding="utf-8"))

    def test_task_class_is_trigger_task(self):
        from ok import TriggerTask
        self.assertTrue(issubclass(self.task_cls, TriggerTask))
        modules = [m for m in sys.modules if "plugin_updater" in m]
        self.assertEqual(modules, [])

    def test_bundle_matches_local_repo_head(self):
        if not (LOCAL_REPO / ".git").exists():
            self.skipTest("本地 ok-darts 仓不存在")
        files = subprocess.run(["git", "-C", str(LOCAL_REPO), "ls-files"], capture_output=True, text=True).stdout.split()
        expected = sorted(f for f in files if Path(f).name not in IGNORED and not f.startswith(".git"))
        bundled = sorted(p.relative_to(BUNDLED).as_posix() for p in BUNDLED.rglob("*")
                         if p.is_file() and "__pycache__" not in p.parts and p.name not in IGNORED)
        self.assertEqual(bundled, expected)
        for rel in expected:
            head = subprocess.run(["git", "-C", str(LOCAL_REPO), "show", f"HEAD:{rel}"], capture_output=True).stdout
            local = (BUNDLED / rel).read_bytes()
            self.assertEqual(local, head, rel)

    def test_source_has_no_removed_playwright_private_api(self):
        code = "\n".join(line for line in (BUNDLED / "input_driver.py").read_text(encoding="utf-8").splitlines()
                         if not line.strip().startswith("#"))
        for forbidden in ("mouse._x", "mouse._y", "mouse._dispatch", "._dispatch("):
            self.assertNotIn(forbidden, code)

    def test_cdp_relative_move_uses_public_mouse_move(self):
        driver = self.driver_mod.DartsInputDriver(prefer_cdp_cloud=True)
        events = []

        class FakeMouse:  # 与 Playwright 1.65 的 Mouse 一样：只有 move，没有 _x/_y/_dispatch
            async def move(self, x, y):
                events.append(("move", round(float(x), 1), round(float(y), 1)))

        class FakePage:
            def __init__(self):
                self.mouse = FakeMouse()

            def is_closed(self):
                return False

            async def evaluate(self, script):
                if "window.__okDartsAimBridge = bridge" in script:
                    events.append(("bridge",))
                    return None
                if "__okDartsAimBridge.setDelta(" in script:
                    events.append(("setDelta", script.split("setDelta(", 1)[1].split(")", 1)[0]))
                    return None
                if "clearDelta" in script:
                    events.append(("clearDelta",))
                    return None
                if "getDiag" in script:
                    events.append(("getDiag",))
                    return {"moves": 2}
                events.append(("bridge",))
                return None

        class FakeLoop:
            def is_running(self):
                return True

        class FakeCapture:
            def __init__(self):
                self.page = FakePage()
                self.loop = FakeLoop()
                self.width = 1280.0
                self.height = 720.0

            def run_in_loop(self, coro):
                return asyncio.run(coro)

        class FakeBrowserInteraction:
            def __init__(self):
                self.capture = FakeCapture()

        inter = FakeBrowserInteraction()
        task = types.SimpleNamespace(frame=__import__("numpy").zeros((720, 1280, 3), dtype="uint8"),
                                     executor=types.SimpleNamespace(interaction=inter))
        ok = driver._move_cdp_relative(task, 44.0, -22.0)
        self.assertTrue(ok)
        self.assertEqual(driver.get_last_bridge_diag(), {"moves": 2})
        # 虚拟光标从视口中心 (640, 360) 起步，按 2 步走 (22,-11)/(44,-22)，不贴边
        self.assertEqual(events, [
            ("bridge",),
            ("setDelta", "22, -11"), ("move", 662.0, 349.0), ("clearDelta",),
            ("setDelta", "22, -11"), ("move", 684.0, 338.0), ("clearDelta",),
            ("clearDelta",),  # finally 兜底清空
            ("getDiag",),
        ])
        self.assertEqual((driver._cdp_x, driver._cdp_y), (684.0, 338.0))

        # recenter：只复位驱动自持虚拟光标，不碰 Mouse 私有字段、不需要协程
        driver.recenter_cdp_cursor(task)
        self.assertEqual((driver._cdp_x, driver._cdp_y), (640.0, 360.0))

    def test_geometry_checkout_and_scoring(self):
        geom = self.geom
        self.assertEqual(geom.choose_target(60).code, "T20")
        self.assertEqual(geom.choose_target(40).code, "D20")
        self.assertEqual(geom.choose_target(50).code, "DBULL")
        self.assertEqual(geom.choose_target(170).code, "T20")
        self.assertEqual(geom.score_at_pixel(960.0, 540.0, 1920, 1080), (50, "DBULL"))
        t20 = geom.TARGET_BY_CODE["T20"]
        px, py = t20.pixel_pos(1920, 1080)
        self.assertEqual(geom.score_at_pixel(px, py, 1920, 1080), (60, "T20"))


if __name__ == "__main__":
    unittest.main()
