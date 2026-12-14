"""
 Sysfus Toolkit
A Windows system maintenance GUI: storage/SSD health, RAM diagnostics,
disk repair, bloatware & temp-file cleanup, USB/external drive repair,
and network troubleshooting.

Run on Windows with:  python main.py
(Right-click -> Run as administrator, or use the "Restart as Admin"
button inside the app - most repair actions need elevation.)

Requires: Python 3.9+, psutil, customtkinter
"""

import queue
import customtkinter as ctk

from utils import is_admin, relaunch_as_admin, IS_WINDOWS

from tabs.storage_tab import StorageTab
from tabs.ram_tab import RamTab
from tabs.cleanup_tab import CleanupTab
from tabs.usb_tab import UsbTab
from tabs.network_tab import NetworkTab
from tabs.updater_tab import UpdaterTab
from tabs.systeminfo_tab import SystemInfoTab
from tabs.malware_digitalidprotection_tab import MalwareDigitalIDProtectionTab
from tabs.battery_tab import BatteryTab


# ── Theme colours ──────────────────────────────────────────────────────
COLORS = {
    "bg_dark":       "#080c14",
    "bg_card":       "#111827",
    "bg_card_hover": "#1a2540",
    "accent":        "#3b82f6",
    "accent_hover":  "#2563eb",
    "accent_muted":  "#1e3a5f",
    "danger":        "#ef4444",
    "danger_hover":  "#dc2626",
    "success":       "#22c55e",
    "warning":       "#f59e0b",
    "text_primary":  "#e2e8f0",
    "text_secondary":"#94a3b8",
    "text_muted":    "#64748b",
    "border":        "#1e293b",
    "border_hover":  "#334155",
    "console_bg":    "#0a0e18",
    "console_fg":    "#c9d1d9",
    "header_bg":     "#0f1629",
}


class SysFixApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Sysfus Toolkit")
        self.geometry("1100x780")
        self.minsize(920, 640)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color=COLORS["bg_dark"])

        self._log_queue = queue.Queue()

        self._build_header()
        self._build_notebook()
        self._build_console()
        self._bind_global_mousewheel()

        if not IS_WINDOWS:
            self._log("[WARNING] This tool is designed for Windows. Most "
                       "actions (chkdsk, DISM, netsh, wmic, PowerShell "
                       "cmdlets) will not work on this OS.")

        self.after(100, self._drain_log_queue)

    # ---------- UI scaffolding -------------------------------------------------
    def _build_header(self):
        bar = ctk.CTkFrame(self, fg_color=COLORS["header_bg"],
                           corner_radius=0, height=60)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        # Inner container with padding
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=0)

        # Logo / title area
        title_frame = ctk.CTkFrame(inner, fg_color="transparent")
        title_frame.pack(side="left", pady=10)

        # App icon
        ctk.CTkLabel(title_frame, text="⚡",
                     font=ctk.CTkFont(size=22),
                     text_color=COLORS["accent"]).pack(side="left", padx=(0, 6))

        ctk.CTkLabel(title_frame, text="Sysfus",
                     font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
                     text_color=COLORS["accent"]).pack(side="left")
        ctk.CTkLabel(title_frame, text="Toolkit",
                     font=ctk.CTkFont(family="Segoe UI", size=22),
                     text_color=COLORS["text_primary"]).pack(side="left", padx=(5, 0))

        # Version badge
        ctk.CTkLabel(inner, text="v1.0",
                     font=ctk.CTkFont(size=10),
                     text_color=COLORS["text_muted"],
                     fg_color=COLORS["accent_muted"],
                     corner_radius=6,
                     width=42, height=22).pack(side="left", padx=(12, 0), pady=10)

        # Right side - admin status + button
        right_frame = ctk.CTkFrame(inner, fg_color="transparent")
        right_frame.pack(side="right", pady=10)

        if is_admin():
            status_frame = ctk.CTkFrame(right_frame, fg_color="#166534",
                                        corner_radius=8)
            status_frame.pack(side="right")
            ctk.CTkLabel(status_frame, text="✓  Administrator",
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color="#4ade80").pack(padx=12, pady=5)
        else:
            status_frame = ctk.CTkFrame(right_frame, fg_color="#78350f",
                                        corner_radius=8)
            status_frame.pack(side="right", padx=(8, 0))
            ctk.CTkLabel(status_frame, text="⚠  Not Admin",
                         font=ctk.CTkFont(size=12),
                         text_color="#fbbf24").pack(padx=10, pady=5)

            ctk.CTkButton(right_frame, text="🔒  Restart as Admin",
                          command=self._elevate,
                          fg_color=COLORS["accent"],
                          hover_color=COLORS["accent_hover"],
                          font=ctk.CTkFont(size=12, weight="bold"),
                          corner_radius=8,
                          height=34, width=160).pack(side="right")

        # Accent gradient line below header
        accent_line = ctk.CTkFrame(self, fg_color=COLORS["accent"],
                                   height=2, corner_radius=0)
        accent_line.pack(fill="x")

    def _elevate(self):
        try:
            relaunch_as_admin()
        except Exception as e:
            self._log(f"[ERROR] {e}")

    def _build_notebook(self):
        self.tabview = ctk.CTkTabview(
            self,
            fg_color=COLORS["bg_dark"],
            segmented_button_fg_color=COLORS["header_bg"],
            segmented_button_selected_color=COLORS["accent"],
            segmented_button_selected_hover_color=COLORS["accent_hover"],
            segmented_button_unselected_color=COLORS["header_bg"],
            segmented_button_unselected_hover_color=COLORS["bg_card_hover"],
            text_color=COLORS["text_primary"],
            corner_radius=12,
        )
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(8, 4))

        tab_defs = [
            ("System Info", SystemInfoTab),
            ("Battery", BatteryTab),
            ("Malware & Digital ID", MalwareDigitalIDProtectionTab),
            ("Disk & Storage", StorageTab),
            ("RAM", RamTab),
            ("Cleanup", CleanupTab),
            ("USB / External", UsbTab),
            ("Network", NetworkTab),
            ("Software Updater", UpdaterTab),
        ]

        self.tabs = []
        for title, TabClass in tab_defs:
            tab_frame = self.tabview.add(title)
            tab = TabClass(tab_frame, log=self._log, colors=COLORS)
            tab.pack(fill="both", expand=True)
            self.tabs.append(tab)

    def _build_console(self):
        # Console container
        console_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_card"],
                                     corner_radius=12, border_width=1,
                                     border_color=COLORS["border"])
        console_frame.pack(fill="x", expand=False, padx=16, pady=(4, 14))

        # Console header
        header = ctk.CTkFrame(console_frame, fg_color="transparent", height=38)
        header.pack(fill="x", padx=14, pady=(8, 0))
        header.pack_propagate(False)

        # Status dot + title
        ctk.CTkLabel(header, text="●",
                     font=ctk.CTkFont(size=10),
                     text_color=COLORS["success"]).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(header, text="Activity Log",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left")

        ctk.CTkButton(header, text="Clear", width=64, height=28,
                      fg_color=COLORS["border"],
                      hover_color=COLORS["bg_card_hover"],
                      text_color=COLORS["text_secondary"],
                      font=ctk.CTkFont(size=11),
                      corner_radius=6,
                      command=self._clear_log).pack(side="right")

        # Stop button - kills any running command
        self.stop_btn = ctk.CTkButton(
            header, text="■  Stop", width=74, height=28,
            fg_color=COLORS["danger"],
            hover_color=COLORS["danger_hover"],
            text_color="#ffffff",
            font=ctk.CTkFont(size=11, weight="bold"),
            corner_radius=6,
            command=self._stop_running)
        self.stop_btn.pack(side="right", padx=(0, 8))

        # Console text area
        log_body = ctk.CTkFrame(console_frame, fg_color="transparent",
                                height=160)
        log_body.pack(fill="x", expand=False, padx=14, pady=(6, 12))
        log_body.pack_propagate(False)
        self.console = ctk.CTkTextbox(
            log_body,
            fg_color=COLORS["console_bg"],
            text_color=COLORS["console_fg"],
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=8,
            border_width=1,
            border_color=COLORS["border"],
            wrap="word"
        )
        self.console.pack(side="left", fill="both", expand=True)
        log_scrollbar = ctk.CTkScrollbar(log_body, command=self.console.yview,
                                         width=10,
                                         button_color=COLORS["border"],
                                         button_hover_color=COLORS["text_muted"])
        log_scrollbar.pack(side="right", fill="y", padx=(4, 0))
        self.console.configure(yscrollcommand=log_scrollbar.set)
        self.console.configure(state="disabled")

    # ---------- logging ----------------------------------------------------
    def _log(self, message: str):
        """Thread-safe: any background thread may call this."""
        self._log_queue.put(message)

    def _drain_log_queue(self):
        msgs = []
        try:
            while True:
                msgs.append(self._log_queue.get_nowait())
        except queue.Empty:
            pass

        if msgs:
            try:
                self.console.configure(state="normal")
                self.console.insert("end", "\n".join(msgs) + "\n")
                self.console.see("end")
                self.console.configure(state="disabled")
            except Exception:
                pass

        try:
            self.after(100, self._drain_log_queue)
        except Exception:
            pass

    def _clear_log(self):
        try:
            self.console.configure(state="normal")
            self.console.delete("1.0", "end")
            self.console.configure(state="disabled")
        except Exception:
            pass

    def _stop_running(self):
        """Stop any running command across all tabs."""
        try:
            stopped = False
            for tab in self.tabs:
                if hasattr(tab, "runner") and tab.runner.is_running:
                    tab.runner.stop()
                    stopped = True
            if not stopped:
                self._log("[INFO] No running task to stop.")
        except Exception as e:
            self._log(f"[ERROR] Could not stop task: {e}")

    # ---------- Global mousewheel scrolling ---------------------------------
    def _bind_global_mousewheel(self):
        """Fix: CTkScrollableFrame children swallow mousewheel events.

        Binds a single <MouseWheel> handler on the root window that walks
        the widget tree upward from the widget under the cursor until it
        finds a CTkScrollableFrame, then scrolls its internal canvas.
        """
        def _on_mousewheel(event):
            try:
                widget = event.widget
                while widget:
                    if isinstance(widget, ctk.CTkScrollableFrame):
                        try:
                            canvas = widget._parent_canvas
                            units = int(-3 * (event.delta / 120))
                            canvas.yview_scroll(units if units != 0 else (-3 if event.delta > 0 else 3), "units")
                        except Exception:
                            pass
                        return "break"
                    widget = getattr(widget, 'master', None)
            except Exception:
                pass

        try:
            self.bind_all("<MouseWheel>", _on_mousewheel)
        except Exception:
            pass


if __name__ == "__main__":
    app = SysFixApp()
    app.mainloop()
