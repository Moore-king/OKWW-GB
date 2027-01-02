"""不碰账号的端到端测试 1：隔离目录启动真实 OKWW-GB，验证插件页签/任务/开关/记录器钩子/退出清理。

用法（用宿主内嵌 python 或任意 Python 3.12+）：
    python tools\\tests\\e2e_isolated_host.py
    python tools\\tests\\e2e_isolated_host.py --zip dist\\OKWW-GB_v4.0.7.01_share.zip --keep

流程：解压发行包到临时目录 → 写隔离配置（禁止自动开游戏/自动更新/快捷方式）→
用包内 python.exe 运行探针：按 stealth_main 同样顺序 install/configure/OK.start，
离屏 Qt 启动真实主窗口 → 检查插件页签/任务/记录器钩子 → 通过 PluginTab 停用/启用
ok_coco_battle → 关闭主窗口 → 校验记录器补丁卸下/退出清理 → 输出 JSON 报告。
全程不启动任务、不向游戏发键鼠、不改真实用户 AppData 配置。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ZIP = ROOT / "dist" / "OKWW-GB_v4.0.7.01_share.zip"

PROBE = r'''
import json, os, sys, time, traceback

WORK = os.getcwd()
sys.path.insert(0, WORK)
REPORT = os.environ["E2E_REPORT"]
STATE = {}

def _hard_exit(code):
    # offscreen Qt 在进程正常退出(DLL_PROCESS_DETACH)时会访问已卸载的原生对象而 0xC0000005；
    # 测试环境用 TerminateProcess 直接结束进程、保留真实退出码，避免把环境缺陷当成产品失败。
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k.TerminateProcess.restype = wintypes.BOOL
        k.TerminateProcess(k.GetCurrentProcess(), int(code) & 0xFFFFFFFF)
    except Exception:
        os._exit(code)

def save(data):
    with open(REPORT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

def _baseww():
    try:
        from coco_src.task.BaseWWTask import BaseWWTask
        STATE["BaseWWTask"] = BaseWWTask
        return BaseWWTask
    except ImportError:
        return STATE.get("BaseWWTask")

def snapshot_probe(win, tm, QApplication):
    from ok.task.task import ExecutorOperation
    cls = _baseww()
    BaseWWTask = cls if cls is not None else object
    controller = getattr(win, "_imported_tab_controller", None)
    def tabs(ns):
        objs = (controller.custom_tabs.get(ns, []) if controller else [])
        return sorted(type(w).__name__ for w in objs)
    def entry(ns):
        return tm.imported_scripts.get(ns) or {}
    def task_info(ns):
        return [{"name": type(t).__name__,
                 "enabled": bool(getattr(t, "enabled", False)),
                 "cfg_enabled": bool((getattr(t, "config", {}) or {}).get("_enabled"))}
                for t in (entry(ns).get("tasks") or [])]
    def exclusive_guard():
        tasks = list(tm.task_executor.trigger_tasks or [])
        sq = next((t for t in tasks if type(t).__name__ == "SquareUpTask"), None)
        cb = next((t for t in tasks if type(t).__name__ == "CubeDuelBattleTask"), None)
        info = {
            "sq_group": getattr(sq, "exclusive_group", None),
            "cb_group": getattr(cb, "exclusive_group", None),
        }
        if sq is None or cb is None:
            info["missing"] = True
            return info
        old_sq, old_cb = bool(sq._enabled), bool(cb._enabled)
        old_sq_cfg, old_cb_cfg = bool(sq.config.get("_enabled")), bool(cb.config.get("_enabled"))
        sq._enabled = True
        cb._enabled = True
        info["peer_disabled"] = len(cb.disable_exclusive_group_peers())
        info["peer_after_cb"] = bool(cb.enabled)
        info["peer_after_sq"] = bool(sq.enabled)
        sq._enabled = True
        cb._enabled = True
        info["reverse_disabled"] = len(sq.disable_exclusive_group_peers())
        info["reverse_after_sq"] = bool(sq.enabled)
        info["reverse_after_cb"] = bool(cb.enabled)
        sq._enabled = True
        cb._enabled = True
        sq.config["_enabled"] = True
        cb.config["_enabled"] = True
        tm._enforce_exclusive_triggers()
        info["enforce_sq"] = bool(sq.enabled)
        info["enforce_cb"] = bool(cb.enabled)
        info["enforce_cfg_sq"] = bool(sq.config.get("_enabled"))
        info["enforce_cfg_cb"] = bool(cb.config.get("_enabled"))
        sq._enabled, cb._enabled = old_sq, old_cb
        sq.config["_enabled"], cb.config["_enabled"] = old_sq_cfg, old_cb_cfg
        return info
    return {
        "exclusive_guard": exclusive_guard(),
        "pages": sorted(type(p).__name__ for p in win._pages.values()),
        "page_names": sorted((getattr(p, "name", "") or p.objectName()) for p in win._pages.values()),
        "imported_plugins": sorted(tm.imported_scripts),
        "plugin_errors": {ns: list(e.get("errors") or []) for ns, e in tm.imported_scripts.items() if e.get("errors")},
        "tab_errors": {ns: dict(e.get("tab_errors") or {}) for ns, e in tm.imported_scripts.items() if e.get("tab_errors")},
        "coco_tasks": sorted(type(t).__name__ for t in entry("ok_coco_battle").get("tasks") or []),
        "workshop_tasks": sorted(type(t).__name__ for t in entry("ok_team_workshop").get("tasks") or []),
        "coco_tabs": tabs("ok_coco_battle"),
        "workshop_tabs": tabs("ok_team_workshop"),
        "cube_task_info": task_info("ok_cube_duel"),
        "cloud_task_info": task_info("ok_cloud_pointer_lock"),
        "darts_task_info": task_info("ok_darts"),
        "coco_task_info": task_info("ok_coco_battle"),
        "updater_buttons": sorted(ns for ns, tab in (getattr(win, "imported_tabs", {}) or {}).items()
                                  if getattr(tab, "_ok_plugin_update_button", None) is not None),
        "updater_modules": sorted(m for m in sys.modules if "plugin_updater" in m),
        "recorder_installed": getattr(ExecutorOperation, "_axis_recorder", None) is not None,
        "basewwtask_in_team_patched": bool(cls is not None and hasattr(BaseWWTask.in_team, "_axis_rec_original")),
        "executor_operations_patched": hasattr(ExecutorOperation, "axis_mark"),
        "executor_tasks": {
            "onetime": [f"{type(t).__module__}.{type(t).__name__}" for t in (tm.task_executor.onetime_tasks or [])],
            "trigger": [f"{type(t).__module__}.{type(t).__name__}" for t in (tm.task_executor.trigger_tasks or [])],
        },
        "workshop_hook_installed": bool(getattr(__import__('src.task.BaseCombatTask', fromlist=['BaseCombatTask']).BaseCombatTask,
                                                '_ok_team_workshop_team_code_hook', False)),
        "folded_nav": sorted(getattr(win, "_gb_folded_nav_keys", ()) or ()),
    }

def _find_home(win):
    ctrl = getattr(win, "_imported_tab_controller", None)
    for w in (ctrl.custom_tabs.get("ok_coco_battle", []) if ctrl else []):
        if type(w).__name__ == "HomeTab":
            return w
    return None

def run_probe(app):
    QApplication = None
    try:
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        win = app.main_window
        _baseww()
        tm = og.task_manager
        ex = og.executor
        STATE["win"] = win
        STATE["app"] = app
        report = {"stage": "startup", "version": config.get("version"),
                  "window_title": win.windowTitle(),
                  "browser_device": {"nick": (config.get("browser") or {}).get("nick"),
                                     "capture": (config.get("browser") or {}).get("capture")}}
        STATE["report"] = report
        report.update(snapshot_probe(win, tm, QApplication))
        home = _find_home(win)

        # ---- 战斗提供者（v3.0.0）：coco 自动战斗/刷4C 接管宿主同名任务 + 旧配置迁移 ----
        auto_tasks = [t for t in (ex.trigger_tasks or []) if type(t).__name__ == 'AutoCombatTask']
        farm_tasks = [t for t in (ex.onetime_tasks or []) if type(t).__name__ == 'FarmEchoTask']
        home_auto = home._auto_task() if home is not None else None
        home_farm = home._farm_task() if home is not None else None
        def _cfg(name):
            try:
                return json.load(open(os.path.join(WORK, 'configs', name + '.json'), encoding='utf-8'))
            except Exception:
                return None
        def _alias(tasks, name):
            try:
                from ok import OK as _OK
                found = _OK.find_task_by_name(None, tasks, name)
                return type(found).__module__ + '.' + type(found).__name__ if found is not None else None
            except Exception as exc:
                return 'ERR:' + type(exc).__name__
        report["combat_provider"] = {
            "auto_count": len(auto_tasks),
            "auto_module": type(auto_tasks[0]).__module__ if auto_tasks else None,
            "farm_count": len(farm_tasks),
            "farm_module": type(farm_tasks[0]).__module__ if farm_tasks else None,
            "farm_group": getattr(farm_tasks[0], "group_name", None) if farm_tasks else None,
            "home_auto_module": type(home_auto).__module__ if home_auto is not None else None,
            "home_farm_module": type(home_farm).__module__ if home_farm is not None else None,
            "coco_auto_cfg": _cfg("CocoAutoCombatTask"),
            "coco_farm_cfg": _cfg("CocoFarmEchoTask"),
            "native_auto_cfg": _cfg("AutoCombatTask"),
            "alias_auto_found": _alias(ex.trigger_tasks, "AutoCombatTask"),
            "alias_farm_found": _alias(ex.onetime_tasks, "FarmEchoTask"),
            "alias_farm_full_found": _alias(ex.onetime_tasks, "src.task.FarmEchoTask"),
        }
        task_tab = (getattr(win, "imported_tabs", {}) or {}).get("ok_coco_battle")
        farm_cfg_type = getattr(farm_tasks[0], "config_type", {}) if farm_tasks else {}
        farm_defaults = getattr(farm_tasks[0], "default_config", {}) if farm_tasks else {}
        serial_keys = ("Which Weekly Boss to Teleport", "Which Boss Challenge to Teleport",
                       "Which Special Nightmare to Teleport")
        name_keys = ("Weekly Boss Name", "Boss Challenge Name")
        report["plugin_task_page"] = {
            "filters": list(task_tab.filter_tabs.keys()) if task_tab is not None else None,
            "hidden_serial_keys": {k: bool((farm_cfg_type.get(k) or {}).get("hidden")) for k in serial_keys},
            "hidden_name_keys": {k: bool((farm_cfg_type.get(k) or {}).get("hidden")) for k in name_keys},
            "serial_keys_retained": all(k in farm_defaults for k in serial_keys),
            "portrait_keys_retained": all(k in farm_defaults for k in ("_weekly_portrait", "_field_portrait", "Cloud Error Restarts")),
            "portrait_editor": bool((farm_cfg_type.get("Which Boss Challenge to Teleport") or {}).get("editor_factory") is not None),
            "section_max_heights": [task_tab.onetime_section.maximumHeight(),
                                    task_tab.trigger_section.maximumHeight()] if task_tab is not None else None,
        }

        # ---- 悬浮按键框（keybar）：创建 / 配置读写 / 位置切换（v2.8.0 起设置存宿主 Basic Options） ----
        kb = {"home_found": home is not None}
        report["keybar"] = kb
        basic = og.global_config.get_config("Basic Options")
        basic_option = (getattr(og.global_config, "config_options", {}) or {}).get("Basic Options")
        kb["basic_has_keys"] = ("悬浮按键框" in basic and "按键框位置" in basic)
        kb["basic_option_meta"] = {
            "show_group": ((getattr(basic_option, "config_type", None) or {}).get("悬浮按键框") or {}).get("group"),
            "show_desc": (getattr(basic_option, "config_description", None) or {}).get("悬浮按键框"),
            "show_sub": ((getattr(basic_option, "config_type", None) or {}).get("悬浮按键框") or {}).get("sub_configs"),
            "place_type": ((getattr(basic_option, "config_type", None) or {}).get("按键框位置") or {}).get("type"),
            "place_options": ((getattr(basic_option, "config_type", None) or {}).get("按键框位置") or {}).get("options"),
        }
        if home is not None:
            # 先切到首页页签，触发真实 showEvent（隐藏重复运行栏控件 + refresh + 建 keybar）
            try:
                win.switch_to(home)
                for _ in range(8):
                    QApplication.processEvents(); time.sleep(0.05)
            except Exception as exc:
                kb["switch_error"] = repr(exc)
            home._ensure_key_bar()
            for _ in range(6):
                QApplication.processEvents(); time.sleep(0.03)
            bar = getattr(home, "_key_bar", None)
            auto_task = home._auto_task()
            kb.update({
                "created": bar is not None,
                "toggle_attr": hasattr(home, "keybar_toggle"),
                "place_attr": hasattr(home, "keybar_place_button"),
                "default_show": basic.get("悬浮按键框", None),
                "default_place": basic.get("按键框位置", None),
                "auto_task_found": auto_task is not None,
                "auto_task_type": type(auto_task).__name__ if auto_task is not None else None,
                "farm_task_found": home._farm_task() is not None,
                "combat_card_hidden": bool(home.combat_card.isHidden()),
                "keybar_toggle_hidden": bool(home.keybar_toggle.isHidden()),
                "host_run_button_hidden": bool(home.run_button.isHidden()),
                "host_status_chip_hidden": bool(home.status_chip.isHidden()),
            })
            if bar is not None:
                basic["悬浮按键框"] = True
                basic["按键框位置"] = "下方"
                home._refresh_keybar()
                kb["cfg_read_show"] = bool(bar._config.get("悬浮按键框"))
                kb["cfg_read_place"] = bar._config.get("按键框位置")
                try:
                    disk = json.load(open(os.path.join(WORK, "configs", "Basic Options.json"), encoding="utf-8-sig"))
                except Exception:
                    disk = {}
                kb["disk_show"] = disk.get("悬浮按键框")
                kb["disk_place"] = disk.get("按键框位置")
                home.keybar_toggle._on = True
                home._on_keybar_toggle()
                kb["toggle_flipped"] = basic.get("悬浮按键框") is False
                home.keybar_toggle._on = False
                home._on_keybar_toggle()
                kb["toggle_flipped_back"] = basic.get("悬浮按键框") is True
                home._on_keybar_place()
                kb["place_flipped"] = basic.get("按键框位置")
                home._on_keybar_place()
                kb["place_flipped_back"] = basic.get("按键框位置")
            # 设置页真实构建：确认「悬浮按键框」「按键框位置」出现在界面控件表里
            try:
                sp = win.setting_tab.page()
                for _ in range(4):
                    QApplication.processEvents(); time.sleep(0.03)
                keys = []
                for section in getattr(sp, "sections", []):
                    keys.extend(section.config_widget_by_key.keys())
                kb["settings_page_keys"] = [k for k in keys if k in ("悬浮按键框", "按键框位置")]
            except Exception as exc:
                kb["settings_page_error"] = repr(exc)
            STATE["home"] = home
            STATE["bar"] = bar
        # ---- 插件页（v4.0.7.00 rev3）：左列插件 + 右头部操作条（无内嵌详情、无更新入口）；侧边栏分组 ----
        ptp2 = {"folded_nav": sorted(getattr(win, "_gb_folded_nav_keys", ()) or ())}
        nav = getattr(win, "navigation", None)
        def _nav_hidden(key):
            try:
                return bool(nav.item(key).isHidden())
            except Exception:
                return None
        ptp2["hidden_flags"] = {k: _nav_hidden(k) for k in ("tasks_page_ok_cube_duel", "tasks_page_ok_darts",
                                                             "tasks_page_ok_cloud_pointer_lock",
                                                             "tasks_page_ok_coco_battle")}
        try:
            ptp2["sections"] = {
                "run": list(nav.section_items("run")),
                "plugin_run": list(nav.section_items("plugin_run")),
                "titles": {k: nav.section_title(k) for k in nav.section_keys()},
            }
        except Exception:
            ptp2["sections"] = {"error": traceback.format_exc()}
        try:
            tab = win.plugin_tab
            def _shot(name):
                folder = os.environ.get("E2E_SHOT_DIR") or ""
                if not folder:
                    return
                try:
                    os.makedirs(folder, exist_ok=True)
                    win.resize(1280, 820)
                    for _ in range(5):
                        QApplication.processEvents(); time.sleep(0.06)
                    tab.grab().save(os.path.join(folder, name + ".png"))
                except Exception:
                    pass
            ptp2["no_detail"] = {"has_task_detail": hasattr(tab, "task_detail"),
                                 "has_detail_stack": hasattr(tab, "detail_stack"),
                                 "has_update_btn": hasattr(tab, "hdr_update_btn"),
                                 "has_task_tabs": hasattr(tab, "task_tabs")}
            def _open_target():
                if not tab.hdr_open_btn.isEnabled():
                    return "disabled"
                tab.hdr_open_btn.click()
                for _ in range(5):
                    QApplication.processEvents(); time.sleep(0.04)
                cur = win.stack.currentWidget()
                tgt = cur.objectName() if cur is not None else None
                win.switch_to(tab)
                for _ in range(4):
                    QApplication.processEvents(); time.sleep(0.04)
                return tgt

            tab.select_plugin("ok_cube_duel")
            for _ in range(6):
                QApplication.processEvents(); time.sleep(0.04)
            ptp2["cube"] = {"title": tab.hdr_title.text(),
                            "fold_text": tab.hdr_fold_btn.text(),
                            "fold_visible": not tab.hdr_fold_btn.isHidden(),
                            "open_visible": not tab.hdr_open_btn.isHidden(),
                            "open_enabled": tab.hdr_open_btn.isEnabled(),
                            "desc": tab.hdr_desc.text(),
                            "desc_visible": not tab.hdr_desc.isHidden(),
                            "toggle_text": tab.hdr_toggle_btn.text(),
                            "search_placeholder": tab.search_edit.placeholderText(),
                            "header_visible": not tab.plugin_header_card.isHidden()}
            _shot("plugin_cube")
            ptp2["open_targets"] = {"ok_cube_duel": _open_target()}
            tab.select_plugin("ok_team_workshop")
            for _ in range(6):
                QApplication.processEvents(); time.sleep(0.04)
            ptp2["workshop"] = {"title": tab.hdr_title.text(),
                                "open_visible": not tab.hdr_open_btn.isHidden(),
                                "open_enabled": tab.hdr_open_btn.isEnabled(),
                                "desc": tab.hdr_desc.text(),
                                "desc_visible": not tab.hdr_desc.isHidden(),
                                "fold_visible": not tab.hdr_fold_btn.isHidden()}
            _shot("plugin_workshop")
            ptp2["open_targets"]["ok_team_workshop"] = _open_target()
            tab.select_plugin("ok_coco_battle")
            for _ in range(6):
                QApplication.processEvents(); time.sleep(0.04)
            ptp2["coco"] = {"title": tab.hdr_title.text(),
                            "open_visible": not tab.hdr_open_btn.isHidden(),
                            "open_enabled": tab.hdr_open_btn.isEnabled(),
                            "desc": tab.hdr_desc.text(),
                            "desc_visible": not tab.hdr_desc.isHidden(),
                            "fold_visible": not tab.hdr_fold_btn.isHidden()}
            ptp2["open_targets"]["ok_coco_battle"] = _open_target()
            # 列表布局：末尾 stretch 还在 + 行固定高度
            try:
                last_item = tab.list_layout.itemAt(tab.list_layout.count() - 1)
                row_policies = {ns: str(row.sizePolicy().verticalPolicy().name) for ns, row in tab._rows.items()}
                ptp2["list"] = {"stretch": bool(last_item is not None and last_item.spacerItem() is not None),
                                "row_policies": row_policies}
            except Exception:
                ptp2["list"] = {"error": traceback.format_exc()}
            # 收纳/固定切换（默认不收纳；ok_darts 手动点一次「从侧边栏收起」）
            tab.select_plugin("ok_darts")
            for _ in range(5):
                QApplication.processEvents(); time.sleep(0.04)
            ptp2["darts"] = {"title": tab.hdr_title.text(),
                             "fold_text": tab.hdr_fold_btn.text(),
                             "open_visible": not tab.hdr_open_btn.isHidden(),
                             "open_enabled": tab.hdr_open_btn.isEnabled(),
                             "desc": tab.hdr_desc.text(),
                             "desc_visible": not tab.hdr_desc.isHidden(),
                             "nav_hidden_before": _nav_hidden("tasks_page_ok_darts")}
            _shot("plugin_darts")
            ptp2["open_targets"]["ok_darts"] = _open_target()
            tab.hdr_fold_btn.click()
            for _ in range(4):
                QApplication.processEvents(); time.sleep(0.03)
            ptp2["darts"]["nav_hidden_after_fold"] = _nav_hidden("tasks_page_ok_darts")
            ptp2["darts"]["fold_text_after_fold"] = tab.hdr_fold_btn.text()
            tab.hdr_fold_btn.click()
            for _ in range(4):
                QApplication.processEvents(); time.sleep(0.03)
            ptp2["darts"]["nav_hidden_after_pin"] = _nav_hidden("tasks_page_ok_darts")
            ptp2["darts"]["fold_text_after_pin"] = tab.hdr_fold_btn.text()
            try:
                ptp2["nav_file"] = json.load(open(os.path.join(WORK, "configs", "plugin_nav.json"), encoding="utf-8"))
            except Exception as exc:
                ptp2["nav_file_error"] = repr(exc)
            # 侧边栏栏目右键移动：把「命运博弈」任务页移到「游戏」分组，落盘后再重置布局
            cube_key = "tasks_page_ok_cube_duel"
            moved = nav.move_item(cube_key, "game")
            ptp2["move"] = {"moved": bool(moved), "section": nav.item_section(cube_key)}
            try:
                ptp2["move"]["file"] = json.load(open(os.path.join(WORK, "configs", "nav_layout.json"), encoding="utf-8"))
            except Exception as exc:
                ptp2["move"]["file_error"] = repr(exc)
            nav.reset_layout()
            ptp2["move"]["reset_section"] = nav.item_section(cube_key)
            ptp2["move"]["reset_order_ok"] = nav.section_items("plugin_run")[:1] == ["tasks_page_ok_cloud_pointer_lock"]
        except Exception:
            ptp2["error"] = traceback.format_exc()
        report["plugin_tab_ui"] = ptp2
        # ---- 按 F 开始战斗：隐藏兼容壳 FStartCombatTask 读取「自动战斗」实时设置 ----
        fk = {}
        try:
            ex = og.executor
            shell = next((t for t in list(ex.trigger_tasks) if type(t).__name__ == 'FStartCombatTask'), None)
            auto = ex.get_task_by_class_name('AutoCombatTask')
            fk['shell'] = type(shell).__name__ if shell is not None else None
            fk['auto'] = type(auto).__name__ if auto is not None else None
            if shell is not None and auto is not None:
                key_on, key_delay = '按 F 开始战斗', 'F 之后等待(秒)'
                old_on = auto.config.get(key_on, True)
                old_delay = auto.config.get(key_delay, 0.0)
                auto.config[key_on] = False
                auto.config[key_delay] = 0.5
                fk['off_delay'] = [bool(shell.enabled), float(shell.f_start_delay)]
                auto.config[key_on] = True
                auto.config[key_delay] = 0.7
                fk['on_delay'] = [bool(shell.enabled), float(shell.f_start_delay)]
                auto.config[key_on] = old_on
                auto.config[key_delay] = old_delay
        except Exception:
            fk['error'] = traceback.format_exc()
        report['fkey_shell'] = fk
        fa = {}
        try:
            import numpy as np
            from coco_src import combat_tasks as ct
            base = ct._CocoAutoCombatTask
            fa['module'] = type(auto).__module__
            fa['has_helpers'] = all(hasattr(ct, n) for n in (
                '_gb_is_black_frame', '_gb_fast_abort_check', '_gb_abort_and_reset', '_GbAbortWatcher', '_gb_note_self_esc'))
            fa['black_zero'] = bool(ct._gb_is_black_frame(np.zeros((64, 64, 3), dtype=np.uint8)))
            fa['black_bright'] = bool(ct._gb_is_black_frame(np.full((64, 64, 3), 40, dtype=np.uint8)))
            fa['overrides'] = all(getattr(ct.AutoCombatTask, n) is not getattr(base, n) for n in (
                'sleep', 'next_frame', 'run_auto_combat', 'send_key', 'send_key_down', 'send_key_up'))
            fa['flags_clear'] = (auto is not None and getattr(auto, '_gb_abort_combat', True) is False
                                 and getattr(auto, '_gb_esc_check_pending', True) is False)
        except Exception:
            fa['error'] = traceback.format_exc()
        report['fast_abort'] = fa
        sw = WORK + os.sep + "configs" + os.sep + "plugin_switches.json"
        report["switch_file_initial"] = os.path.isfile(sw)

        # 真走 PluginTab 的停用/启用路径
        pt = win.plugin_tab
        entry = dict(tm.imported_scripts.get("ok_coco_battle") or {})
        entry["file_name"] = "ok_coco_battle"
        pt.toggle_plugin(entry, False)
        for _ in range(5):
            QApplication.processEvents(); time.sleep(0.05)
        report["after_disable"] = snapshot_probe(win, tm, QApplication)
        report["after_disable"]["switch_file"] = os.path.isfile(sw)
        report["after_disable"]["switch_content"] = (
            json.load(open(sw, encoding="utf-8")) if os.path.isfile(sw) else None)
        old_home = STATE.get("home")
        report["after_disable"]["home_keybar_disposed"] = bool(
            old_home is None or getattr(old_home, "_key_bar", None) is None)

        pt.toggle_plugin(entry, True)
        for _ in range(5):
            QApplication.processEvents(); time.sleep(0.05)
        report["after_enable"] = snapshot_probe(win, tm, QApplication)
        report["after_enable"]["switch_content"] = (
            json.load(open(sw, encoding="utf-8")) if os.path.isfile(sw) else None)
        new_home = _find_home(win)
        if new_home is not None:
            new_home._ensure_key_bar()
            for _ in range(6):
                QApplication.processEvents(); time.sleep(0.03)
            new_bar = getattr(new_home, "_key_bar", None)
            report["after_enable"]["keybar_recreated"] = new_bar is not None
            if new_bar is not None:
                new_bar.dispose()
                new_home._key_bar = None
        else:
            report["after_enable"]["keybar_recreated"] = False

        # 关闭主窗口 → 真实 closeEvent → exit_event + request_destroy
        win.close()
        from ok.task.task import ExecutorOperation
        BaseWWTask = STATE.get("BaseWWTask")
        deadline = time.time() + 8
        cleaned = False
        while time.time() < deadline:
            rec = getattr(ExecutorOperation, "_axis_recorder", None)
            patched = bool(BaseWWTask is not None and hasattr(BaseWWTask.in_team, "_axis_rec_original"))
            if rec is None and not patched:
                cleaned = True
                break
            time.sleep(0.1)
        bar_ref, home_ref = STATE.get("bar"), STATE.get("home")
        kb_exit = {
            "keybar_disposed": bool(home_ref is None or getattr(home_ref, "_key_bar", None) is None),
        }
        if bar_ref is not None:
            kb_exit["keybar_timer_stopped"] = not bar_ref._timer.isActive()
            kb_exit["keybar_watch_stopped"] = bool(bar_ref._watch.fight is None and not bar_ref._watch._wanted())
        report["exit"] = {
            "exit_event_set": bool(ex.exit_event.is_set()),
            "recorder_removed": getattr(ExecutorOperation, "_axis_recorder", None) is None,
            "basewwtask_in_team_unpatched": not bool(BaseWWTask is not None and hasattr(BaseWWTask.in_team, "_axis_rec_original")),
            "cleanup_ok": cleaned,
            **kb_exit,
        }
        save(report)
    except Exception:
        rep = STATE.get("report") or {}
        rep["error"] = traceback.format_exc()
        save(rep)
        try:
            from PySide6.QtWidgets import QApplication as QA
            QA.instance().exit(1)
        except Exception:
            pass

try:
    from stealthfw import install, configure
    install(WORK)
    from config import config
    config["windows"]["start_exe"] = False
    config["check_mutex"] = False
    configure(config)
    from ok import OK, og
    import ok as okmod
    from PySide6.QtCore import QTimer
    _orig_show = okmod.App.show_main_window
    def _show(self):
        _orig_show(self)
        QTimer.singleShot(3500, lambda: run_probe(self))
    okmod.App.show_main_window = _show
    ok = OK(config)
    code = 0
    try:
        ok.start()
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    # event loop 已退出：补充 aboutToQuit / dispose 结果
    try:
        rep = json.load(open(REPORT, encoding="utf-8")) if os.path.isfile(REPORT) else {}
        win = STATE.get("win")
        if win is not None:
            ctrl = getattr(win, "_imported_tab_controller", None)
            rep.setdefault("exit", {})["controller_closed"] = bool(getattr(ctrl, "_closed", False)) if ctrl else None
            rep["exit"]["custom_tabs_after_quit"] = sorted((ctrl.custom_tabs if ctrl else {}) or {})
            rep["exit"]["pages_after_quit"] = sorted(type(p).__name__ for p in getattr(win, "_pages", {}).values())
        rep["exit_code"] = code
        try:
            from stealthfw import behavior_stats
            behavior_stats.flush()
            rep["behavior_stats_file"] = os.path.isfile(
                os.path.join(WORK, "logs", "behavior_stats.jsonl"))
        except Exception:
            rep["behavior_stats_file"] = False
        save(rep)
    except Exception:
        pass
    _hard_exit(code)
except Exception:
    save({"fatal": traceback.format_exc()})
    _hard_exit(2)
'''



def cleanup_tree(path):
    """删除临时目录：chmod 重试 + 等待句柄释放（E2E 残留在 TEMP 里不卫生）。"""
    import time as _time
    def _onerr(func, p, exc):
        try:
            os.chmod(p, 0o777)
            func(p)
        except Exception:
            pass
    for _ in range(8):
        shutil.rmtree(path, onerror=_onerr)
        if not os.path.lexists(path):
            return True
        _time.sleep(0.5)
    return not os.path.lexists(path)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=str(DEFAULT_ZIP))
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()
    zip_path = Path(args.zip).resolve()
    if not zip_path.is_file():
        raise SystemExit(f"zip not found: {zip_path}")

    tmp = Path(tempfile.mkdtemp(prefix="okww_e2e_host_"))
    try:
        t0 = time.perf_counter()
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        root = tmp / "OKWW-GB"
        work = root / "ok-ww" / "data" / "apps" / "ok-ww" / "working"
        py = root / "ok-ww" / "data" / "apps" / "ok-ww" / "python" / "python.exe"
        if not py.is_file():
            raise SystemExit(f"embedded python missing after extract: {py}")

        # 隔离配置：禁止自动开游戏/自动更新/快捷方式/托盘最小化
        basic_path = work / "configs" / "Basic Options.json"
        basic = json.loads(basic_path.read_text(encoding="utf-8-sig"))
        basic.update({
            "Auto Start Game When App Starts": False,
            "Exit App when Game Exits": False,
            "Minimize Window to System Tray when Closing": False,
            "Enable MCP Server": False,
            "Create Start Menu Shortcut": False,
            "Create Desktop Shortcut": False,
            "Kill Launcher After Start": False,
        })
        basic_path.write_text(json.dumps(basic, ensure_ascii=False, indent=2), encoding="utf-8")
        (work / "configs" / "main_window.json").write_text(
            json.dumps({"last_version": "v4.0.7.01"}, ensure_ascii=False), encoding="utf-8")
        for name in ("plugin_switches.json", "update-settings.json",
                     "CocoAutoCombatTask.json", "CocoFarmEchoTask.json"):
            p = work / "configs" / name
            if p.exists():
                p.unlink()
        # 旧宿主配置：验证 coco 任务首次加载迁移兼容键（旧文件不被改写）
        (work / "configs" / "AutoCombatTask.json").write_text(
            json.dumps({"Use Liberation": False, "_enabled": True}, ensure_ascii=False), encoding="utf-8")
        (work / "configs" / "FarmEchoTask.json").write_text(
            json.dumps({"Repeat Farm Count": 123, "Teleport to Boss": "No"}, ensure_ascii=False), encoding="utf-8")
        p2 = work / "update-settings.json"
        if p2.exists():
            p2.unlink()

        sandbox = tmp / "sandbox"
        (sandbox / "Local").mkdir(parents=True)
        (sandbox / "Roaming").mkdir(parents=True)
        (sandbox / "Temp").mkdir(parents=True)
        report_path = tmp / "report.json"
        probe = work / "_e2e_probe.py"
        probe.write_text(PROBE, encoding="utf-8")
        env = os.environ.copy()
        env.update({
            "LOCALAPPDATA": str(sandbox / "Local"),
            "APPDATA": str(sandbox / "Roaming"),
            "TEMP": str(sandbox / "Temp"),
            "TMP": str(sandbox / "Temp"),
            "QT_QPA_PLATFORM": "offscreen",
            "OK_DISABLE_PYAPPIFY": "1",
            "PYAPPIFY_UPGRADEABLE": "0",
            "PYTHONIOENCODING": "utf-8",
            "E2E_REPORT": str(report_path),
            "E2E_SHOT_DIR": os.environ.get("OKWW_E2E_SHOTS", ""),
        })
        proc = subprocess.run([str(py), str(probe)], cwd=work, env=env,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=args.timeout)
        elapsed = round(time.perf_counter() - t0, 1)
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
        print("=== host isolated E2E ===")
        print(f"elapsed={elapsed}s rc={proc.returncode}")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        log_dir = work / "logs"
        if log_dir.is_dir():
            logs = sorted(log_dir.glob("*.log"))
            if logs:
                tail = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
                print("--- log tail ---")
                print("\n".join(tail))
        if proc.returncode != 0 and proc.stderr:
            print("--- stderr ---")
            print(proc.stderr[-2000:])

        # ---------- assertions ----------
        errs = []
        def check(cond, msg):
            if not cond:
                errs.append(msg)
        start = {k: report.get(k) for k in ("imported_plugins", "coco_tasks", "coco_tabs", "workshop_tabs",
                                             "recorder_installed", "basewwtask_in_team_patched")}
        check(proc.returncode == 0, f"host process exit code: {proc.returncode}")
        check(report.get("imported_plugins") == ["ok_cloud_pointer_lock", "ok_coco_battle",
                                                 "ok_cube_duel", "ok_darts", "ok_team_workshop"],
              f"imported plugins: {report.get('imported_plugins')}")
        cube_info = report.get("cube_task_info") or []
        cloud_info = report.get("cloud_task_info") or []
        darts_info = report.get("darts_task_info") or []
        check([t.get("name") for t in cube_info] == ["CubeDuelBattleTask"], f"cube tasks: {cube_info}")
        check([t.get("name") for t in cloud_info] == ["CloudPointerLockTask"], f"cloud tasks: {cloud_info}")
        check([t.get("name") for t in darts_info] == ["DartsBattleTask"], f"darts tasks: {darts_info}")
        check(all(t.get("enabled") is False and t.get("cfg_enabled") is False
                  for t in cube_info + cloud_info + darts_info),
              f"new bundled plugins must default to disabled: {cube_info} / {cloud_info} / {darts_info}")
        coco_info = {t.get("name"): t for t in (report.get("coco_task_info") or [])}
        axis_info = coco_info.get("AxisRecorderTask") or {}
        check(axis_info.get("enabled") is False and axis_info.get("cfg_enabled") is False,
              f"bundled ok_coco_battle tasks must keep 跑轴记录 disabled by default: {axis_info}")
        bd = report.get("browser_device") or {}
        check(bd.get("capture") == "webrtc" and "Win11" not in str(bd.get("nick"))
              and "Chrome" in str(bd.get("nick")) and "Edge" in str(bd.get("nick")),
              f"browser cloud game label should not say it requires Win11: {bd}")
        check(not report.get("updater_buttons"),
              f"plugin self-update button still present: {report.get('updater_buttons')}")
        check(not report.get("updater_modules"),
              f"plugin_updater module still loaded: {report.get('updater_modules')}")
        check(not report.get("plugin_errors"), f"plugin errors: {report.get('plugin_errors')}")
        check(not report.get("tab_errors"), f"tab errors: {report.get('tab_errors')}")
        check(report.get("coco_tasks") == ["AutoCombatTask", "AxisRecorderTask", "FStartCombatTask",
                                           "FarmEchoTask", "MatrixTask", "TowerTask", "WastesTask"],
              f"coco tasks: {report.get('coco_tasks')}")
        cp = report.get("combat_provider") or {}
        check(cp.get("auto_count") == 1 and cp.get("auto_module") == "coco_src.combat_tasks",
              f"combat provider: auto task not coco engine: {cp}")
        check(cp.get("farm_count") == 1 and cp.get("farm_module") == "coco_src.combat_tasks",
              f"combat provider: farm task not coco engine: {cp}")
        check(cp.get("home_auto_module") == "coco_src.combat_tasks"
              and cp.get("home_farm_module") == "coco_src.combat_tasks",
              f"HomeTab tasks not coco engine: {cp}")
        check(cp.get("farm_group") == "COCO 战斗与打本", f"farm group wrong: {cp}")
        check((cp.get("coco_auto_cfg") or {}).get("Use Liberation") is False
              and (cp.get("coco_auto_cfg") or {}).get("_enabled") is True,
              f"legacy auto config not migrated: {cp.get('coco_auto_cfg')}")
        check((cp.get("coco_farm_cfg") or {}).get("Repeat Farm Count") == 123,
              f"legacy farm config not migrated: {cp.get('coco_farm_cfg')}")
        check((cp.get("native_auto_cfg") or {}).get("Use Liberation") is False,
              f"legacy native config modified: {cp.get('native_auto_cfg')}")
        check(cp.get("alias_auto_found") == "coco_src.combat_tasks.AutoCombatTask"
              and cp.get("alias_farm_found") == "coco_src.combat_tasks.FarmEchoTask"
              and cp.get("alias_farm_full_found") == "coco_src.combat_tasks.FarmEchoTask",
              f"task name aliases wrong: {cp}")
        ptp = report.get("plugin_task_page") or {}
        check(ptp.get("filters") == ["all", "onetime", "trigger"],
              f"plugin task page filters should not repeat plugin name: {ptp.get('filters')}")
        # v3.0.7 起刷 4C 战歌重奏/讨伐强敌改用宿主头像图鉴（两个旧序号键变回可见、由 boss_picker 装选择器编辑器），
        # 旧按名字的键隐藏保留供迁移；特异梦魇仍按名字选（旧序号键隐藏）。
        hidden = ptp.get("hidden_serial_keys") or {}
        hidden_names = ptp.get("hidden_name_keys") or {}
        check(hidden.get("Which Special Nightmare to Teleport") is True
              and hidden.get("Which Weekly Boss to Teleport") is False
              and hidden.get("Which Boss Challenge to Teleport") is False
              and len(hidden_names) == 2 and all(hidden_names.values())
              and ptp.get("serial_keys_retained") is True and ptp.get("portrait_keys_retained") is True,
              f"4C boss selection: portrait picker keys visible, legacy name/serial keys hidden & kept: {ptp}")
        check(ptp.get("portrait_editor") is True,
              f"boss_picker portrait editor not installed on FarmEchoTask: {ptp}")
        heights = ptp.get("section_max_heights") or []
        check(len(heights) == 2 and all(0 < h <= 400 for h in heights),
              f"plugin task page sections should hug content instead of filling height: {heights}")
        tasks = report.get("executor_tasks") or {}
        check("src.task.AutoCombatTask.AutoCombatTask" not in (tasks.get("trigger") or [])
              and "src.task.FarmEchoTask.FarmEchoTask" not in (tasks.get("onetime") or []),
              f"native combat tasks still active: {tasks}")
        check(report.get("workshop_hook_installed") is False,
              "workshop host team-code hook should be disabled")
        ptu = report.get("plugin_tab_ui") or {}
        check(not ptu.get("error"), f"plugin tab ui probe error: {ptu.get('error')}")
        sec = ptu.get("sections") or {}
        run_items = sec.get("run") or []
        plugin_items = sec.get("plugin_run") or []
        titles = sec.get("titles") or {}
        check(not sec.get("error"), f"sidebar sections probe error: {sec.get('error')}")
        check("TasksPage" in run_items and "tasks_page_ok_cube_duel" not in run_items
              and "tasks_page_ok_darts" not in run_items,
              f"original Run section should only hold host pages: {run_items}")
        check(all(k in plugin_items for k in ("tasks_page_ok_cloud_pointer_lock", "tasks_page_ok_cube_duel",
                                              "tasks_page_ok_darts", "tasks_page_ok_coco_battle"))
              and "TasksPage" not in plugin_items,
              f"plugin pages should sit in the Plugin Run section: {plugin_items}")
        check(titles.get("run") == "原版运行" and titles.get("plugin_run") == "插件运行",
              f"sidebar section titles should be zh_CN: {titles}")
        nd = ptu.get("no_detail") or {}
        check(all(v is False for v in nd.values()),
              f"plugin page must not embed task detail / update entry: {nd}")
        check(ptu.get("folded_nav") == [],
              f"no plugin should be folded from the sidebar by default: {ptu.get('folded_nav')}")
        hf = ptu.get("hidden_flags") or {}
        check(all(hf.get(k) is False for k in ("tasks_page_ok_cube_duel", "tasks_page_ok_darts",
                                               "tasks_page_ok_cloud_pointer_lock", "tasks_page_ok_coco_battle")),
              f"all plugin pages should stay on the sidebar by default: {hf}")
        cube_ui = ptu.get("cube") or {}
        check(cube_ui.get("title") == "命运博弈" and cube_ui.get("fold_visible") is True
              and cube_ui.get("open_visible") is True and cube_ui.get("open_enabled") is True
              and cube_ui.get("header_visible") is True
              and cube_ui.get("fold_text") == "从侧边栏收起"
              and cube_ui.get("toggle_text") == "停用插件" and cube_ui.get("search_placeholder") == "搜索插件…",
              f"plugin page header/actions (localized, no detail) wrong: {cube_ui}")
        check(bool(cube_ui.get("desc")) and cube_ui.get("desc_visible") is True,
              f"cube plugin should show its manifest description: {cube_ui}")
        ws = ptu.get("workshop") or {}
        check(ws.get("title") == "队伍工坊" and ws.get("open_visible") is True
              and ws.get("open_enabled") is True and ws.get("fold_visible") is True,
              f"workshop header actions: {ws}")
        check(bool(ws.get("desc")) and ws.get("desc_visible") is True and "队伍工坊" in ws.get("desc", ""),
              f"workshop plugin should show its manifest description: {ws}")
        coco_ui = ptu.get("coco") or {}
        check(coco_ui.get("title") == "COCO 战斗与打本" and coco_ui.get("open_visible") is True
              and coco_ui.get("open_enabled") is True and coco_ui.get("fold_visible") is True,
              f"coco header actions: {coco_ui}")
        check(bool(coco_ui.get("desc")) and coco_ui.get("desc_visible") is True and "自动战斗" in coco_ui.get("desc", ""),
              f"coco plugin should show its manifest description: {coco_ui}")
        targets = ptu.get("open_targets") or {}
        check(targets.get("ok_cube_duel") == "tasks_page_ok_cube_duel"
              and targets.get("ok_coco_battle") == "tasks_page_ok_coco_battle"
              and targets.get("ok_darts") == "tasks_page_ok_darts"
              and str(targets.get("ok_team_workshop") or "").startswith("CharacterCodeTab"),
              f"open page should jump to each plugin's own sidebar page: {targets}")
        lst = ptu.get("list") or {}
        check(lst.get("stretch") is True,
              f"plugin list should end with a stretch so rows keep their height: {lst}")
        rp = lst.get("row_policies") or {}
        check(bool(rp) and all(v == "Fixed" for v in rp.values()),
              f"plugin rows should have a fixed vertical size policy: {lst}")
        darts_ui = ptu.get("darts") or {}
        check(darts_ui.get("title") == "飞镖自动对局"
              and darts_ui.get("nav_hidden_before") is False
              and darts_ui.get("fold_text") == "从侧边栏收起"
              and darts_ui.get("open_visible") is True and darts_ui.get("open_enabled") is True
              and bool(darts_ui.get("desc")) and darts_ui.get("desc_visible") is True,
              f"ok_darts header / nav visible by default: {darts_ui}")
        check(darts_ui.get("nav_hidden_after_fold") is True
              and darts_ui.get("fold_text_after_fold") == "显示在侧边栏"
              and darts_ui.get("nav_hidden_after_pin") is False,
              f"manual fold/pin toggle should hide and show the nav item: {darts_ui}")
        check((ptu.get("nav_file") or {}).get("overrides", {}).get("ok_darts") == "pinned",
              f"fold/pin overrides should persist in configs/plugin_nav.json: {ptu.get('nav_file')}")
        mv = ptu.get("move") or {}
        check(mv.get("moved") is True and mv.get("section") == "game",
              f"sidebar item should move to another section: {mv}")
        check(("tasks_page_ok_cube_duel" in ((mv.get("file") or {}).get("sections", {}).get("game") or [])),
              f"moved sidebar layout should be saved in configs/nav_layout.json: {mv}")
        check(mv.get("reset_section") == "plugin_run" and mv.get("reset_order_ok") is True,
              f"reset sidebar layout should restore default sections/order: {mv}")
        fk = report.get("fkey_shell") or {}
        check(not fk.get("error"), f"fkey shell probe error: {fk.get('error')}")
        check(fk.get("shell") == "FStartCombatTask" and fk.get("auto") == "AutoCombatTask",
              f"FStartCombatTask shell / AutoCombatTask missing in executor: {fk}")
        check(fk.get("off_delay") == [False, 0.5] and fk.get("on_delay") == [True, 0.7],
              f"FStartCombatTask shell should mirror AutoCombatTask F settings live: {fk}")
        fa = report.get("fast_abort") or {}
        check(not fa.get("error"), f"fast abort probe error: {fa.get('error')}")
        check(fa.get("module") == "coco_src.combat_tasks" and fa.get("has_helpers") and fa.get("black_zero") is True
              and fa.get("black_bright") is False and fa.get("overrides") is True and fa.get("flags_clear") is True,
              f"coco fast abort (ESC/black screen) bridge not wired on AutoCombatTask: {fa}")
        eg = report.get("exclusive_guard") or {}
        check(not eg.get("missing") and eg.get("sq_group") == "square_up" and eg.get("cb_group") == "square_up",
              f"SquareUpTask and CubeDuelBattleTask must share exclusive_group: {eg}")
        check(eg.get("peer_disabled") == 1 and eg.get("peer_after_cb") is True and eg.get("peer_after_sq") is False,
              f"enabling/enforcing the plugin task must disable official SquareUpTask: {eg}")
        check(eg.get("reverse_disabled") == 1 and eg.get("reverse_after_sq") is True and eg.get("reverse_after_cb") is False,
              f"enabling/enforcing official SquareUpTask must disable plugin cube task: {eg}")
        check(eg.get("enforce_sq") != eg.get("enforce_cb")
              and eg.get("enforce_cfg_sq") == eg.get("enforce_sq")
              and eg.get("enforce_cfg_cb") == eg.get("enforce_cb"),
              f"startup enforcement must keep exactly one of the two enabled (and persist _enabled): {eg}")
        check(report.get("coco_tabs") == ["AxisRecorderTab", "DashboardTab", "EndgameTab", "HomeTab"],
              f"coco tabs: {report.get('coco_tabs')}")
        check(report.get("workshop_tabs") == ["CharacterCodeTab"], f"workshop tabs: {report.get('workshop_tabs')}")
        check(report.get("recorder_installed") and report.get("basewwtask_in_team_patched"),
              "recorder hooks not installed at startup")
        off = report.get("after_disable") or {}
        check("ok_coco_battle" not in (off.get("imported_plugins") or []), "disable: plugin still imported")
        check(off.get("coco_tabs") == [], f"disable: coco tabs remain: {off.get('coco_tabs')}")
        off_tasks = off.get("executor_tasks") or {}
        check("src.task.AutoCombatTask.AutoCombatTask" in (off_tasks.get("trigger") or [])
              and "src.task.FarmEchoTask.FarmEchoTask" in (off_tasks.get("onetime") or [])
              and "coco_src.combat_tasks.AutoCombatTask" not in (off_tasks.get("trigger") or [])
              and "coco_src.combat_tasks.FarmEchoTask" not in (off_tasks.get("onetime") or []),
              f"disable: native combat tasks not restored: {off_tasks}")
        check(off.get("workshop_hook_installed") is False,
              "disable: workshop host team-code hook should stay disabled")
        check(off.get("recorder_installed") is False and off.get("basewwtask_in_team_patched") is False,
              "disable: recorder hooks still installed")
        check((off.get("switch_content") or {}).get("ok_coco_battle") is False,
              f"disable: switch file wrong: {off.get('switch_content')}")
        on = report.get("after_enable") or {}
        check(on.get("coco_tasks") == report.get("coco_tasks"), f"enable: tasks not restored: {on.get('coco_tasks')}")
        on_tasks = on.get("executor_tasks") or {}
        check("coco_src.combat_tasks.AutoCombatTask" in (on_tasks.get("trigger") or [])
              and "coco_src.combat_tasks.FarmEchoTask" in (on_tasks.get("onetime") or [])
              and "src.task.AutoCombatTask.AutoCombatTask" not in (on_tasks.get("trigger") or [])
              and "src.task.FarmEchoTask.FarmEchoTask" not in (on_tasks.get("onetime") or []),
              f"enable: coco combat tasks not swapped back: {on_tasks}")
        check(on.get("coco_tabs") == report.get("coco_tabs"), f"enable: tabs not restored: {on.get('coco_tabs')}")
        check(on.get("recorder_installed") is True and on.get("basewwtask_in_team_patched") is True,
              "enable: recorder hooks not restored")
        check(not (on.get("switch_content") or {}).get("ok_coco_battle"),
              f"enable: switch file still disabled: {on.get('switch_content')}")
        ex = report.get("exit") or {}
        check(ex.get("exit_event_set") is True, "exit: exit_event not set")
        check(ex.get("recorder_removed") is True and ex.get("basewwtask_in_team_unpatched") is True,
              f"exit: recorder not cleaned: {ex}")
        check(ex.get("controller_closed") is True and ex.get("custom_tabs_after_quit") == [],
              f"exit: imported tabs not disposed: {ex}")
        check(report.get("behavior_stats_file") is True,
              "exit: behavior_stats.jsonl not written")
        kb = report.get("keybar") or {}
        check(kb.get("home_found") and kb.get("created"), f"keybar not created: {kb}")
        check(kb.get("auto_task_found") is True and kb.get("farm_task_found") is True,
              f"host tasks not found from HomeTab: {kb}")
        check(kb.get("combat_card_hidden") is False and kb.get("keybar_toggle_hidden") is False,
              f"combat card/keybar toggle hidden on host: {kb}")
        check(kb.get("host_run_button_hidden") is True and kb.get("host_status_chip_hidden") is True,
              f"duplicate start button/status chip still visible: {kb}")
        check(kb.get("toggle_attr") and kb.get("place_attr"), f"keybar controls missing: {kb}")
        check(kb.get("basic_has_keys") is True, f"keybar settings missing in Basic Options: {kb}")
        meta = kb.get("basic_option_meta") or {}
        check(meta.get("show_group") == "Game"
              and meta.get("show_desc") == "战斗时在游戏画面上显示当前角色这一段按哪些键"
              and meta.get("show_sub") in ({True: ["按键框位置"]}, {"true": ["按键框位置"]})
              and meta.get("place_type") == "drop_down"
              and meta.get("place_options") == ["上方", "下方"],
              f"keybar settings metadata wrong: {meta}")
        check(kb.get("settings_page_keys") == ["悬浮按键框", "按键框位置"],
              f"keybar settings not in settings page: {kb.get('settings_page_keys')} / {kb.get('settings_page_error')}")
        check(kb.get("default_show") is False and kb.get("default_place") == "上方",
              f"keybar defaults wrong: {kb}")
        check(kb.get("cfg_read_show") is True and kb.get("cfg_read_place") == "下方",
              f"keybar adapter did not see config: {kb}")
        check(kb.get("disk_show") is True and kb.get("disk_place") == "下方",
              f"keybar config not persisted: {kb}")
        check(kb.get("toggle_flipped") is True and kb.get("toggle_flipped_back") is True,
              f"keybar toggle callback failed: {kb}")
        check(kb.get("place_flipped") == "上方" and kb.get("place_flipped_back") == "下方",
              f"keybar place switching failed: {kb}")
        check((report.get("after_disable") or {}).get("home_keybar_disposed") is True,
              f"keybar not disposed on plugin disable: {report.get('after_disable')}")
        check((report.get("after_enable") or {}).get("keybar_recreated") is True,
              f"keybar not recreated after plugin enable: {report.get('after_enable')}")
        check(ex.get("keybar_disposed") is True and ex.get("keybar_timer_stopped") is True
              and ex.get("keybar_watch_stopped") is True,
              f"exit: keybar not cleaned up: {ex}")
        if errs:
            print("FAIL:", *errs, sep="\n  - ")
            return 1
        print("PASS: isolated host E2E")
        return 0
    finally:
        if args.keep:
            print(f"kept temp dir: {tmp}")
        else:
            cleanup_tree(tmp)


if __name__ == "__main__":
    raise SystemExit(main())
