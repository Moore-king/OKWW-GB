"""Basic Options 里插件键的跨启动保留回归（2026-12-26 维护者反馈：悬浮按键框设置重启后失效/两处开关不一致）。

根因：插件（ok_coco_battle v2.8.0 起）把「悬浮按键框」「按键框位置」加进宿主 Basic Options；但宿主
OK 初始化时先建 Basic Options Config（此时 default 只有宿主自己的键），Config.__init__ 的 verify_config
只保留 default_config 里的键 → 插件键被删掉并覆盖文件；插件加载后再按默认值(关/上方)注册回去 →
用户设置每次重启被重置。修复：GlobalConfig.register_basic_options 建 Config 前
`_keep_saved_plugin_basic_options` 把「已保存但不在宿主默认里」的键按保存值并进默认（先标 hidden，
插件加载后 add_settings 覆盖成正式分组/说明/下拉）。

运行（宿主内嵌 python，offscreen，PYTHONPATH 需含内置 ok_coco_battle 与宿主 working）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_basic_options_persist.py" -v
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[2]
WORKING = ROOT / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
PLUGIN = WORKING / "ok_import" / "ok_coco_battle"
for p in (str(WORKING), str(PLUGIN)):
    if p not in sys.path:
        sys.path.insert(0, p)


class BasicOptionsPluginKeysPersistTest(unittest.TestCase):

    def setUp(self):
        from ok.util.config import Config
        self.Config = Config
        self._old_folder = Config.config_folder
        self.tmp = tempfile.mkdtemp(prefix="okww_basic_")
        Config.config_folder = self.tmp
        self.addCleanup(self._restore)

    def _restore(self):
        self.Config.config_folder = self._old_folder
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_saved(self, data):
        with open(os.path.join(self.tmp, "Basic Options.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)

    def _disk(self):
        with open(os.path.join(self.tmp, "Basic Options.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def _register(self):
        from ok.util.GlobalConfig import GlobalConfig, register_basic_options
        gc = GlobalConfig({})
        cfg = register_basic_options(gc)
        opt = gc.config_options["Basic Options"]
        return cfg, opt

    def test_saved_plugin_keys_survive_host_startup(self):
        self._write_saved({"悬浮按键框": True, "按键框位置": "下方", "Old Removed Host Key": 1})
        cfg, opt = self._register()
        self.assertIs(cfg.get("悬浮按键框"), True)
        self.assertEqual(cfg.get("按键框位置"), "下方")
        # 插件加载前的占位：未知键先隐藏，避免设置页在插件没注册元数据前渲染成裸行
        self.assertEqual(opt.config_type.get("悬浮按键框"), {"hidden": True})
        self.assertEqual(opt.config_type.get("Old Removed Host Key"), {"hidden": True})
        disk = self._disk()
        self.assertIs(disk.get("悬浮按键框"), True)
        self.assertEqual(disk.get("按键框位置"), "下方")

    def test_plugin_registration_keeps_user_values_and_sets_metadata(self):
        from coco_src.keybar import PLACE, SHOW, add_settings
        self._write_saved({SHOW: True, PLACE: "下方"})
        cfg, opt = self._register()
        # 模拟插件加载：register_keybar_basic_settings -> add_settings + 缺键才补默认
        add_settings(opt)
        for key, default in ((SHOW, False), (PLACE, "上方")):
            if key not in cfg:
                cfg[key] = default
        self.assertIs(cfg.get(SHOW), True)          # 用户值没被默认 False 冲掉
        self.assertEqual(cfg.get(PLACE), "下方")
        self.assertEqual(opt.config_type.get(SHOW), {"group": "Game", "sub_configs": {True: [PLACE]}})
        self.assertEqual(opt.config_type.get(PLACE), {"type": "drop_down", "options": ["上方", "下方"]})
        self.assertIs(opt.default_config.get(SHOW), False)

    def test_global_configs_path_preserves_plugin_keys(self):
        # 宿主真实启动路径：config.py 的 global_configs 里就带 create_basic_options(enable_blur=True)，
        # Config 在 GlobalConfig.__init__ 时创建（比 register_basic_options 更早）——同样要保住插件键。
        from ok.util.GlobalConfig import GlobalConfig, create_basic_options
        self._write_saved({"悬浮按键框": True, "按键框位置": "下方"})
        gc = GlobalConfig([create_basic_options(enable_blur=True)])
        cfg = gc.get_config("Basic Options")
        self.assertIs(cfg.get("悬浮按键框"), True)
        self.assertEqual(cfg.get("按键框位置"), "下方")

    def test_fresh_install_registers_plugin_defaults(self):
        from coco_src.keybar import PLACE, SHOW, add_settings
        cfg, opt = self._register()
        self.assertNotIn(SHOW, cfg)                  # 没保存过：宿主这里不管，插件注册时补默认
        add_settings(opt)
        for key, default in ((SHOW, False), (PLACE, "上方")):
            if key not in cfg:
                cfg[key] = default
        self.assertIs(cfg.get(SHOW), False)
        self.assertEqual(cfg.get(PLACE), "上方")

    def test_host_defaults_unchanged(self):
        self._write_saved({"悬浮按键框": False, "Basic Option": False})
        cfg, opt = self._register()
        self.assertEqual(cfg.get("Basic Option"), False)
        self.assertIn("Trigger Interval", cfg)
        self.assertEqual(len([k for k in opt.default_config if k == "悬浮按键框"]), 1)


if __name__ == "__main__":
    unittest.main()
