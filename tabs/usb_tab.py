import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox, simpledialog

from utils import CommandRunner, format_bytes

try:
    import psutil
except ImportError:
    psutil = None


class UsbTab(ctk.CTkFrame):
    """Repair pendrives / external hard drives: scan, fix errors, format."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._content = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["text_muted"])
        self._content.pack(fill="both", expand=True)
        self._build()
        self.refresh_drives(silent=True)  # silent=True avoids log spam on startup

    def _make_card(self, parent, title):
        if parent is self:
            parent = self._content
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
        ctk.CTkLabel(self._content,
                     text="Detect and repair USB pendrives and external hard drives (unreadable, "
                          "corrupted, or 'needs to be formatted' errors).",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        # --- Drive list section ---
        list_card = self._make_card(self, "Removable / External Drives Detected")

        # Style the Treeview for dark theme
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("UsbDark.Treeview",
                        background=self.colors["bg_dark"],
                        foreground=self.colors["text_primary"],
                        fieldbackground=self.colors["bg_dark"],
                        font=("Segoe UI", 10),
                        rowheight=26,
                        borderwidth=0)
        style.configure("UsbDark.Treeview.Heading",
                        background=self.colors["bg_card"],
                        foreground=self.colors["text_secondary"],
                        font=("Segoe UI", 10, "bold"),
                        borderwidth=0,
                        relief="flat")
        style.map("UsbDark.Treeview",
                  background=[("selected", self.colors["accent"])],
                  foreground=[("selected", "#ffffff")])
        style.map("UsbDark.Treeview.Heading",
                  background=[("active", self.colors["bg_card_hover"])])

        tree_frame = ctk.CTkFrame(list_card, fg_color=self.colors["bg_dark"],
                                  corner_radius=8)
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(4, 4))

        columns = ("drive", "fs", "size", "free")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                 height=5, style="UsbDark.Treeview")
        for col, label, width in (("drive", "Drive", 70), ("fs", "File System", 100),
                                   ("size", "Size", 100), ("free", "Free", 100)):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, side="left", padx=2, pady=2)
        vs = ttk.Scrollbar(tree_frame, command=self.tree.yview)
        vs.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vs.set)

        refresh_row = ctk.CTkFrame(list_card, fg_color="transparent")
        refresh_row.pack(fill="x", padx=16, pady=(4, 14))
        self._make_btn(refresh_row, "Refresh Drive List",
                       command=lambda: self.refresh_drives(silent=False),
                       width=160).pack(side="right")

        # --- Repair section ---
        repair_card = self._make_card(self, "Repair Selected Drive")
        ctk.CTkLabel(repair_card,
                     text="Select a drive above first. 'Scan' is read-only and safe. 'Repair' fixes "
                          "filesystem errors and bad sectors (safe for most corruption/unreadable "
                          "drive issues, and does not erase files).",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12),
                     wraplength=860).pack(anchor="w", padx=16)
        repair_row = ctk.CTkFrame(repair_card, fg_color="transparent")
        repair_row.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(repair_row, "Scan Selected Drive",
                       command=self.scan_drive).pack(side="left", padx=(0, 8))
        self._make_btn(repair_row, "Repair Selected Drive",
                       command=self.repair_drive, danger=True).pack(side="left")

        recovery_card = self._make_card(self, "USB / External Drive Recovery")
        ctk.CTkLabel(recovery_card,
                 text="Use these actions when Windows reports that the drive is offline, read-only, or needs a deeper volume scan.",
                 text_color=self.colors["text_secondary"], font=ctk.CTkFont(size=12),
                 wraplength=860).pack(anchor="w", padx=16)
        recovery_row = ctk.CTkFrame(recovery_card, fg_color="transparent")
        recovery_row.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(recovery_row, "Repair Volume (Scan)",
                   command=self.repair_volume).pack(side="left", padx=(0, 8))
        self._make_btn(recovery_row, "Clear Read-only Attribute",
                   command=self.clear_readonly).pack(side="left", padx=(0, 8))
        self._make_btn(recovery_row, "Rescan USB Hardware",
                   command=self.rescan_hardware).pack(side="left")

        # --- Format section ---
        fmt_card = self._make_card(self, "Format Selected Drive (last resort)")
        ctk.CTkLabel(fmt_card,
                     text="⚠ This permanently erases ALL data on the selected drive. Only use this if "
                          "repair fails and the drive is otherwise unusable.",
                     text_color=self.colors["danger"],
                     font=ctk.CTkFont(size=12, weight="bold"),
                     wraplength=860).pack(anchor="w", padx=16)
        fmt_row = ctk.CTkFrame(fmt_card, fg_color="transparent")
        fmt_row.pack(fill="x", padx=16, pady=(8, 14))
        ctk.CTkLabel(fmt_row, text="File system:",
                     text_color=self.colors["text_primary"],
                     font=ctk.CTkFont(size=12)).pack(side="left")
        self.fs_var = tk.StringVar(value="NTFS")
        ctk.CTkComboBox(fmt_row, variable=self.fs_var,
                        values=["NTFS", "exFAT", "FAT32"],
                        width=100, state="readonly",
                        fg_color=self.colors["bg_dark"],
                        border_color=self.colors["border"],
                        button_color=self.colors["accent"],
                        dropdown_fg_color=self.colors["bg_card"],
                        font=ctk.CTkFont(size=12)).pack(side="left", padx=(8, 12))
        self._make_btn(fmt_row, "Format Drive",
                       command=self.format_drive, danger=True).pack(side="left")

    def refresh_drives(self, silent=False):
        try:
            if not silent:
                self.log("[USB / External] Refreshing removable and external drives...")
            for item in self.tree.get_children():
                try:
                    self.tree.delete(item)
                except Exception:
                    pass
            if not psutil:
                return
            for part in psutil.disk_partitions(all=True):
                try:
                    opts = part.opts.lower()
                    is_removable = "removable" in opts or part.mountpoint.startswith("A:") or part.mountpoint.startswith("B:")
                    try:
                        usage = psutil.disk_usage(part.mountpoint)
                    except (PermissionError, FileNotFoundError, OSError, Exception):
                        usage = None
                    drive_label = part.device.rstrip("\\")
                    if is_removable or (usage is None and part.fstype):
                        self.tree.insert("", "end", values=(
                            drive_label, part.fstype or "UNKNOWN / UNREADABLE",
                            format_bytes(usage.total) if usage else "?",
                            format_bytes(usage.free) if usage else "?"
                        ))
                except Exception:
                    continue
            if not silent:
                self.log("[OK] Removable drive scan complete.")
        except Exception as e:
            self.log(f"[USB ERROR] Refresh drives failed: {e}")

    def _selected_drive(self):
        try:
            sel = self.tree.selection()
            if not sel:
                messagebox.showinfo("No selection", "Select a drive from the list first.")
                return None
            return self.tree.item(sel[0], "values")[0]
        except Exception:
            return None

    def scan_drive(self):
        try:
            drive = self._selected_drive()
            if not drive:
                return
            self.log(f"[USB / External] Starting read-only scan of {drive}.")
            self.runner.run(f"chkdsk {drive}",
                            shell_title=f"Scanning {drive}",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Scan drive failed: {e}")

    def repair_drive(self):
        try:
            drive = self._selected_drive()
            if not drive:
                return
            if not messagebox.askyesno("Confirm Repair",
                                        f"Run 'chkdsk {drive} /f /r /x' to repair {drive}? This fixes "
                                        f"errors without erasing files. Continue?"):
                return
            self.log(f"[USB / External] Starting filesystem repair of {drive}.")
            self.runner.run(f"echo Y| chkdsk {drive} /f /r /x",
                            shell_title=f"Repairing {drive}",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Repair drive failed: {e}")

    def repair_volume(self):
        try:
            drive = self._selected_drive()
            if not drive:
                return
            letter = drive.rstrip(":\\")
            self.log(f"[USB / External] Starting volume scan of {drive}.")
            self.runner.run(f"Repair-Volume -DriveLetter {letter} -Scan",
                            use_powershell=True,
                            shell_title=f"Scanning and repairing volume {drive}",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Repair volume failed: {e}")

    def clear_readonly(self):
        try:
            drive = self._selected_drive()
            if not drive:
                return
            if not messagebox.askyesno("Clear read-only",
                                       f"Clear the read-only attribute on files in {drive}?"):
                return
            self.log(f"[USB / External] Clearing read-only attributes on {drive}.")
            self.runner.run(f"attrib -R {drive}\\* /S /D",
                            shell_title=f"Clearing read-only attributes on {drive}",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Clear read-only failed: {e}")

    def rescan_hardware(self):
        try:
            self.log("[USB / External] Rescanning USB hardware.")
            self.runner.run("pnputil /scan-devices",
                            shell_title="Rescanning USB hardware",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Rescan hardware failed: {e}")

    def format_drive(self):
        try:
            drive = self._selected_drive()
            if not drive:
                return
            confirm_text = drive.strip(":")
            answer = simpledialog.askstring(
                "FINAL CONFIRMATION",
                f"Type the drive letter '{confirm_text}' to confirm you want to ERASE ALL DATA on {drive}:"
            )
            if answer is None or answer.strip().upper() != confirm_text.upper():
                self.log("[CANCELLED] Format cancelled - confirmation text did not match.")
                return
            self.log(f"[USB / External] Starting format of {drive}.")
            self.runner.run(f"format {drive} /FS:NTFS /Q /Y",
                            shell_title=f"Formatting {drive}",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[USB ERROR] Format drive failed: {e}")
            return
        fs = self.fs_var.get()
        self.runner.run(f'echo Y| format {drive} /FS:{fs} /Q',
                        shell_title=f"Formatting {drive} as {fs}",
                        buttons_to_disable=self._buttons)
