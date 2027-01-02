"""关于页口径回归（2026-12-26 维护者要求）。

- config.py `links`：GitHub 指向本项目 Moore-king/OKWW-GB；无 discord；QQ群链接 qm.qq.com/q/k7bwyq5zpe；
- AboutTab「相关项目」：只留 ok-script / ok-script 应用模板 + 鸣潮相关项目（原版 ok-ww 上游、ok_coco_battle、
  ok-team-workshop-GB、okwwgb-plugin-guide，以及 v4.0.1.15 起内置的两个第三方插件上游 Ryshcyn/ok-cube-duel、
  Ryshcyn/ok-cloud-pointer-lock；2027-01-02 起新增两插件跟随的上游 wk321425/coco-ww 与
  wk321425/coco-ww-char-code；2027-01-02 晚内置第 5 个第三方插件后新增 Ryshcyn/ok-darts），
  其它游戏全部移除；与当前 github 同 URL 的项目照旧过滤。
- 2027-01-02 21:55 括号表述口径：官方原版 / 本项目插件 / 插件上游 / 工坊上游 / 第三方插件 / 插件开发指南。

运行（宿主内嵌 python，offscreen）：
    ok-ww\\data\\apps\\ok-ww\\python\\python.exe -m unittest discover -s tools\\tests -p "test_about_links.py" -v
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

EXPECTED_URLS = [
    "https://github.com/ok-oldking/ok-script",
    "https://github.com/ok-oldking/ok-script-app",
    "https://github.com/ok-oldking/ok-wuthering-waves",
    "https://github.com/Moore-king/ok_coco_battle",
    "https://github.com/wk321425/coco-ww",
    "https://github.com/wk321425/coco-ww-char-code",
    "https://github.com/Moore-king/ok-team-workshop-GB",
    "https://github.com/Moore-king/okwwgb-plugin-guide",
    "https://github.com/Ryshcyn/ok-cube-duel",
    "https://github.com/Ryshcyn/ok-cloud-pointer-lock",
    "https://github.com/Ryshcyn/ok-darts",
]
EXPECTED_NAMES = [
    "ok-script",
    "__APP_TEMPLATE__",
    "ok-ww（官方原版）",
    "ok_coco_battle（本项目插件）",
    "coco-ww（插件上游）",
    "coco-ww-char-code（工坊上游）",
    "ok-team-workshop-GB（本项目插件）",
    "okwwgb-plugin-guide（插件开发指南）",
    "ok-cube-duel（第三方插件）",
    "ok-cloud-pointer-lock（第三方插件）",
    "ok-darts（第三方插件）",
]
REMOVED_URLS = [
    "https://github.com/ok-oldking/ok-gf2",
    "https://github.com/Sanheiii/ok-star-resonance",
    "https://github.com/BnanZ0/ok-duet-night-abyss",
    "https://github.com/baoxin1100/ok-kes",
    "https://github.com/YunLiuZ/ok-Onmyoji",
    "https://github.com/AliceJump/ok-end-field",
    "https://github.com/BnanZ0/ok-neverness-to-everness",
    "https://github.com/GodRaymond233/ok-bd2",
    "https://github.com/longer-sausage/ok-ap",
]


class AboutLinksTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import config as config_module
        cls.links = config_module.config["links"]

    def test_links_point_to_this_project_and_qq_group(self):
        for locale in ("default", "zh_CN"):
            links = self.links[locale]
            self.assertEqual(links.get("github"), "https://github.com/Moore-king/OKWW-GB")
            self.assertEqual(links.get("qq_group"), "https://qm.qq.com/q/k7bwyq5zpe")
            self.assertNotIn("discord", links)
            self.assertNotIn("discord.gg", str(links))
            self.assertIn("faq", links)

    def test_other_projects_only_framework_and_wuthering_waves(self):
        from ok.ui.qt.about.AboutTab import AboutTab
        projects = AboutTab._other_projects({"links": self.links["zh_CN"]})
        urls = [p["url"] for p in projects]
        self.assertEqual(urls, EXPECTED_URLS)
        expected_names = [AboutTab.tr_static("ok-script App Template") if name == "__APP_TEMPLATE__" else name
                          for name in EXPECTED_NAMES]
        self.assertEqual([p["name"] for p in projects], expected_names)
        for removed in REMOVED_URLS:
            self.assertNotIn(removed, urls)

    def test_current_github_project_is_filtered_out(self):
        # 旧行为保留：与当前 links.github 相同的项目不在「相关项目」里重复列出
        from ok.ui.qt.about.AboutTab import AboutTab
        projects = AboutTab._other_projects(
            {"links": {"default": {"github": "https://github.com/ok-oldking/ok-wuthering-waves/"}}})
        urls = [p["url"] for p in projects]
        self.assertNotIn("https://github.com/ok-oldking/ok-wuthering-waves", urls)
        self.assertEqual(len(urls), len(EXPECTED_URLS) - 1)


if __name__ == "__main__":
    unittest.main()
