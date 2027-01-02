"""第三方内置插件 ok-cloud-pointer-lock 适配回归（v1.1.0）。

检查：版本/清单、无自更新入口、默认关闭（_enabled=False）、桥接初始 fake、MIT 许可在位。
跑法：在 OKWW-GB 下 QT_QPA_PLATFORM=offscreen PYTHONPATH=<working> <python> -m unittest discover -s tools/tests -p test_ok_cloud_pointer_lock.py
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working" / "ok_import" / "ok_cloud_pointer_lock"


class CloudPointerLock110Test(unittest.TestCase):

    def test_manifest_and_license(self):
        manifest = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["file_name"], "ok_cloud_pointer_lock")
        self.assertEqual(manifest["version"], "1.1.0")
        self.assertEqual(manifest["author"], "Ryshcyn")
        self.assertEqual(manifest["tasks"], [["CloudPointerLockTask", "CloudPointerLockTask"]])
        self.assertTrue((PLUGIN / "LICENSE").is_file())

    def test_self_update_removed_and_defaults_off_fake(self):
        source = (PLUGIN / "CloudPointerLockTask.py").read_text(encoding="utf-8")
        self.assertFalse((PLUGIN / "plugin_updater.py").exists())
        for needle in ("install_updater_ui", "plugin_updater"):
            self.assertNotIn(needle, source)
        self.assertIn("'_enabled': False", source)
        self.assertIn("mode: 'fake'", source)
        self.assertIn("def _install_cursor_hook", source)
        self.assertIn("_CFG_MENU_CURSOR", source)


if __name__ == '__main__':
    unittest.main()
