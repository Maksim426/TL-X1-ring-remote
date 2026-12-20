"""gui.py — монохромный графический интерфейс управления 7-кнопочным пультом TL-X1 для Windows."""
from __future__ import annotations

import os
import queue
import threading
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
        self.cfg, self._config_error = C.load_config_safe()
        self._backed_up_corrupt = False
        self._last_active_mode_id = ""
        self._learning = False
        self.sel_mode_idx = 0
        self.sel_slot = "up"
        self.tray_icon = None
        self._bg_events_running = True
        self._show_evt = WI.create_named_event(WI.SHOW_WINDOW_EVENT)
        self._stop_evt = WI.create_named_event(WI.STOP_DAEMON_EVENT)
        self._bg_thread: threading.Thread | None = None
        self.root = tk.Tk()
        self.root.title(f"{C.APP_NAME} — Windows v{C.VERSION}")
        self.root.geometry("940x640")
        self.root.minsize(760, 500)
        self.root.configure(bg=self.BG)

        self._ui_queue: queue.Queue = queue.Queue()
        self._poll_job = None
        self._setup_styles()
        self.service = WindowsRingService(self.cfg, on_state=self._on_service_state)
        self._build_ui()
        self._refresh_modes_list()
        self._load_mode_page()
        self._poll_job = self.root.after(40, self._drain_ui_queue)
        self.service.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if HAVE_TRAY:
            self._start_tray()
        self._start_bg_event_listener()
        if start_minimized:
            self._hide_to_background()
        if self._config_error:
            self.status_lbl.configure(text=f"Внимание: {self._config_error} (сделаем .bak при сохранении)")

    def _enqueue_ui(self, fn):
        self._ui_queue.put(fn)

    def _drain_ui_queue(self):
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                pass
        try:
            self._poll_job = self.root.after(40, self._drain_ui_queue)
        except Exception:
            self._poll_job = None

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
        top = tk.Frame(self.root, bg=self.SURFACE, height=54, highlightthickness=1, highlightbackground=self.BORDER)
        top.pack(fill="x")
        top.pack_propagate(False)

        tk.Label(top, text=C.APP_NAME, bg=self.SURFACE, fg=self.TEXT, font=("Segoe UI", 12, "bold")).pack(side="left", padx=16)
        tk.Label(top, text=C.APP_SUBTITLE, bg=self.SURFACE, fg=self.MUTED, font=("Segoe UI", 9)).pack(side="left")

        btn_bar = tk.Frame(top, bg=self.SURFACE)
        btn_bar.pack(side="right", padx=12)
        ttk.Button(btn_bar, text="В фон (трей)", command=self._hide_to_background).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Импорт .toml", command=self._import_toml).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Экспорт .toml", command=self._export_toml).pack(side="left", padx=4)
        ttk.Button(btn_bar, text="Сохранить", style="Primary.TButton", command=self._save_all).pack(side="left", padx=4)

        body = tk.Frame(self.root, bg=self.BG)
        body.pack(fill="both", expand=True)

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

        self.nb = ttk.Notebook(body)
        self.nb.pack(side="left", fill="both", expand=True, padx=14, pady=14)

        self.tab_remote = tk.Frame(self.nb, bg=self.BG)
        self.tab_settings = tk.Frame(self.nb, bg=self.BG)
        self.nb.add(self.tab_remote, text="7 кнопок пульта")
        self.nb.add(self.tab_settings, text="Настройки и профили")

        self._build_remote_tab()
        self._build_settings_tab()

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
        name_ent = tk.Entry(hdr, textvariable=self.mode_name_var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=26)
        name_ent.pack(side="left", padx=(6, 16), ipady=4)
        name_ent.bind("<KeyRelease>", self._on_mode_name_edit)

        ttk.Button(hdr, text="Включить режим", style="Primary.TButton", command=self._activate_current_mode).pack(side="right")

        pad_card = tk.Frame(self.tab_remote, bg=self.SURFACE, padx=20, pady=20, highlightthickness=1, highlightbackground=self.BORDER)
        pad_card.pack(fill="x", pady=(0, 12))

        grid = tk.Frame(pad_card, bg=self.SURFACE)
        grid.pack()
        self.pad_buttons: dict[str, tk.Button] = {}
        for slot, glyph, _label, (r, c), _ in C.PHYSICAL_SLOTS:
            btn = tk.Button(
                grid, text=f"{glyph}\n—", width=11, height=3,
                bg=self.SURFACE_ALT, fg=self.TEXT, activebackground="#3B414B", activeforeground=self.TEXT,
                relief="flat", bd=1, highlightthickness=1, highlightbackground=self.BORDER,
                font=("Segoe UI", 10, "bold"), command=lambda s=slot: self._select_slot(s),
            )
            btn.grid(row=r, column=c, padx=8, pady=6)
            self.pad_buttons[slot] = btn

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
        self.preset_kinds = {p[0]: p[2] for p in C.ACTION_PRESETS}
        self.btn_preset_var = tk.StringVar()
        self.btn_preset_cb = ttk.Combobox(form, textvariable=self.btn_preset_var, values=self.preset_labels, state="readonly", width=32)
        self.btn_preset_cb.pack(side="left", padx=(0, 8))
        self.btn_preset_cb.bind("<<ComboboxSelected>>", self._on_btn_action_change)

        self.btn_param_var = tk.StringVar()
        self.btn_param_ent = tk.Entry(form, textvariable=self.btn_param_var, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat")
        self.btn_param_ent.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        self.btn_param_ent.bind("<KeyRelease>", self._on_btn_action_change)

        ttk.Button(form, text="Тест", command=self._test_selected_action).pack(side="right")

        self.dup_warn_lbl = tk.Label(
            ed, text="", bg=self.SURFACE, fg="#F5B971", anchor="w", justify="left",
            wraplength=620, font=("Segoe UI", 8),
        )
        self.dup_warn_lbl.pack(fill="x", pady=(6, 0))

    def _build_settings_tab(self):
        s_card = tk.Frame(self.tab_settings, bg=self.SURFACE, padx=16, pady=14, highlightthickness=1, highlightbackground=self.BORDER)
        s_card.pack(fill="x", pady=(8, 12))
        s = self.cfg["settings"]

        self.var_intercept = tk.BooleanVar(value=bool(s.get("intercept_enabled", True)))
        self.var_autostart = tk.BooleanVar(value=bool(s.get("autostart", False)))
        self.var_min_to_tray = tk.BooleanVar(value=bool(s.get("minimize_to_tray", True)))
        self.var_notify = tk.BooleanVar(value=bool(s.get("notify", True)))
        self.var_scroll_inv = tk.BooleanVar(value=bool(s.get("scroll_invert", False)))
        self.var_mouse_decode = tk.BooleanVar(value=bool(s.get("mouse_decode", False)))
        self.var_hold_ms = tk.StringVar(value=str(s.get("hold_ms", 700)))
        self.var_mode_btn = tk.StringVar(value=str(s.get("mode_button", "KEY_NEXTSONG")))

        for text, var in (
            ("Перехватывать кнопки пульта TL-X1 в фоне", self.var_intercept),
            ("Сворачивать в фон (трей) при закрытии окна", self.var_min_to_tray),
            ("Запускать вместе с Windows (автозапуск в трее)", self.var_autostart),
            ("Показывать уведомления о смене режима", self.var_notify),
            ("Инвертировать прокрутку (для кнопок со скроллом)", self.var_scroll_inv),
            ("Распознавать кнопки TL-X1, идущие как ЛКМ + сдвиг мыши", self.var_mouse_decode),
        ):
            ttk.Checkbutton(s_card, text=text, variable=var, command=self._apply_settings).pack(anchor="w", pady=3)

        bg_row = tk.Frame(s_card, bg=self.SURFACE)
        bg_row.pack(fill="x", pady=(8, 2))
        tray_info = "Трей активен: перехват работает в фоне даже после закрытия окна." if HAVE_TRAY else "Сворачивание в панель задач сохраняет фоновый перехват."
        tk.Label(bg_row, text=tray_info, bg=self.SURFACE, fg=self.MUTED, font=("Segoe UI", 8)).pack(side="left")
        ttk.Button(bg_row, text="Остановить и выйти", command=self._quit_all).pack(side="right", padx=(6, 0))
        ttk.Button(bg_row, text="Свернуть в фон", command=self._hide_to_background).pack(side="right")

        num_row = tk.Frame(s_card, bg=self.SURFACE)
        num_row.pack(fill="x", pady=(10, 0))
        tk.Label(num_row, text="Кнопка смены режима:", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        mb_ent = tk.Entry(num_row, textvariable=self.var_mode_btn, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=18)
        mb_ent.pack(side="left", padx=(6, 16), ipady=3)
        tk.Label(num_row, text="Удержание (мс):", bg=self.SURFACE, fg=self.MUTED).pack(side="left")
        tk.Entry(num_row, textvariable=self.var_hold_ms, bg=self.SURFACE_ALT, fg=self.TEXT, insertbackground=self.TEXT, relief="flat", width=8).pack(side="left", padx=(6, 16), ipady=3)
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
        ttk.Button(pb2, text="Удалить профиль", command=self._delete_profile).pack(side="left", padx=(0, 6))
        ttk.Button(pb2, text="Диагностика", command=self._show_diagnostics).pack(side="right")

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
        self._refresh_dup_warning()

    def _refresh_dup_warning(self):
        if not hasattr(self, "dup_warn_lbl"):
            return
        labels = {s: lbl for s, _, lbl, _, _ in C.PHYSICAL_SLOTS}
        by_key: dict[str, list[str]] = {}
        for slot, code in self.cfg["keymap"].items():
            by_key.setdefault(code, []).append(labels.get(slot, slot))
        dups = [(k, v) for k, v in by_key.items() if len(v) > 1]
        if not dups:
            self.dup_warn_lbl.configure(text="")
            return
        parts = [f"{k}: {', '.join(names)}" for k, names in dups]
        self.dup_warn_lbl.configure(
            text="Внимание — несколько кнопок используют один сигнал ("
            + "; ".join(parts)
            + "). Нажмите «Определить кнопку с пульта» или откройте «Диагностика»."
        )

    def _update_param_state(self, preset: str):
        kind = self.preset_kinds.get(preset)
        if kind is None:
            self.btn_param_ent.configure(state="disabled")
        else:
            self.btn_param_ent.configure(state="normal")

    def _select_slot(self, slot: str):
        if self._learning:
            self.service.cancel_learn()
            self._learning = False
            self.learn_btn.configure(text="Определить кнопку с пульта")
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
            preset = "none"
            self.btn_preset_cb.current(0)
        self.btn_param_var.set("" if param is None else str(param))
        self._update_param_state(preset)
        for s, btn in self.pad_buttons.items():
            sel = s == slot
            btn.configure(bg="#F2F4F7" if sel else self.SURFACE_ALT, fg="#111214" if sel else self.TEXT)

    def _on_btn_action_change(self, _evt=None):
        idx = self.btn_preset_cb.current()
        if idx < 0:
            return
        preset = self.preset_ids[idx]
        self._update_param_state(preset)
        param = self.btn_param_var.get()
        ev_key = self.cfg["keymap"][self.sel_slot]
        raw = C.build_action(preset, param)
        m = self._current_mode()
        m["buttons"][ev_key] = raw
        glyph = next((g for s, g, _, _, _ in C.PHYSICAL_SLOTS if s == self.sel_slot), "")
        self.pad_buttons[self.sel_slot].configure(text=f"{glyph}\n{C.action_summary(raw)}")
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

    def _activate_current_mode(self):
        mid = self._current_mode()["id"]
        self.service.set_mode_by_id(mid)
        self._refresh_modes_list()

    def _test_selected_action(self):
        ev_key = self.cfg["keymap"][self.sel_slot]
        raw = self._current_mode()["buttons"].get(ev_key, "none")
        if not raw or raw == "none":
            self.status_lbl.configure(text="Действие не выбрано")
            return
        self.service.perform(raw)

    def _start_learn(self):
        if self._learning:
            self.service.cancel_learn()
            self._learning = False
            self.learn_btn.configure(text="Определить кнопку с пульта")
            self.status_lbl.configure(text="Определение кнопки отменено")
            return
        self._learning = True
        self.learn_btn.configure(text="Отмена (нажмите на пульте...)")

        def on_learned(kname: str):
            slot = self.sel_slot

            def ui_apply():
                self._learning = False
                old = self.cfg["keymap"][slot]
                self.cfg["keymap"][slot] = kname
                slot_label = next((lbl for s, _, lbl, _, _ in C.PHYSICAL_SLOTS if s == slot), slot)
                self.cfg["buttons"].setdefault(kname, slot_label)
                for m in self.cfg["modes"]:
                    if kname not in m["buttons"] or m["buttons"][kname] == "none":
                        m["buttons"][kname] = m["buttons"].get(old, "none")
                other_keys = {v for s, v in self.cfg["keymap"].items() if s != slot}
                if self.cfg["settings"].get("mode_button") == old and old not in other_keys:
                    self.cfg["settings"]["mode_button"] = kname
                    self.var_mode_btn.set(kname)
                self._save_guarded()
                self.service.update_config(self.cfg)
                self.learn_btn.configure(text="Определить кнопку с пульта")
                self._load_mode_page()
                dup = next((s for s, k in self.cfg["keymap"].items() if s != slot and k == kname), None)
                if dup:
                    dup_lbl = next((lbl for s, _, lbl, _, _ in C.PHYSICAL_SLOTS if s == dup), dup)
                    messagebox.showwarning(
                        "Одинаковый сигнал",
                        f"Пульт отправил сигнал {kname}, который уже назначен кнопке «{dup_lbl}».\n\n"
                        "Если ваш TL-X1 отправляет кнопки как ЛКМ + сдвиг мыши, включите в настройках "
                        "«Распознавать кнопки TL-X1, идущие как ЛКМ + сдвиг мыши» и повторите определение.",
                    )

            self._enqueue_ui(ui_apply)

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
        removed = self.cfg["modes"].pop(self.sel_mode_idx)
        if self.cfg["settings"].get("default_mode") == removed["id"]:
            self.cfg["settings"]["default_mode"] = self.cfg["modes"][0]["id"]
        self.sel_mode_idx = max(0, self.sel_mode_idx - 1)
        self._refresh_modes_list()
        self._load_mode_page()
        self.service.update_config(self.cfg)

    def _save_guarded(self):
        if self._config_error and not self._backed_up_corrupt:
            C.backup_corrupt_config()
            self._backed_up_corrupt = True
            self._config_error = None
        C.save_config(self.cfg)

    def _sync_settings_vars(self):
        s = self.cfg["settings"]
        s["intercept_enabled"] = bool(self.var_intercept.get())
        s["autostart"] = bool(self.var_autostart.get())
        s["minimize_to_tray"] = bool(self.var_min_to_tray.get())
        s["notify"] = bool(self.var_notify.get())
        s["scroll_invert"] = bool(self.var_scroll_inv.get())
        s["mouse_decode"] = bool(self.var_mouse_decode.get())
        s["mode_button"] = self.var_mode_btn.get().strip().upper()
        try:
            s["hold_ms"] = max(250, min(3000, int(self.var_hold_ms.get())))
        except ValueError:
            pass

    def _apply_settings(self):
        self._sync_settings_vars()
        WI.set_windows_autostart(self.cfg["settings"]["autostart"])
        self.service.update_config(self.cfg)
        self._save_guarded()
        self.status_lbl.configure(text="Настройки применены и сохранены")

    def _save_all(self):
        self._sync_settings_vars()
        self._save_guarded()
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

    def _show_diagnostics(self):
        devs = WI.detect_tlx1_devices()
        hook_err = getattr(self.service._hook, "error", "")
        lines = [
            f"{C.APP_NAME} Windows v{C.VERSION}",
            f"Конфиг: {C.CONFIG_PATH}",
            f"Перехват WH_KEYBOARD_LL: {'ОШИБКА — ' + hook_err if hook_err else 'активен'}",
            f"Найденные TL-X1: {', '.join(devs) if devs else 'не найден (перехват всё равно работает по кодам клавиш)'}",
            f"Активный режим: {self.service.current_mode().get('name', '')}",
            f"Последнее событие: {self.service.last_event or '—'}",
            f"Системный трей: {'доступен' if HAVE_TRAY else 'недоступен'}",
        ]
        raw_ev = list(getattr(self.service._hook, "recent_events", ()))[-10:]
        if raw_ev:
            lines.append("")
            lines.append("Последние сырые сигналы клавиш:")
            lines.extend(f"  {e}" for e in raw_ev)
        messagebox.showinfo("Диагностика TL-X1", "\n".join(lines))

    def _on_service_state(self, st: dict):
        def update():
            err = st.get("error") or ""
            if err:
                conn = f"✖ {err}"
            elif st["connected"]:
                conn = f"● TL-X1 подключён ({', '.join(st.get('devices') or [])})"
            else:
                conn = "◌ Перехват активен (ожидание TL-X1)"
            ev = f" | {st['last_event']}" if st.get("last_event") else ""
            self.status_lbl.configure(text=f"{conn} | режим: {st['mode_name']}{ev}")
            if not st.get("learning"):
                self._learning = False
                self.learn_btn.configure(text="Определить кнопку с пульта")
            if st.get("mode_id") != self._last_active_mode_id:
                self._last_active_mode_id = st.get("mode_id", "")
                self._refresh_modes_list()

        self._enqueue_ui(update)

    def _toggle_tray_intercept(self):
        def apply():
            nxt = not bool(self.var_intercept.get())
            self.var_intercept.set(nxt)
            self._apply_settings()

        self._enqueue_ui(apply)

    def _toggle_tray_autostart(self):
        def apply():
            nxt = not bool(self.var_autostart.get())
            self.var_autostart.set(nxt)
            self._apply_settings()

        self._enqueue_ui(apply)

    def _show_window(self):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    def _hide_to_background(self):
        if HAVE_TRAY and self.tray_icon is not None:
            self.root.withdraw()
        else:
            self.root.iconify()

    def _start_bg_event_listener(self):
        if not WI.IS_WINDOWS or (self._show_evt is None and self._stop_evt is None):
            return

        def worker():
            while self._bg_events_running:
                if self._show_evt is not None and WI.wait_named_event(self._show_evt, timeout_ms=250):
                    self._enqueue_ui(self._show_window)
                if self._stop_evt is not None and WI.wait_named_event(self._stop_evt, timeout_ms=250):
                    self._enqueue_ui(self._quit_all)
                    break

        self._bg_thread = threading.Thread(target=worker, daemon=True)
        self._bg_thread.start()

    def _start_tray(self):
        menu = pystray.Menu(
            pystray.MenuItem("Открыть Пульт TL-X1", lambda: self._enqueue_ui(self._show_window), default=True),
            pystray.MenuItem(
                "Перехват в фоне",
                lambda: self._toggle_tray_intercept(),
                checked=lambda _item: bool(self.cfg["settings"].get("intercept_enabled", True)),
            ),
            pystray.MenuItem(
                "Автозапуск с Windows",
                lambda: self._toggle_tray_autostart(),
                checked=lambda _item: bool(self.cfg["settings"].get("autostart", False)),
            ),
            pystray.MenuItem("Следующий режим", lambda: self.service.step_mode(1)),
            pystray.MenuItem("Выход (остановить фон)", lambda: self._enqueue_ui(self._quit_all)),
        )
        self.tray_icon = pystray.Icon("tl-x1-ring-remote", _make_tray_icon(), C.APP_NAME, menu)
        self.tray_icon.run_detached()

    def _on_close(self):
        self.service.cancel_learn()
        self._learning = False
        self._sync_settings_vars()
        self._save_guarded()
        if bool(self.cfg["settings"].get("minimize_to_tray", True)):
            self._hide_to_background()
        else:
            self._quit_all()

    def _quit_all(self):
        self._bg_events_running = False
        if self._poll_job is not None:
            try:
                self.root.after_cancel(self._poll_job)
            except Exception:
                pass
            self._poll_job = None
        self.service.stop()
        if self.tray_icon is not None:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        WI.close_handle(self._show_evt)
        WI.close_handle(self._stop_evt)
        self._show_evt = None
        self._stop_evt = None
        self.root.destroy()

    def run(self):
        self.root.mainloop()
