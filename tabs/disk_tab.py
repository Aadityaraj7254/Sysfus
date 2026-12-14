import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox

from utils import CommandRunner, format_bytes

try:
    import psutil
except ImportError:
    psutil = None


class DiskTab(ctk.CTkFrame):
    """Disk/filesystem health: partition usage, System File Checker, DISM repair."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._build()
        self.refresh_usage()

    def _make_card(self, parent, title):
        card = ctk.CTkFrame(parent, fg_color=self.colors["bg_card"],
                            corner_radius=12, border_width=1,
                            border_color=self.colors["border"])
        card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(card, text=title,
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=self.colors["text_primary"]).pack(
            anchor="w", padx=18, pady=(14, 6))
        return card

    def _make_btn(self, parent, text, command, danger=False, **kw):
        fg = self.colors["danger"] if danger else self.colors["accent"]
        hover = self.colors["danger_hover"] if danger else self.colors["accent_hover"]
        if "width" not in kw:
            kw["width"] = max(140, len(text) * 8 + 24)
        btn = ctk.CTkButton(parent, text=text, command=command,
                            fg_color=fg, hover_color=hover,
                            font=ctk.CTkFont(size=12),
                            corner_radius=8, height=36, **kw)
        self._buttons.append(btn)
        return btn

    def _build(self):
        ctk.CTkLabel(self, text="Check disk space usage and repair corrupted Windows system files.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        # --- Usage section ---
        usage_card = self._make_card(self, "Disk Usage")

        # Style the Treeview for dark theme
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("DiskDark.Treeview",
                        background=self.colors["bg_dark"],
                        foreground=self.colors["text_primary"],
                        fieldbackground=self.colors["bg_dark"],
                        font=("Segoe UI", 10),
                        rowheight=26,
                        borderwidth=0)
        style.configure("DiskDark.Treeview.Heading",
                        background=self.colors["bg_card"],
                        foreground=self.colors["text_secondary"],
                        font=("Segoe UI", 10, "bold"),
                        borderwidth=0,
                        relief="flat")
        style.map("DiskDark.Treeview",
                  background=[("selected", self.colors["accent"])],
                  foreground=[("selected", "#ffffff")])
        style.map("DiskDark.Treeview.Heading",
                  background=[("active", self.colors["bg_card_hover"])])

        tree_frame = ctk.CTkFrame(usage_card, fg_color=self.colors["bg_dark"],
                                  corner_radius=8)
        tree_frame.pack(fill="x", padx=16, pady=(4, 4))

        columns = ("drive", "fs", "total", "used", "free", "pct")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                 height=6, style="DiskDark.Treeview")
        headers = [("drive", "Drive", 70), ("fs", "File System", 90), ("total", "Total", 100),
                   ("used", "Used", 100), ("free", "Free", 100), ("pct", "Used %", 80)]
        for col, label, width in headers:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="x", padx=2, pady=2)

        usage_btn_row = ctk.CTkFrame(usage_card, fg_color="transparent")
        usage_btn_row.pack(fill="x", padx=16, pady=(4, 14))
        self._make_btn(usage_btn_row, "Refresh", command=self.refresh_usage,
                       width=80).pack(anchor="e", side="right")

        # --- Repair section ---
        repair_card = self._make_card(self, "Repair Windows System Files")
        ctk.CTkLabel(repair_card,
                     text="SFC scans and replaces corrupted protected system files. DISM repairs the "
                          "underlying Windows component store (run DISM first if SFC reports errors "
                          "it can't fix).",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12),
                     wraplength=860).pack(anchor="w", padx=16)
        repair_row = ctk.CTkFrame(repair_card, fg_color="transparent")
        repair_row.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(repair_row, "Run System File Checker (sfc /scannow)",
                       command=self.run_sfc).pack(side="left", padx=(0, 8))
        self._make_btn(repair_row, "Run DISM Repair (RestoreHealth)",
                       command=self.run_dism).pack(side="left")

        # --- Filesystem check section ---
        chk_card = self._make_card(self, "Filesystem Error Check")
        chk_row = ctk.CTkFrame(chk_card, fg_color="transparent")
        chk_row.pack(fill="x", padx=16, pady=(4, 14))
        ctk.CTkLabel(chk_row, text="Drive:",
                     text_color=self.colors["text_primary"],
                     font=ctk.CTkFont(size=12)).pack(side="left")
        self.drive_var = tk.StringVar()
        self.drive_combo = ctk.CTkComboBox(chk_row, variable=self.drive_var,
                                           width=80, state="readonly",
                                           fg_color=self.colors["bg_dark"],
                                           border_color=self.colors["border"],
                                           button_color=self.colors["accent"],
                                           dropdown_fg_color=self.colors["bg_card"],
                                           font=ctk.CTkFont(size=12))
        self.drive_combo.pack(side="left", padx=(8, 12))
        self._make_btn(chk_row, "Check Drive for Errors (chkdsk /scan)",
                       command=self.chkdsk_scan).pack(side="left")

    def refresh_usage(self):
        try:
            for item in self.tree.get_children():
                try:
                    self.tree.delete(item)
                except Exception:
                    pass
            self.drives_found = []
            if not psutil:
                return
            for part in psutil.disk_partitions(all=False):
                if "cdrom" in part.opts:
                    continue
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                except (PermissionError, FileNotFoundError, Exception):
                    continue
                drive_label = part.device.rstrip("\\")
                self.drives_found.append(drive_label)
                self.tree.insert("", "end", values=(
                    drive_label, part.fstype,
                    format_bytes(usage.total), format_bytes(usage.used),
                    format_bytes(usage.free), f"{usage.percent}%"
                ))
            self.drive_combo.configure(values=self.drives_found or ["C:"])
            if self.drives_found:
                self.drive_var.set(self.drives_found[0])
        except Exception as e:
            self.log(f"[Disk ERROR] Refresh usage failed: {e}")

    def run_sfc(self):
        try:
            if not messagebox.askyesno("Run SFC", "This scans all protected system files (may take "
                                                    "10-20 minutes). Continue?"):
                return
            self.runner.run("sfc /scannow",
                            shell_title="Running System File Checker",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Disk ERROR] Run SFC failed: {e}")

    def run_dism(self):
        try:
            if not messagebox.askyesno("Run DISM", "This repairs the Windows component store using "
                                                     "Windows Update as a source (needs internet, may "
                                                     "take a while). Continue?"):
                return
            self.runner.run("DISM /Online /Cleanup-Image /RestoreHealth",
                             shell_title="Running DISM RestoreHealth",
                             buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Disk ERROR] Run DISM failed: {e}")

    def chkdsk_scan(self):
        try:
            drive = self.drive_var.get() or "C:"
            self.runner.run(f"chkdsk {drive} /scan",
                            shell_title=f"Checking {drive} for filesystem errors",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Disk ERROR] Chkdsk scan failed: {e}")
