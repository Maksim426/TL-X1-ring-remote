"""gui.py — монохромный графический интерфейс управления TL-X1 для Windows."""
from __future__ import annotations

import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import config as C
import win_input as WI
from service import WindowsRingService

try:
    import pystray  # type: ignore
    from PIL import Image, ImageDraw  # type: ignore

    HAVE_TRAY = True
except Exception:
    HAVE_TRAY = False


def _make_tray_icon():
    img = Image.new("RGBA", (64, 64), (18, 18, 20, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, 58, 58), outline=(235, 235, 240, 255), width=4)
    d.ellipse((20, 20, 44, 44), fill=(235, 235, 240, 255))
    return img


class RingWindowsApp:
    BG = "#111214"
    SURFACE = "#1A1C20"
    SURFACE_ALT = "#24272C"
    BORDER = "#32363D"
    TEXT = "#F2F4F7"
    MUTED = "#9AA2AE"
    ACCENT = "#FFFFFF"

    def __init__(self, start_minimized: bool = False):
        self.cfg = C.load_config()
        self.sel_mode_idx = 0
        self.sel_slot = "up"
        self.status_text = "Готово"
        self.tray_icon = None
        self.root = tk.Tk()
        self.root.title(f"{C.APP_NAME} — Windows v{C.VERSION}")
        self.root.geometry("980x680")
        self.root.minsize(780, 520)
        self.root.configure(bg=self.BG)

        self._setup_styles()
        self.service = WindowsRingService(self.cfg, on_state=self._on_service_state)
        self._build_ui()
        self._refresh_modes_list()
        self._load_mode_page()
        self.service.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if HAVE_TRAY:
            self._start_tray()
        if start_minimized and HAVE_TRAY:
            self.root.withdraw()

    def _setup_styles(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure(".", background=self.BG, foreground=self.TEXT, fieldbackground=self.SURFACE_ALT, bordercolor=self.BORDER, font=("Segoe UI", 9))
        st.configure("Card.TFrame", background=self.SURFACE, relief="flat")
        st.configure("Sidebar.TFrame", background="#15171A")
        st.configure("TButton", background=self.SURFACE_ALT, foreground=self.TEXT, padding=(10, 6), borderwidth=1)
        st.map("TButton", background=[("active", "#30343B")])
        st.configure("Primary.TButton", background="#F2F4F7", foreground="#111214", padding=(12, 6))
        st.map("Primary.TButton", background=[("active", "#DCE0E6")])
        st.configure("TNotebook", background=self.BG, borderwidth=0)
        st.configure("TNotebook.Tab", background=self.SURFACE, foreground=self.MUTED, padding=(14, 7))
        st.map("TNotebook.Tab", background=[("selected", self.SURFACE_ALT)], foreground=[("selected", self.TEXT)])
        st.configure("TCheckbutton", background=self.SURFACE, foreground=self.TEXT)
        st.configure("TCombobox", fieldbackground=self.SURFACE_ALT, background=self.SURFACE_ALT, foreground=self.TEXT)

    def _build_ui(self):
        # Top bar
        top = tk.Frame(self.root, bg=self.SURFACE, height=54, highlightthickness=1, highlightbackground=self.BORDER)
        top.pack(fill="x")
        top.pack_propagate(False)

        tk.Label(top, text=C.APP_NAME, bg=self.SURFACE, fg=self.TEXT, font=("Segoe UI", 12, "bold")).pack(side="left", padx=16)
        tk.Label(top, text=C.APP_SUBTITLE, bg=self.SURFACE, fg=self.MUTED, font=("Segoe UI", 9)).pack(side="left")

        btn_bar = tk.Frame(top, bg=self.SURFACE)
        btn_bar.pack(side="right", padx=12)
        ttk.Button(btn_bar, text="Импорт .toml", command=self._import_toml).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Экспорт .toml", command=self._export_toml).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Сохранить", style="Primary.TButton", command=self._save_all).pack(side="left", padx=4)

        # Body
        body = tk.Frame(self.root, bg=self.BG)
        body.pack(fill="both", expand=True)

        # Sidebar
        side = tk.Frame(body, bg="#15171A", width=220, highlightthickness=1, highlightbackground=self.BORDER)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        tk.Label(side, text="Режимы TL-X1", bg="#15171A", fg=self.MUTED, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(14, 6))
        self.mode_list = tk.Listbox(
            side, bg="#15171A", fg=self.TEXT, selectbackground="#2C313A", selectforeground=self.TEXT,
            activestyle="none", relief="flat", borderwidth=0, highlightthickness=0, font=("Segoe UI", 10),
        )
        self.mode_list.pack(fill="both", expand=True, padx=8, pady=4)
        self.mode_list.bind("<<ListboxSelect>>", self._on_mode_select)

        m_btns = tk.Frame(side, bg="#15171A")
        m_btns.pack(fill="x", padx=10, pady=10)
        ttk.Button(m_btns, text="+ Режим", command=self._add_mode).pack(fill="x", pady=2)
        row2 = tk.Frame(m_btns, bg="#15171A")
        row2.pack(fill="x", pady=2)
        ttk.Button(row2, text="Копия", command=self._dup_mode).pack(side="left", expand=True, fill="x", padx=(0, 2))
        ttk.Button(row2, text="Удалить", command=self._del_mode).pack(side="left", expand=True, fill="x", padx=(2, 0))

        # Main notebook
        self.nb = ttk.Notebook(body)
        self.nb.pack(side="left", fill="both", expand=True, padx=14, pady=14)

        self.tab_remote = tk.Frame(self.nb, bg=self.BG)
        self.tab_gestures = tk.Frame(self.nb, bg=self.BG)
        self.tab_settings = tk.Frame(self.nb, bg=self.BG)
        self.nb.add(self.tab_remote, text="Кнопки пульта")
        self.nb.add(self.tab_gestures, text="Жесты и свайпы")
        self.nb.add(self.tab_settings, text="Настройки и профили")

        self._build_remote_tab()
        self._build_gestures_tab()
        self._build_settings_tab()

        # Bottom status
        self.status_lbl = tk.Label(
            self.root, text="Инициализация...", bg=self.SURFACE, fg=self.MUTED,
            anchor="w", padx=14, pady=6, font=("Segoe UI", 9),
        )
        self.status_lbl.pack(fill="x", side="bottom")

    def _build_remote_tab(self):
        hdr = tk.Frame(self.tab_remote, bg=self.SURFACE, padx=16, pady=12, highlightthickness=1, highlightbackground=self.BORDER)
        hdr.pack(fill="x", pady=(8, 12))

        tk.Label(hdr, text="Название:", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        self.mode_name_var = tk.StringVar()
        name_ent = tk.Entry(hdr, textvariable=self.mode_name_var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=24)
        name_ent.pack(side="left", padx=(6, 16), ipady=4)
        name_ent.bind("<KeyRelease>", self._on_mode_name_edit)

        tk.Label(hdr, text="Сенсор:", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        self.touch_var = tk.StringVar()
        touch_cb = ttk.Combobox(hdr, textvariable=self.touch_var, values=[t[0] for t in C.TOUCH_MODES], state="readonly", width=12)
        touch_cb.pack(side="left", padx=6)
        touch_cb.bind("<<ComboboxSelected>>", self._on_touch_change)

        ttk.Button(hdr, text="Включить режим", style="Primary.TButton", command=self._activate_current_mode).pack(side="right")

        # Interactive 7-button TL-X1 pad
        pad_card = tk.Frame(self.tab_remote, bg=self.SURFACE, padx=20, pady=20, highlightthickness=1, highlightbackground=self.BORDER)
        pad_card.pack(fill="x", pady=(0, 12))

        grid = tk.Frame(pad_card, bg=self.SURFACE)
        grid.pack()
        self.pad_buttons: dict[str, tk.Button] = {}
        for slot, glyph, label, (r, c), _ in C.PHYSICAL_SLOTS:
            btn = tk.Button(
                grid, text=f"{glyph}\n—", width=11, height=3,
                bg=self.SURFACE_ALT, fg=self.TEXT, activebackground="#3B414B", activeforeground=self.TEXT,
                relief="flat", bd=1, highlightthickness=1, highlightbackground=self.BORDER,
                font=("Segoe UI", 10, "bold"), command=lambda s=slot: self._select_slot(s),
            )
            btn.grid(row=r, column=c, padx=8, pady=6)
            self.pad_buttons[slot] = btn

        # Action editor for selected button
        ed = tk.Frame(self.tab_remote, bg=self.SURFACE, padx=16, pady=14, highlightthickness=1, highlightbackground=self.BORDER)
        ed.pack(fill="x")

        top_row = tk.Frame(ed, bg=self.SURFACE)
        top_row.pack(fill="x", pady=(0, 8))
        self.slot_title_lbl = tk.Label(top_row, text="Кнопка: Вверх [KEY_VOLUMEUP]", bg=self.SURFACE, fg=self.TEXT, font=("Segoe UI", 10, "bold"))
        self.slot_title_lbl.pack(side="left")
        self.learn_btn = ttk.Button(top_row, text="Определить кнопку с пульта", command=self._start_learn)
        self.learn_btn.pack(side="right")

        form = tk.Frame(ed, bg=self.SURFACE)
        form.pack(fill="x")
        self.preset_ids = [p[0] for p in C.ACTION_PRESETS]
        self.preset_labels = [p[1] for p in C.ACTION_PRESETS]
        self.btn_preset_var = tk.StringVar()
        self.btn_preset_cb = ttk.Combobox(form, textvariable=self.btn_preset_var, values=self.preset_labels, state="readonly", width=32)
        self.btn_preset_cb.pack(side="left", padx=(0, 8))
        self.btn_preset_cb.bind("<<ComboboxSelected>>", self._on_btn_action_change)

        self.btn_param_var = tk.StringVar()
        self.btn_param_ent = tk.Entry(form, textvariable=self.btn_param_var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat")
        self.btn_param_ent.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        self.btn_param_ent.bind("<KeyRelease>", self._on_btn_action_change)

        ttk.Button(form, text="Тест", command=self._test_selected_action).pack(side="right")

    def _build_gestures_tab(self):
        wrap = tk.Frame(self.tab_gestures, bg=self.SURFACE, padx=16, pady=14, highlightthickness=1, highlightbackground=self.BORDER)
        wrap.pack(fill="both", expand=True, pady=8)
        tk.Label(wrap, text="Жесты сенсорной поверхности TL-X1", bg=self.SURFACE, fg=self.TEXT, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 10))
        self.gesture_vars: dict[str, tk.StringVar] = {}
        for gkey, glabel in C.GESTURES:
            row = tk.Frame(wrap, bg=self.SURFACE)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"{glabel} ({gkey})", width=30, anchor="w", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
            var = tk.StringVar()
            ent = tk.Entry(row, textvariable=var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat")
            ent.pack(side="left", fill="x", expand=True, ipady=4, padx=6)
            ent.bind("<KeyRelease>", lambda _e, k=gkey, v=var: self._on_gesture_edit(k, v.get()))
            self.gesture_vars[gkey] = var

    def _build_settings_tab(self):
        s_card = tk.Frame(self.tab_settings, bg=self.SURFACE, padx=16, pady=14, highlightthickness=1, highlightbackground=self.BORDER)
        s_card.pack(fill="x", pady=(8, 12))
        s = self.cfg["settings"]

        self.var_intercept = tk.BooleanVar(value=bool(s.get("intercept_enabled", True)))
        self.var_autostart = tk.BooleanVar(value=bool(s.get("autostart", False)))
        self.var_scroll_inv = tk.BooleanVar(value=bool(s.get("scroll_invert", False)))
        self.var_tx_inv = tk.BooleanVar(value=bool(s.get("touch_invert_x", True)))
        self.var_ty_inv = tk.BooleanVar(value=bool(s.get("touch_invert_y", True)))
        self.var_hold_ms = tk.StringVar(value=str(s.get("hold_ms", 700)))
        self.var_sens = tk.StringVar(value=str(s.get("scroll_sensitivity", 0.04)))
        self.var_mode_btn = tk.StringVar(value=str(s.get("mode_button", "KEY_NEXTSONG")))

        for text, var in (
            ("Перехватывать кнопки пульта TL-X1 в фоне", self.var_intercept),
            ("Запускать вместе с Windows (автозапуск в трее)", self.var_autostart),
            ("Инвертировать скролл", self.var_scroll_inv),
            ("Инверсия оси X (свайпы влево/вправо)", self.var_tx_inv),
            ("Инверсия оси Y (свайпы вверх/вниз)", self.var_ty_inv),
        ):
            ttk.Checkbutton(s_card, text=text, variable=var, command=self._apply_settings).pack(anchor="w", pady=3)

        num_row = tk.Frame(s_card, bg=self.SURFACE)
        num_row.pack(fill="x", pady=(10, 0))
        tk.Label(num_row, text="Кнопка смены режима:", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        mb_ent = tk.Entry(num_row, textvariable=self.var_mode_btn, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=18)
        mb_ent.pack(side="left", padx=(6, 16), ipady=3)
        tk.Label(num_row, text="Удержание (мс):", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        tk.Entry(num_row, textvariable=self.var_hold_ms, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=8).pack(side="left", padx=(6, 16), ipady=3)
        tk.Label(num_row, text="Чувствительность:", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        tk.Entry(num_row, textvariable=self.var_sens, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=8).pack(side="left", padx=6, ipady=3)
        ttk.Button(num_row, text="Применить", command=self._apply_settings).pack(side="right")

        p_card = tk.Frame(self.tab_settings, bg=self.SURFACE, padx=16, pady=14, highlightthickness=1, highlightbackground=self.BORDER)
        p_card.pack(fill="both", expand=True)
        tk.Label(p_card, text=f"Путь к конфигу: {C.CONFIG_PATH}", bg=self.SURFACE, fg=self.MUTED, font=("Consolas", 9)).pack(anchor="w", pady=(0, 8))
        p_row = tk.Frame(p_card, bg=self.SURFACE)
        p_row.pack(fill="x", pady=(0, 8))
        self.profile_name_var = tk.StringVar()
        tk.Entry(p_row, textvariable=self.profile_name_var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        ttk.Button(p_row, text="Сохранить профиль", command=self._save_profile).pack(side="left", padx=2)
        ttk.Button(p_row, text="Сбросить конфиг", command=self._reset_config).pack(side="left", padx=2)
        self.profiles_list = tk.Listbox(p_card, bg=self.SURFACE_ALT, fg=self.TEXT, relief="flat", height=6)
        self.profiles_list.pack(fill="x", pady=4)
        self._refresh_profiles()
        pb2 = tk.Frame(p_card, bg=self.SURFACE)
        pb2.pack(fill="x")
        ttk.Button(pb2, text="Применить профиль", command=self._apply_profile).pack(side="left", padx=(0, 6))
        ttk.Button(pb2, text="Удалить профиль", command=self._delete_profile).pack(side="left")

    def _current_mode(self) -> dict:
        self.sel_mode_idx = max(0, min(self.sel_mode_idx, len(self.cfg["modes"]) - 1))
        return self.cfg["modes"][self.sel_mode_idx]

    def _refresh_modes_list(self):
        self.mode_list.delete(0, "end")
        active_id = self.service.current_mode().get("id")
        for m in self.cfg["modes"]:
            mark = "● " if m["id"] == active_id else "   "
            self.mode_list.insert("end", mark + m.get("name", "Режим"))
        self.mode_list.selection_set(self.sel_mode_idx)

    def _load_mode_page(self):
        m = self._current_mode()
        self.mode_name_var.set(m.get("name", ""))
        self.touch_var.set(m.get("touch", "gestures"))
        for slot, glyph, _label, _pos, _key in C.PHYSICAL_SLOTS:
            ev_key = self.cfg["keymap"][slot]
            summ = C.action_summary(m["buttons"].get(ev_key, "none"))
            is_sel = slot == self.sel_slot
            self.pad_buttons[slot].configure(
                text=f"{glyph}\n{summ}",
                bg="#F2F4F7" if is_sel else self.SURFACE_ALT,
                fg="#111214" if is_sel else self.TEXT,
            )
        self._select_slot(self.sel_slot)
        for gk, var in self.gesture_vars.items():
            var.set(m["gestures"].get(gk, "none"))

    def _select_slot(self, slot: str):
        self.sel_slot = slot
        m = self._current_mode()
        ev_key = self.cfg["keymap"][slot]
        label = next((l for s, _, l, _, _ in C.PHYSICAL_SLOTS if s == slot), slot)
        self.slot_title_lbl.configure(text=f"Кнопка: {label}  [{ev_key}]")
        raw = m["buttons"].get(ev_key, "none")
        preset, param = C.parse_action(raw)
        if preset in self.preset_ids:
            self.btn_preset_cb.current(self.preset_ids.index(preset))
        else:
            self.btn_preset_cb.current(0)
        self.btn_param_var.set("" if param is None else str(param))
        for s, btn in self.pad_buttons.items():
            sel = s == slot
            btn.configure(bg="#F2F4F7" if sel else self.SURFACE_ALT, fg="#111214" if sel else self.TEXT)

    def _on_btn_action_change(self, _evt=None):
        idx = self.btn_preset_cb.current()
        if idx < 0:
            return
        preset = self.preset_ids[idx]
        param = self.btn_param_var.get()
        ev_key = self.cfg["keymap"][self.sel_slot]
        raw = C.build_action(preset, param)
        m = self._current_mode()
        m["buttons"][ev_key] = raw
        glyph = next((g for s, g, _, _, _ in C.PHYSICAL_SLOTS if s == self.sel_slot), "")
        self.pad_buttons[self.sel_slot].configure(text=f"{glyph}\n{C.action_summary(raw)}")
        self.service.update_config(self.cfg)

    def _on_gesture_edit(self, gkey: str, val: str):
        self._current_mode()["gestures"][gkey] = val.strip() or "none"
        self.service.update_config(self.cfg)

    def _on_mode_select(self, _evt=None):
        sel = self.mode_list.curselection()
        if sel:
            self.sel_mode_idx = int(sel[0])
            self._load_mode_page()

    def _on_mode_name_edit(self, _evt=None):
        self._current_mode()["name"] = self.mode_name_var.get()
        self._refresh_modes_list()
        self.service.update_config(self.cfg)

    def _on_touch_change(self, _evt=None):
        self._current_mode()["touch"] = self.touch_var.get()
        self.service.update_config(self.cfg)

    def _activate_current_mode(self):
        mid = self._current_mode()["id"]
        self.service.set_mode_by_id(mid)
        self._refresh_modes_list()

    def _test_selected_action(self):
        ev_key = self.cfg["keymap"][self.sel_slot]
        raw = self._current_mode()["buttons"].get(ev_key, "none")
        self.service.perform(raw)

    def _start_learn(self):
        self.learn_btn.configure(text="Нажмите кнопку на кольце...")

        def on_learned(kname: str):
            def ui_apply():
                old = self.cfg["keymap"][self.sel_slot]
                self.cfg["keymap"][self.sel_slot] = kname
                self.cfg["buttons"].setdefault(kname, self.sel_slot)
                for m in self.cfg["modes"]:
                    if kname not in m["buttons"] or m["buttons"][kname] == "none":
                        m["buttons"][kname] = m["buttons"].get(old, "none")
                C.save_config(self.cfg)
                self.service.update_config(self.cfg)
                self.learn_btn.configure(text="Определить кнопку с пульта")
                self._load_mode_page()

            self.root.after(0, ui_apply)

        self.service.start_learn(on_learned)

    def _add_mode(self):
        self.cfg["modes"].append(C.make_mode(f"Режим {len(self.cfg['modes']) + 1}", self.cfg["modes"], self.cfg["keymap"]))
        self.sel_mode_idx = len(self.cfg["modes"]) - 1
        self._refresh_modes_list()
        self._load_mode_page()
        self.service.update_config(self.cfg)

    def _dup_mode(self):
        m = self._current_mode()
        self.cfg["modes"].insert(self.sel_mode_idx + 1, C.duplicate_mode(m, self.cfg["modes"]))
        self.sel_mode_idx += 1
        self._refresh_modes_list()
        self._load_mode_page()
        self.service.update_config(self.cfg)

    def _del_mode(self):
        if len(self.cfg["modes"]) <= 1:
            return
        self.cfg["modes"].pop(self.sel_mode_idx)
        self.sel_mode_idx = max(0, self.sel_mode_idx - 1)
        self._refresh_modes_list()
        self._load_mode_page()
        self.service.update_config(self.cfg)

    def _apply_settings(self):
        s = self.cfg["settings"]
        s["intercept_enabled"] = bool(self.var_intercept.get())
        s["autostart"] = bool(self.var_autostart.get())
        s["scroll_invert"] = bool(self.var_scroll_inv.get())
        s["touch_invert_x"] = bool(self.var_tx_inv.get())
        s["touch_invert_y"] = bool(self.var_ty_inv.get())
        s["mode_button"] = self.var_mode_btn.get().strip().upper()
        try:
            s["hold_ms"] = max(250, min(3000, int(self.var_hold_ms.get())))
        except ValueError:
            pass
        try:
            s["scroll_sensitivity"] = max(0.001, min(0.5, float(self.var_sens.get())))
        except ValueError:
            pass
        WI.set_windows_autostart(s["autostart"])
        self.service.update_config(self.cfg)
        C.save_config(self.cfg)
        self.status_lbl.configure(text="Настройки применены и сохранены")

    def _save_all(self):
        C.save_config(self.cfg)
        self.service.update_config(self.cfg)
        self.status_lbl.configure(text=f"Сохранено в {C.CONFIG_PATH}")

    def _import_toml(self):
        p = filedialog.askopenfilename(title="Импорт config.toml", filetypes=[("TOML", "*.toml")])
        if not p:
            return
        try:
            self.cfg = C.load_config_file(Path(p))
            C.save_config(self.cfg)
            self.service.update_config(self.cfg)
            self.sel_mode_idx = 0
            self._refresh_modes_list()
            self._load_mode_page()
            self.status_lbl.configure(text=f"Импортировано из {os.path.basename(p)}")
        except Exception as e:
            messagebox.showerror("Ошибка импорта", str(e))

    def _export_toml(self):
        p = filedialog.asksaveasfilename(title="Экспорт config.toml", defaultextension=".toml", initialfile="ring-remote.toml", filetypes=[("TOML", "*.toml")])
        if not p:
            return
        Path(p).write_text(C.dumps_config(C.normalize(self.cfg)), encoding="utf-8")
        self.status_lbl.configure(text=f"Экспортировано в {os.path.basename(p)}")

    def _refresh_profiles(self):
        self.profiles_list.delete(0, "end")
        for n in C.list_profiles():
            self.profiles_list.insert("end", n)

    def _save_profile(self):
        try:
            nm = C.save_profile(self.profile_name_var.get(), self.cfg)
            self.profile_name_var.set("")
            self._refresh_profiles()
            self.status_lbl.configure(text=f"Профиль «{nm}» сохранён")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _apply_profile(self):
        sel = self.profiles_list.curselection()
        if not sel:
            return
        nm = self.profiles_list.get(sel[0])
        self.cfg = C.load_profile(nm)
        C.save_config(self.cfg)
        self.service.update_config(self.cfg)
        self.sel_mode_idx = 0
        self._refresh_modes_list()
        self._load_mode_page()

    def _delete_profile(self):
        sel = self.profiles_list.curselection()
        if not sel:
            return
        C.delete_profile(self.profiles_list.get(sel[0]))
        self._refresh_profiles()

    def _reset_config(self):
        if messagebox.askyesno("Сброс", "Сбросить конфиг TL-X1 к стандартным режимам?"):
            self.cfg = C.default_config()
            C.save_config(self.cfg)
            self.service.update_config(self.cfg)
            self.sel_mode_idx = 0
            self._refresh_modes_list()
            self._load_mode_page()

    def _on_service_state(self, st: dict):
        def update():
            conn = "● TL-X1 подключён" if st["connected"] else "◌ Перехват активен (ожидание TL-X1)"
            ev = f" | {st['last_event']}" if st.get("last_event") else ""
            self.status_lbl.configure(text=f"{conn} | режим: {st['mode_name']}{ev}")
            self._refresh_modes_list()

        self.root.after(0, update)

    def _start_tray(self):
        menu = pystray.Menu(
            pystray.MenuItem("Открыть TL-X1 Remote", lambda: self.root.after(0, self.root.deiconify)),
            pystray.MenuItem("Следующий режим", lambda: self.service.step_mode(1)),
            pystray.MenuItem("Выход", lambda: self.root.after(0, self._quit_all)),
        )
        self.tray_icon = pystray.Icon("tl-x1-ring-remote", _make_tray_icon(), C.APP_NAME, menu)
        self.tray_icon.run_detached()

    def _on_close(self):
        C.save_config(self.cfg)
        if HAVE_TRAY and self.tray_icon is not None:
            self.root.withdraw()
        else:
            self._quit_all()

    def _quit_all(self):
        self.service.stop()
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()
