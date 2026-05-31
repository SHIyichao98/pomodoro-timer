import tkinter as tk
from tkinter import simpledialog
import math
import winsound
import threading

# ── Theme ──────────────────────────────────────────────────────────────────
DARK = "#1c1c2e"
PANEL = "#16213e"
ACCENT_WORK = "#e94560"
ACCENT_SHORT = "#4ecca3"
ACCENT_LONG = "#45b7d1"
TEXT = "#eaeaea"
MUTED = "#6c7a96"
BTN_BG = "#0f3460"
BTN_HOVER = "#1a4a8a"

MODE_CFG = {
    "work":        {"label": "专注",    "color": ACCENT_WORK,  "mins": 25},
    "short_break": {"label": "短休息",  "color": ACCENT_SHORT, "mins": 5},
    "long_break":  {"label": "长休息",  "color": ACCENT_LONG,  "mins": 15},
}
LONG_BREAK_AFTER = 4   # sessions before long break

# ── Helper ──────────────────────────────────────────────────────────────────

def beep():
    """Non-blocking Windows beep."""
    def _play():
        for _ in range(3):
            winsound.Beep(880, 200)
            winsound.Beep(1100, 200)
    threading.Thread(target=_play, daemon=True).start()


# ── App ─────────────────────────────────────────────────────────────────────

class PomodoroApp:
    RING_R = 110          # radius of progress ring
    CX = CY = 150         # canvas centre

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("番茄钟")
        root.geometry("360x600")
        root.resizable(False, False)
        root.configure(bg=DARK)
        root.protocol("WM_DELETE_WINDOW", root.destroy)

        # ── custom durations (minutes) ──
        self.durations = {k: v["mins"] for k, v in MODE_CFG.items()}

        # ── state ──
        self.mode = "work"
        self.time_left = self.durations["work"] * 60
        self.running = False
        self.completed_sessions = 0
        self._after_id = None
        self._auto_advance = tk.BooleanVar(value=True)

        self._build_ui()
        self._refresh()

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        root = self.root

        # ── top bar ──
        top = tk.Frame(root, bg=DARK)
        top.pack(fill="x", padx=20, pady=(18, 0))

        tk.Label(top, text="🍅 番茄钟", bg=DARK, fg=TEXT,
                 font=("Segoe UI", 15, "bold")).pack(side="left")

        settings_btn = tk.Label(top, text="⚙", bg=DARK, fg=MUTED,
                                font=("Segoe UI", 16), cursor="hand2")
        settings_btn.pack(side="right")
        settings_btn.bind("<Button-1>", lambda e: self._open_settings())

        # ── mode tabs ──
        tab_row = tk.Frame(root, bg=PANEL)
        tab_row.pack(fill="x", padx=20, pady=(14, 0))
        tab_row.configure(highlightbackground="#2a3a5c", highlightthickness=1)

        self._mode_btns = {}
        for mode, cfg in MODE_CFG.items():
            btn = tk.Label(tab_row, text=cfg["label"], bg=PANEL, fg=MUTED,
                           font=("Segoe UI", 11), padx=16, pady=8,
                           cursor="hand2")
            btn.pack(side="left")
            btn.bind("<Button-1>", lambda e, m=mode: self._switch_mode(m))
            btn.bind("<Enter>", lambda e, b=btn: b.configure(fg=TEXT) if b != self._mode_btns.get(self.mode) else None)
            btn.bind("<Leave>", lambda e, b=btn, m=mode: b.configure(fg=MUTED) if m != self.mode else None)
            self._mode_btns[mode] = btn

        # ── circular canvas ──
        self.canvas = tk.Canvas(root, width=300, height=300,
                                bg=DARK, highlightthickness=0)
        self.canvas.pack(pady=(20, 0))

        # background ring
        cx, cy, r = self.CX, self.CY, self.RING_R
        self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r,
                                outline="#2a3a5c", width=14, tags="bg_ring")

        # progress arc  (drawn fresh each tick)
        # time display
        self.canvas.create_text(cx, cy - 12, text="25:00",
                                fill=TEXT, font=("Segoe UI", 46, "bold"),
                                tags="time_txt")
        self.canvas.create_text(cx, cy + 42, text="专注",
                                fill=MUTED, font=("Segoe UI", 13),
                                tags="mode_lbl")

        # ── session dots ──
        self._dots_frame = tk.Frame(root, bg=DARK)
        self._dots_frame.pack(pady=(4, 0))

        # ── session counter text ──
        self._session_var = tk.StringVar(value="第 1 个番茄")
        tk.Label(root, textvariable=self._session_var,
                 bg=DARK, fg=MUTED, font=("Segoe UI", 11)).pack(pady=(6, 0))

        # ── control buttons ──
        ctrl = tk.Frame(root, bg=DARK)
        ctrl.pack(pady=22)

        self._start_btn = self._pill_btn(ctrl, "开始", ACCENT_WORK, self._toggle)
        self._start_btn.pack(side="left", padx=10)

        reset_btn = self._pill_btn(ctrl, "重置", BTN_BG, self._reset)
        reset_btn.pack(side="left", padx=10)

        # ── auto-advance toggle ──
        chk = tk.Checkbutton(root, text="自动进入下一阶段",
                             variable=self._auto_advance,
                             bg=DARK, fg=MUTED, selectcolor=DARK,
                             activebackground=DARK, activeforeground=TEXT,
                             font=("Segoe UI", 10), cursor="hand2")
        chk.pack()

        self._highlight_tab()
        self._draw_dots()

    def _pill_btn(self, parent, text, color, cmd):
        """Rounded-look button via Label."""
        btn = tk.Label(parent, text=text, bg=color, fg=TEXT,
                       font=("Segoe UI", 13, "bold"),
                       padx=28, pady=10, cursor="hand2",
                       relief="flat")
        btn.bind("<Button-1>", lambda e: cmd())
        btn.bind("<Enter>", lambda e: btn.configure(bg=self._lighten(color)))
        btn.bind("<Leave>", lambda e: btn.configure(bg=color))
        return btn

    @staticmethod
    def _lighten(hex_color):
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        r = min(255, r + 30)
        g = min(255, g + 30)
        b = min(255, b + 30)
        return f"#{r:02x}{g:02x}{b:02x}"

    # ── Drawing ──────────────────────────────────────────────────────────────

    def _draw_ring(self):
        self.canvas.delete("progress")
        color = MODE_CFG[self.mode]["color"]
        total = self.durations[self.mode] * 60
        fraction = self.time_left / total if total else 0
        extent = fraction * 360

        cx, cy, r = self.CX, self.CY, self.RING_R
        if extent > 0.5:
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=extent,
                style="arc", outline=color, width=14,
                tags="progress"
            )
        # keep text on top
        self.canvas.tag_raise("time_txt")
        self.canvas.tag_raise("mode_lbl")

    def _draw_dots(self):
        for w in self._dots_frame.winfo_children():
            w.destroy()
        color = MODE_CFG[self.mode]["color"]
        pos = self.completed_sessions % LONG_BREAK_AFTER
        for i in range(LONG_BREAK_AFTER):
            fg = color if i < pos else "#2a3a5c"
            tk.Label(self._dots_frame, text="●", bg=DARK, fg=fg,
                     font=("Segoe UI", 14)).pack(side="left", padx=4)

    def _highlight_tab(self):
        color = MODE_CFG[self.mode]["color"]
        for m, btn in self._mode_btns.items():
            if m == self.mode:
                btn.configure(fg=color, font=("Segoe UI", 11, "bold"))
            else:
                btn.configure(fg=MUTED, font=("Segoe UI", 11))

    # ── Timer logic ──────────────────────────────────────────────────────────

    def _refresh(self):
        mins, secs = divmod(self.time_left, 60)
        self.canvas.itemconfig("time_txt", text=f"{mins:02d}:{secs:02d}")
        self.canvas.itemconfig("mode_lbl", text=MODE_CFG[self.mode]["label"])
        self._draw_ring()

    def _switch_mode(self, mode, auto=False):
        if self._after_id:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.running = False
        self._start_btn.configure(text="开始")
        self.mode = mode
        self.time_left = self.durations[mode] * 60
        self._highlight_tab()
        self._draw_dots()
        self._refresh()
        if auto:
            self._toggle()   # immediately start next phase

    def _toggle(self):
        if self.running:
            self.running = False
            if self._after_id:
                self.root.after_cancel(self._after_id)
                self._after_id = None
            self._start_btn.configure(text="继续")
        else:
            self.running = True
            self._start_btn.configure(text="暂停")
            self._tick()

    def _tick(self):
        if not self.running:
            return
        if self.time_left > 0:
            self.time_left -= 1
            self._refresh()
            self._after_id = self.root.after(1000, self._tick)
        else:
            self._complete()

    def _complete(self):
        self.running = False
        self._start_btn.configure(text="开始")
        beep()

        if self.mode == "work":
            self.completed_sessions += 1
            self._draw_dots()
            if self.completed_sessions % LONG_BREAK_AFTER == 0:
                self._session_var.set(f"已完成 {self.completed_sessions} 个番茄 🎉")
                next_mode = "long_break"
                msg = f"完成 {self.completed_sessions} 个番茄！\n是否开始长休息（{self.durations['long_break']} 分钟）？"
            else:
                self._session_var.set(f"已完成 {self.completed_sessions} 个番茄")
                next_mode = "short_break"
                msg = f"专注结束！\n是否开始短休息（{self.durations['short_break']} 分钟）？"
        else:
            next_mode = "work"
            next_n = self.completed_sessions + 1
            self._session_var.set(f"第 {next_n} 个番茄")
            msg = f"休息结束！\n是否开始第 {next_n} 个专注时间？"

        if self._auto_advance.get():
            self._switch_mode(next_mode, auto=True)
        else:
            self._show_notify(msg, next_mode)

    def _show_notify(self, msg, next_mode):
        win = tk.Toplevel(self.root)
        win.title("提醒")
        win.geometry("300x160")
        win.configure(bg=PANEL)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text=msg, bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 12), wraplength=260,
                 justify="center").pack(pady=24)

        btn_row = tk.Frame(win, bg=PANEL)
        btn_row.pack()

        color = MODE_CFG[next_mode]["color"]
        tk.Button(btn_row, text="好的，开始",
                  bg=color, fg=TEXT, relief="flat",
                  font=("Segoe UI", 11, "bold"),
                  padx=14, pady=6,
                  command=lambda: (win.destroy(), self._switch_mode(next_mode))
                  ).pack(side="left", padx=8)

        tk.Button(btn_row, text="稍后",
                  bg=BTN_BG, fg=TEXT, relief="flat",
                  font=("Segoe UI", 11),
                  padx=14, pady=6,
                  command=win.destroy
                  ).pack(side="left", padx=8)

    def _reset(self):
        if self._after_id:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.running = False
        self._start_btn.configure(text="开始")
        self.time_left = self.durations[self.mode] * 60
        self._refresh()

    # ── Settings dialog ──────────────────────────────────────────────────────

    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("设置")
        win.geometry("300x240")
        win.configure(bg=PANEL)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text="自定义时长（分钟）", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(pady=(18, 10))

        fields = [
            ("专注时长", "work"),
            ("短休息时长", "short_break"),
            ("长休息时长", "long_break"),
        ]
        entries = {}
        for label, key in fields:
            row = tk.Frame(win, bg=PANEL)
            row.pack(fill="x", padx=30, pady=4)
            tk.Label(row, text=label, bg=PANEL, fg=TEXT,
                     font=("Segoe UI", 11), width=10, anchor="w").pack(side="left")
            var = tk.StringVar(value=str(self.durations[key]))
            e = tk.Entry(row, textvariable=var, width=6,
                         bg=BTN_BG, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=("Segoe UI", 11))
            e.pack(side="left")
            entries[key] = var

        def save():
            try:
                for key, var in entries.items():
                    val = int(var.get())
                    assert 1 <= val <= 90
                    self.durations[key] = val
                self._reset()
                win.destroy()
            except Exception:
                pass

        tk.Button(win, text="保存", bg=ACCENT_WORK, fg=TEXT,
                  relief="flat", font=("Segoe UI", 11, "bold"),
                  padx=20, pady=6, command=save).pack(pady=16)


# ── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    root = tk.Tk()
    # centre window
    root.update_idletasks()
    w, h = 360, 600
    x = (root.winfo_screenwidth() - w) // 2
    y = (root.winfo_screenheight() - h) // 2
    root.geometry(f"{w}x{h}+{x}+{y}")
    PomodoroApp(root)
    root.mainloop()
