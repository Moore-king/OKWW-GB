"""OKWW-GB 独立更新窗口（Tk；只用标准库，不依赖 PySide6/主程序代码）。

用法（由主程序「关于 → 应用更新」或根目录 ``OKWW-GB一键更新.cmd`` 启动）::

    pythonw.exe -I updater_gui.py --job .update/updater-request.json
    pythonw.exe -I updater_gui.py --emergency

流程与 ``updater_core.UpdateSession`` 一致：准备 → 下载（百分比/速度/来源）→ 校验 →
替换文件（n/m）→ 用官方启动器打开新版本；失败留在窗口里，可重试/看日志/启动当前版本。
``--headless``（或环境变量 OKWW_GB_UPDATER_HEADLESS=1）不建窗口，只跑核心流程，供 E2E 使用。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import updater_core as core  # noqa: E402

STEPS = (
    ("prepare", "准备更新"),
    ("download", "下载更新包"),
    ("verify", "校验更新包"),
    ("apply", "安装更新"),
    ("launch", "启动 OKWW-GB"),
)
STEP_INDEX = {key: index for index, (key, _label) in enumerate(STEPS)}


def _enable_dpi():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _system_dark():
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except Exception:
        return False


def _palette(dark):
    if dark:
        return {
            "bg": "#14161b", "card": "#1c1f26", "text": "#f1f3f7", "muted": "#9aa1ad",
            "faint": "#6f7784", "border": "#2a2f3a", "accent": "#4c8bf5",
            "accent_fg": "#ffffff", "track": "#2a2f3a", "success": "#4ade80",
            "danger": "#f87171", "button": "#2a2f3a", "button_active": "#353b49",
            "primary_active": "#3b78e0",
        }
    return {
        "bg": "#f3f4f7", "card": "#ffffff", "text": "#1b1f27", "muted": "#6a7281",
        "faint": "#9aa1ad", "border": "#dfe2e8", "accent": "#2f6fed",
        "accent_fg": "#ffffff", "track": "#e6e9ef", "success": "#15803d",
        "danger": "#c62828", "button": "#e8ecf3", "button_active": "#dbe2ee",
        "primary_active": "#245dd0",
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="OKWW-GB updater window")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--job", help="update request json (written by the app)")
    group.add_argument("--emergency", action="store_true",
                       help="update to the latest version (started by OKWW-GB一键更新.cmd)")
    parser.add_argument("--headless", action="store_true",
                        help="run without a window (tests/automation)")
    return parser.parse_args(argv)


def load_request(args):
    if args.job:
        job = core.read_json(args.job)
        if not isinstance(job, dict) or not job.get("app_dir"):
            raise SystemExit("无效的更新请求文件：%s" % args.job)
        job.setdefault("mode", "in-app")
        return job
    # --emergency：脚本在 <app>/working/stealthfw/updater_gui.py
    app_dir = HERE.parent.parent
    if not (app_dir / "pyappify-package.json").is_file():
        raise SystemExit("找不到 OKWW-GB 安装目录：%s" % app_dir)
    return {
        "format": 1,
        "mode": "emergency",
        "app_dir": str(app_dir.resolve()),
        "target_version": None,
        "previous_version": None,
        "pid": 0,
        "relaunch": None,
        "created_at": time.time(),
    }


def run_headless(request):
    session = core.UpdateSession(request)
    result = session.run()
    try:
        print(json.dumps(result, ensure_ascii=False))
    except Exception:
        pass
    status = result.get("status")
    if status in ("success", "latest"):
        return 0
    if status == "cancelled":
        return 2
    return 1


class UpdaterWindow:
    def __init__(self, root, request):
        import tkinter as tk
        import tkinter.font as tkfont

        self.root = root
        self.request = request
        self.update_dir = Path(request["app_dir"]) / core.UPDATE_DIR_NAME
        self.palette = _palette(_system_dark())
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self._closed = False
        self._finished = False
        self._closing_after_cancel = False
        self._queue = queue.Queue()
        self._worker = None
        self._cancel_event = None
        self._result = None
        self._stage = "prepare"
        self._last_step = 0
        self._bar_color = self.palette["accent"]

        self.font_title = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(21),
                                      weight="bold")
        self.font_version = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(11))
        self.font_step = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(12))
        self.font_step_active = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(12),
                                            weight="bold")
        self.font_icon = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(13))
        self.font_message = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(13),
                                        weight="bold")
        self.font_detail = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(10))
        self.font_button = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(11))
        self.font_percent = tkfont.Font(family="Microsoft YaHei UI", size=-self._px(12),
                                        weight="bold")

        self._build()
        self._poll_id = None
        self.root.after(120, self._start_session)

    def _px(self, value):
        return int(round(value * getattr(self, "scale", 1.0)))

    # ---- layout ------------------------------------------------------------

    def _flat_button(self, parent, text, command, kind="secondary"):
        import tkinter as tk

        p = self.palette
        if kind == "primary":
            bg, active_bg, fg = p["accent"], p["primary_active"], p["accent_fg"]
        elif kind == "ghost":
            bg, active_bg, fg = p["bg"], p["button"], p["muted"]
        else:
            bg, active_bg, fg = p["button"], p["button_active"], p["text"]
        widget = tk.Button(
            parent, text=text, command=command, relief="flat", bd=0,
            highlightthickness=0, cursor="hand2", font=self.font_button,
            bg=bg, fg=fg, activebackground=active_bg, activeforeground=fg,
            disabledforeground=p["faint"], padx=self._px(14), pady=self._px(6),
        )
        widget._kind = kind
        return widget

    def _build(self):
        import tkinter as tk

        p = self.palette
        root = self.root
        root.title("OKWW-GB 更新")
        root.configure(bg=p["bg"])
        root.resizable(False, False)
        width, height = self._px(700), self._px(500)
        screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry("%dx%d+%d+%d" % (
            width, height, max(0, (screen_w - width) // 2),
            max(0, (screen_h - height) // 3),
        ))

        outer = tk.Frame(root, bg=p["bg"])
        outer.pack(fill="both", expand=True, padx=self._px(22), pady=self._px(18))

        header = tk.Frame(outer, bg=p["bg"])
        header.pack(fill="x")
        tk.Label(header, text="OKWW-GB 更新", font=self.font_title, bg=p["bg"],
                 fg=p["text"]).pack(anchor="w")
        self.version_label = tk.Label(header, text=self._initial_version_text(),
                                      font=self.font_version, bg=p["bg"], fg=p["muted"])
        self.version_label.pack(anchor="w", pady=(self._px(3), 0))

        card = tk.Frame(outer, bg=p["card"], highlightbackground=p["border"],
                        highlightthickness=1)
        card.pack(fill="x", pady=(self._px(12), 0))
        inner = tk.Frame(card, bg=p["card"])
        inner.pack(fill="x", padx=self._px(20), pady=self._px(16))

        self.step_rows = []
        steps_frame = tk.Frame(inner, bg=p["card"])
        steps_frame.pack(fill="x")
        for key, label in STEPS:
            row = tk.Frame(steps_frame, bg=p["card"], height=self._px(25))
            row.pack(fill="x")
            row.pack_propagate(False)
            icon = tk.Label(row, text="○", font=self.font_step, bg=p["card"],
                            fg=p["faint"], width=2, anchor="w")
            icon.pack(side="left")
            name = tk.Label(row, text=label, font=self.font_step, bg=p["card"],
                            fg=p["faint"], anchor="w")
            name.pack(side="left")
            self.step_rows.append({"frame": row, "icon": icon, "name": name, "key": key})

        self.message_label = tk.Label(inner, text="正在准备更新…", font=self.font_message,
                                      bg=p["card"], fg=p["text"], anchor="w",
                                      justify="left", wraplength=self._px(600))
        self.message_label.pack(fill="x", pady=(self._px(10), self._px(2)))
        self.detail_label = tk.Label(inner, text="", font=self.font_detail, bg=p["card"],
                                     fg=p["muted"], anchor="w", justify="left",
                                     wraplength=self._px(600), height=3)
        self.detail_label.pack(fill="x")

        progress_row = tk.Frame(inner, bg=p["card"])
        progress_row.pack(fill="x", pady=(self._px(8), 0))
        self.bar = tk.Canvas(progress_row, width=self._px(530), height=self._px(10),
                             bg=p["card"], highlightthickness=0)
        self.bar.pack(side="left", pady=self._px(3))
        self.bar_track = self.bar.create_rectangle(
            0, 0, self._px(530), self._px(10), fill=p["track"], outline="")
        self.bar_fill = self.bar.create_rectangle(
            0, 0, 0, self._px(10), fill=p["accent"], outline="")
        self.percent_label = tk.Label(progress_row, text="0%", font=self.font_percent,
                                      bg=p["card"], fg=p["accent"], width=5, anchor="e")
        self.percent_label.pack(side="right", padx=(self._px(8), 0))

        footer = tk.Frame(outer, bg=p["bg"])
        footer.pack(fill="x", pady=(self._px(12), 0))
        footer.grid_columnconfigure(1, weight=1)
        self.log_button = self._flat_button(footer, "查看日志目录", self._open_logs, "ghost")
        self.log_button.grid(row=0, column=0, sticky="w")
        self.cancel_button = self._flat_button(footer, "取消更新", self._request_cancel)
        self.retry_button = self._flat_button(footer, "重试", self._start_session, "primary")
        self.launch_button = self._flat_button(footer, "启动当前版本", self._launch_current)
        self.close_button = self._flat_button(footer, "关闭", self._close_now)
        for column, widget in ((2, self.cancel_button), (3, self.retry_button),
                               (4, self.launch_button), (5, self.close_button)):
            widget.grid(row=0, column=column, padx=(self._px(8), 0))
        self._show_buttons(cancel=True)
        self._set_bar(0)
        self._refresh_steps("prepare", "running")

        root.attributes("-topmost", True)
        root.lift()
        root.after(500, self._drop_topmost)

    def _drop_topmost(self):
        try:
            self.root.attributes("-topmost", False)
        except Exception:
            pass

    def _initial_version_text(self):
        previous = self.request.get("previous_version")
        target = self.request.get("target_version")
        if previous and target and previous != target:
            return "%s  →  %s" % (previous, target)
        if previous:
            return "当前版本 %s" % previous
        return "正在检查版本…"

    # ---- small UI helpers --------------------------------------------------

    def _show_buttons(self, cancel=False, retry=False, launch=False, close=False,
                      launch_text="启动当前版本"):
        self.cancel_button.grid_remove()
        self.retry_button.grid_remove()
        self.launch_button.grid_remove()
        self.close_button.grid_remove()
        if cancel:
            self.cancel_button.configure(text="取消更新", state="normal")
            self.cancel_button.grid(row=0, column=2, padx=(self._px(8), 0))
        if retry:
            self.retry_button.grid(row=0, column=3, padx=(self._px(8), 0))
        if launch:
            self.launch_button.configure(text=launch_text)
            self.launch_button.grid(row=0, column=4, padx=(self._px(8), 0))
        if close:
            self.close_button.grid(row=0, column=5, padx=(self._px(8), 0))

    def _set_bar(self, percent, color=None):
        width = self._px(530)
        percent = max(0.0, min(100.0, float(percent or 0)))
        fill_w = int(round(width * percent / 100.0))
        self.bar.coords(self.bar_fill, 0, 0, fill_w, self._px(10))
        if color:
            self._bar_color = color
        self.bar.itemconfigure(self.bar_fill, fill=self._bar_color)
        self.percent_label.configure(text="%d%%" % int(round(percent)),
                                     fg=self._bar_color)

    def _set_version(self, current, target):
        if current and target and current != target:
            text = "%s  →  %s" % (current, target)
        elif target:
            text = "目标版本 %s" % target
        elif current:
            text = "当前版本 %s" % current
        else:
            return
        self.version_label.configure(text=text)

    def _refresh_steps(self, stage, state):
        p = self.palette
        if state == "success" or stage == "done":
            for row in self.step_rows:
                row["icon"].configure(text="✓", fg=p["success"])
                row["name"].configure(fg=p["text"], font=self.font_step)
                row["frame"].configure(bg=p["card"])
            return
        active = STEP_INDEX.get(stage)
        if active is None:
            active = self._last_step
        for index, row in enumerate(self.step_rows):
            if state == "error":
                if index < active:
                    icon, color = "✓", p["success"]
                elif index == active:
                    icon, color = "✕", p["danger"]
                else:
                    icon, color = "○", p["faint"]
            elif state == "cancelled":
                if index < active:
                    icon, color = "✓", p["success"]
                elif index == active:
                    icon, color = "–", p["muted"]
                else:
                    icon, color = "○", p["faint"]
            elif stage == "latest":
                icon, color = "○", p["faint"]
            elif state == "running":
                if index < active:
                    icon, color = "✓", p["success"]
                elif index == active:
                    icon, color = "●", p["accent"]
                else:
                    icon, color = "○", p["faint"]
            else:
                icon, color = "○", p["faint"]
            row["icon"].configure(text=icon, fg=color)
            active_now = (state == "running" and index == active)
            row["name"].configure(fg=p["text"] if active_now or index < active else p["faint"],
                                  font=self.font_step_active if active_now else self.font_step)

    # ---- worker queue ------------------------------------------------------

    def _queue_event(self, event):
        self._queue.put(("event", event))

    def _start_session(self):
        if self._worker is not None and self._worker.is_alive():
            return
        self._finished = False
        self._result = None
        self._stage = "prepare"
        self._last_step = 0
        self._cancel_event = threading.Event()
        self._closing_after_cancel = False
        self._set_bar(0, self.palette["accent"])
        self.message_label.configure(text="正在准备更新…", fg=self.palette["text"])
        self.detail_label.configure(text="", fg=self.palette["muted"])
        self._refresh_steps("prepare", "running")
        self._show_buttons(cancel=True)
        self.version_label.configure(text=self._initial_version_text())

        def worker():
            try:
                session = core.UpdateSession(
                    self.request,
                    emit_callback=self._queue_event,
                    cancel_event=self._cancel_event,
                )
                result = session.run()
            except Exception as error:
                traceback.print_exc()
                result = {"status": "error", "message": "更新程序出错",
                          "detail": str(error), "rolled_back": False, "updated": False}
            self._queue.put(("result", result))

        self._worker = threading.Thread(target=worker, name="okww-updater", daemon=True)
        self._worker.start()
        self._schedule_poll()

    def _schedule_poll(self):
        if self._closed:
            return
        self._poll_id = self.root.after(70, self._poll)

    def _poll(self):
        if self._closed:
            return
        handled = 0
        while handled < 120:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            handled += 1
            if kind == "event":
                self._on_event(payload)
            elif kind == "result":
                self._on_result(payload)
        self._schedule_poll()

    # ---- events ------------------------------------------------------------

    def _on_event(self, event):
        p = self.palette
        stage = event.get("stage", "")
        self._set_version(event.get("current_version"), event.get("target_version"))
        if stage in STEP_INDEX:
            self._stage = stage
            self._last_step = STEP_INDEX[stage]
            self._refresh_steps(stage, "running")
        elif stage in ("done", "latest", "error", "cancelled"):
            self._stage = "done" if stage == "done" else stage
        message = event.get("message") or ""
        detail = event.get("detail") or ""
        if stage == "error":
            self._refresh_steps("error", "error")
            self._set_bar(event.get("overall", 0), p["danger"])
        elif stage == "cancelled":
            self._refresh_steps("cancelled", "cancelled")
        elif stage == "latest":
            self._refresh_steps("latest", "idle")
            self._set_bar(100, p["accent"])
        elif stage == "done":
            self._refresh_steps("done", "success")
            self._set_bar(100, p["success"])
        else:
            self._set_bar(event.get("overall", 0))
        if message:
            self.message_label.configure(
                text=message, fg=p["danger"] if stage == "error" else p["text"])
        if detail:
            self.detail_label.configure(text=detail)
        if stage in ("prepare", "download"):
            if self._cancel_event is not None and not self._cancel_event.is_set():
                self._show_buttons(cancel=True)
        elif stage in ("verify", "apply", "launch") and not self._finished:
            self._show_buttons()

    def _on_result(self, result):
        p = self.palette
        self._finished = True
        self._result = result
        status = result.get("status", "error")
        message = result.get("message", "")
        detail = result.get("detail", "")
        updated = bool(result.get("updated"))
        rolled_back = bool(result.get("rolled_back"))
        if status == "success":
            self._set_version(result.get("previous_version"), result.get("version"))
        else:
            self._set_version(result.get("version"), result.get("target_version"))
        if status == "success":
            self._refresh_steps("done", "success")
            self._set_bar(100, p["success"])
            self.message_label.configure(text="更新完成，正在启动新版本…",
                                         fg=p["text"])
            self.detail_label.configure(text=detail or "")
            self._show_buttons()
            self.root.after(1800, self._close_now)
            return
        if status == "latest":
            self._refresh_steps("latest", "idle")
            self._set_bar(100, p["accent"])
            self.message_label.configure(text=message or "当前已是最新版本", fg=p["text"])
            self.detail_label.configure(text=detail or "")
            self._show_buttons(launch=True, close=True, launch_text="启动 OKWW-GB")
            return
        if status == "cancelled":
            self._refresh_steps("cancelled", "cancelled")
            self.message_label.configure(text="已取消更新", fg=p["text"])
            self.detail_label.configure(text=detail or "当前版本未改动。")
            if self._closing_after_cancel:
                self._close_now()
                return
            self._show_buttons(retry=True, launch=True, close=True)
            return
        # error
        self._refresh_steps("error", "error")
        self.message_label.configure(text=message or "更新失败", fg=p["danger"])
        log_hint = "日志：%s" % (self.update_dir / core.APPLY_LOG)
        if detail:
            detail_text = detail if "日志" in detail else "%s\n%s" % (detail, log_hint)
        else:
            detail_text = log_hint
        if len(detail_text) > 260:
            detail_text = detail_text[:257] + "…"
        self.detail_label.configure(text=detail_text)
        if updated:
            # 新文件已写好，只是启动失败：不提供「重试」，直接允许再次启动
            self._set_bar(100, p["danger"])
            self._show_buttons(launch=True, close=True, launch_text="启动 OKWW-GB")
        else:
            self._set_bar(self._last_bar_or(0), p["danger"])
            self._show_buttons(retry=True, launch=True, close=True)

    def _last_bar_or(self, fallback):
        try:
            current = self.bar.coords(self.bar_fill)
            width = self._px(530)
            if current and width:
                return max(0.0, min(100.0, (current[2] - current[0]) * 100.0 / width))
        except Exception:
            pass
        return fallback

    # ---- actions -----------------------------------------------------------

    def _request_cancel(self):
        if self._finished or self._cancel_event is None:
            return
        if self._stage not in ("prepare", "download"):
            return
        self._cancel_event.set()
        self.cancel_button.configure(text="正在取消…", state="disabled")
        self.message_label.configure(text="正在取消更新…", fg=self.palette["text"])
        self.detail_label.configure(text="等待下载停止并清理临时文件…")

    def _open_logs(self):
        try:
            if os.name == "nt":
                os.startfile(str(self.update_dir))
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(self.update_dir)])
        except Exception:
            pass

    def _launch_current(self):
        self.launch_button.configure(state="disabled")
        try:
            core.launch_installed_app(self.request["app_dir"])
        except Exception as error:
            self.launch_button.configure(state="normal")
            self.message_label.configure(text="启动失败", fg=self.palette["danger"])
            self.detail_label.configure(text=str(error))
            return
        self.message_label.configure(text="已启动 OKWW-GB", fg=self.palette["text"])
        self.detail_label.configure(text="正在打开程序…")
        self._show_buttons(close=True)
        self.root.after(900, self._close_now)

    def on_close(self):
        if self._closed:
            return
        if self._finished or self._worker is None or not self._worker.is_alive():
            self._close_now()
            return
        if self._stage in ("verify", "apply", "launch"):
            try:
                from tkinter import messagebox
                messagebox.showinfo("正在更新", "正在写入新版本，请稍候，不要关闭窗口。",
                                    parent=self.root)
            except Exception:
                pass
            return
        if self._stage in ("prepare", "download"):
            try:
                from tkinter import messagebox
                answer = messagebox.askyesno(
                    "取消更新", "更新包还没下载完成，确定取消并退出吗？",
                    parent=self.root)
            except Exception:
                answer = True
            if not answer:
                return
            self._closing_after_cancel = True
            self._request_cancel()
            return
        self._close_now()

    def _close_now(self):
        if self._closed:
            return
        self._closed = True
        if self._poll_id is not None:
            try:
                self.root.after_cancel(self._poll_id)
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass


def run_gui(request):
    import tkinter as tk

    _enable_dpi()
    root = tk.Tk()
    window = UpdaterWindow(root, request)
    root.protocol("WM_DELETE_WINDOW", window.on_close)
    try:
        root.mainloop()
    except Exception:
        traceback.print_exc()
        return 1
    return 0


def main(argv=None):
    args = parse_args(argv)
    try:
        request = load_request(args)
    except SystemExit:
        raise
    except Exception as error:
        print("updater: %s" % error, file=sys.stderr)
        return 1
    app_dir = request["app_dir"]
    lock = core.acquire_updater_lock(app_dir)
    if lock is None:
        if args.headless:
            print("updater already running", file=sys.stderr)
            return 3
        try:
            import tkinter as tk
            from tkinter import messagebox
            _enable_dpi()
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo("OKWW-GB 更新", "已经有一个更新窗口在运行，请先完成它。")
            root.destroy()
        except Exception:
            pass
        return 3
    try:
        headless = args.headless or os.environ.get("OKWW_GB_UPDATER_HEADLESS") == "1"
        if headless:
            return run_headless(request)
        return run_gui(request)
    finally:
        core.release_updater_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
