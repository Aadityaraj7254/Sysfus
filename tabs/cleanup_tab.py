import os
import shutil
import tempfile
import threading
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from utils import CommandRunner, format_bytes

# Common, generally-safe-to-remove preinstalled "bloatware" AppX packages.
# Users can also list ALL installed packages and pick manually.
COMMON_BLOATWARE = [
    "Microsoft.XboxApp",
    "Microsoft.XboxGamingOverlay",
    "Microsoft.Xbox.TCUI",
    "Microsoft.XboxGameOverlay",
    "Microsoft.XboxIdentityProvider",
    "Microsoft.XboxSpeechToTextOverlay",
    "Microsoft.GamingApp",
    "Microsoft.BingNews",
    "Microsoft.BingWeather",
    "Microsoft.BingFinance",
    "Microsoft.MicrosoftSolitaireCollection",
    "Microsoft.MixedReality.Portal",
    "Microsoft.Office.Sway",
    "Microsoft.People",
    "Microsoft.SkypeApp",
    "Microsoft.YourPhone",
    "Microsoft.ZuneMusic",
    "Microsoft.ZuneVideo",
    "Microsoft.GetHelp",
    "Microsoft.Getstarted",
    "Microsoft.Messaging",
    "Microsoft.Microsoft3DViewer",
    "Microsoft.MicrosoftOfficeHub",
    "Microsoft.WindowsFeedbackHub",
    "Microsoft.WindowsMaps",
    "Microsoft.WindowsSoundRecorder",
    "Microsoft.Wallet",
    "king.com.CandyCrushSaga",
    "king.com.CandyCrushSodaSaga",
    "SpotifyAB.SpotifyMusic",
]

TEMP_LOCATIONS = {
    "User Temp (%TEMP%)": lambda: tempfile.gettempdir(),
    "Windows Temp (C:\\Windows\\Temp)": lambda: r"C:\Windows\Temp",
    "Prefetch (C:\\Windows\\Prefetch)": lambda: r"C:\Windows\Prefetch",
    "Recent Items": lambda: os.path.join(os.path.expanduser("~"), "AppData", "Roaming",
                                          "Microsoft", "Windows", "Recent"),
    "Chrome Cache": lambda: os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                          "Google", "Chrome", "User Data", "Default", "Cache"),
    "Edge Cache": lambda: os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                        "Microsoft", "Edge", "User Data", "Default", "Cache"),
    "Brave Cache": lambda: os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                         "BraveSoftware", "Brave-Browser", "User Data", "Default", "Cache"),
    "Firefox Cache": lambda: os.path.join(os.path.expanduser("~"), "AppData", "Local",
                                           "Mozilla", "Firefox", "Profiles"),
}


def _folder_size(path):
    total = 0
    if not os.path.isdir(path):
        return 0
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                continue
    return total


class CleanupTab(ctk.CTkFrame):
    """Temp-file cleanup and bloatware (AppX package) removal."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self.temp_vars = {}
        self.bloat_vars = {}
        self._buttons = []
        self._build()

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
        # Sub-tabview for Temporary Files vs Bloatware
        sub_tabs = ctk.CTkTabview(
            self,
            fg_color=self.colors["bg_dark"],
            segmented_button_fg_color=self.colors["bg_card"],
            segmented_button_selected_color=self.colors["accent"],
            segmented_button_selected_hover_color=self.colors["accent_hover"],
            segmented_button_unselected_color=self.colors["bg_card"],
            segmented_button_unselected_hover_color=self.colors["bg_card_hover"],
            text_color=self.colors["text_primary"],
            corner_radius=10,
        )
        sub_tabs.pack(fill="both", expand=True)

        temp_frame = sub_tabs.add("Temporary Files")
        bloat_frame = sub_tabs.add("Bloatware Apps")

        self._build_temp_tab(temp_frame)
        self._build_bloat_tab(bloat_frame)

    # ---- Temp files ----
    def _build_temp_tab(self, frame):
        ctk.CTkLabel(frame, text="Scan common temp/cache locations, then delete the ones you check.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        list_card = ctk.CTkFrame(frame, fg_color=self.colors["bg_card"],
                                 corner_radius=10, border_width=1,
                                 border_color=self.colors["border"])
        list_card.pack(fill="both", expand=True, pady=(0, 10))

        self.temp_rows = {}
        for name in TEMP_LOCATIONS:
            row = ctk.CTkFrame(list_card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=3)
            var = tk.BooleanVar(value=True)
            self.temp_vars[name] = var
            ctk.CTkCheckBox(row, text=name, variable=var,
                            font=ctk.CTkFont(size=12),
                            text_color=self.colors["text_primary"],
                            fg_color=self.colors["accent"],
                            hover_color=self.colors["accent_hover"],
                            border_color=self.colors["border"],
                            checkmark_color="#ffffff",
                            corner_radius=4).pack(side="left")
            size_lbl = ctk.CTkLabel(row, text="(not scanned)",
                                    text_color=self.colors["text_muted"],
                                    font=ctk.CTkFont(size=11))
            size_lbl.pack(side="right")
            self.temp_rows[name] = size_lbl

        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 4))
        self._make_btn(btn_row, "Scan Sizes", command=self.scan_temp_sizes).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Empty Recycle Bin", command=self.empty_recycle_bin).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Delete Checked Locations",
                       command=self.delete_checked_temp, danger=True).pack(side="left")

    def scan_temp_sizes(self):
        """Run the folder size scan on a background thread to avoid freezing the GUI."""
        def _scan():
            try:
                for name, fn in TEMP_LOCATIONS.items():
                    try:
                        path = fn()
                        size = _folder_size(path)
                        label = self.temp_rows.get(name)
                        if label:
                            text = format_bytes(size) if size else "0 B / not found"
                            self.after(0, lambda l=label, t=text: l.configure(text=t))
                    except Exception:
                        pass
                self.log("[OK] Temp folder scan complete.")
            except Exception as e:
                self.log(f"[Cleanup ERROR] Scan temp sizes failed: {e}")

        threading.Thread(target=_scan, daemon=True).start()

    def delete_checked_temp(self):
        """Run the deletion on a background thread to avoid freezing the GUI."""
        try:
            selected = [name for name, var in self.temp_vars.items() if var.get()]
            if not selected:
                messagebox.showinfo("Nothing selected", "Check at least one location first.")
                return
            if not messagebox.askyesno("Confirm Delete",
                                        f"Permanently delete files in {len(selected)} location(s)? "
                                        f"This cannot be undone."):
                return

            for btn in self._buttons:
                try:
                    btn.configure(state="disabled")
                except Exception:
                    pass

            def _delete():
                try:
                    total_freed = 0
                    for name in selected:
                        try:
                            path = TEMP_LOCATIONS[name]()
                            if not os.path.isdir(path):
                                continue
                            freed = 0
                            removed, skipped = 0, 0
                            for entry in os.scandir(path):
                                try:
                                    size = _folder_size(entry.path) if entry.is_dir() else entry.stat().st_size
                                    if entry.is_dir():
                                        shutil.rmtree(entry.path, ignore_errors=False)
                                    else:
                                        os.remove(entry.path)
                                    freed += size
                                    removed += 1
                                except Exception:
                                    skipped += 1
                            total_freed += freed
                            self.log(f"[{name}] removed {removed} item(s), skipped {skipped} in-use item(s), "
                                      f"freed {format_bytes(freed)}")
                        except Exception as ex:
                            self.log(f"[Cleanup WARNING] Could not fully clear {name}: {ex}")
                    self.log(f"[DONE] Total space freed: {format_bytes(total_freed)}")
                except Exception as e:
                    self.log(f"[Cleanup ERROR] Deletion worker failed: {e}")
                finally:
                    for btn in self._buttons:
                        try:
                            btn.configure(state="normal")
                        except Exception:
                            pass
                    self.scan_temp_sizes()

            threading.Thread(target=_delete, daemon=True).start()
        except Exception as e:
            self.log(f"[Cleanup ERROR] Delete action failed: {e}")

    def empty_recycle_bin(self):
        try:
            if not messagebox.askyesno("Empty Recycle Bin", "Permanently empty the Recycle Bin?"):
                return
            cmd = "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"
            self.runner.run(cmd, use_powershell=True,
                            shell_title="Emptying Recycle Bin",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Cleanup ERROR] Empty recycle bin failed: {e}")

    # ---- Bloatware ----
    def _build_bloat_tab(self, frame):
        ctk.CTkLabel(frame, text="Uncheck anything you actually use, then remove the rest. "
                                   "Removal is per-user and reversible via Microsoft Store reinstall.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        scroll_frame = ctk.CTkScrollableFrame(frame,
                                               fg_color=self.colors["bg_card"],
                                               corner_radius=10,
                                               border_width=1,
                                               border_color=self.colors["border"],
                                               scrollbar_button_color=self.colors["border"],
                                               scrollbar_button_hover_color=self.colors["text_muted"])
        scroll_frame.pack(fill="both", expand=True, pady=(0, 10))

        cols = 2
        for i, pkg in enumerate(COMMON_BLOATWARE):
            var = tk.BooleanVar(value=True)
            self.bloat_vars[pkg] = var
            cb = ctk.CTkCheckBox(scroll_frame, text=pkg, variable=var,
                                 font=ctk.CTkFont(size=12),
                                 text_color=self.colors["text_primary"],
                                 fg_color=self.colors["accent"],
                                 hover_color=self.colors["accent_hover"],
                                 border_color=self.colors["border"],
                                 checkmark_color="#ffffff",
                                 corner_radius=4)
            cb.grid(row=i // cols, column=i % cols, sticky="w", padx=10, pady=3)

        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 4))
        self._make_btn(btn_row, "List ALL Installed Apps",
                       command=self.list_all_apps).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Select All",
                       command=lambda: self._set_all(True)).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Select None",
                       command=lambda: self._set_all(False)).pack(side="left", padx=(0, 8))
        self._make_btn(btn_row, "Remove Checked Apps",
                       command=self.remove_checked_bloat, danger=True).pack(side="left")

    def _set_all(self, value):
        try:
            for var in self.bloat_vars.values():
                var.set(value)
        except Exception:
            pass

    def list_all_apps(self):
        try:
            cmd = "Get-AppxPackage | Select-Object Name | Sort-Object Name | Out-String -Width 200"
            self.runner.run(cmd, use_powershell=True,
                            shell_title="Listing all installed AppX packages",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Cleanup ERROR] List all apps failed: {e}")

    def remove_checked_bloat(self):
        try:
            selected = [pkg for pkg, var in self.bloat_vars.items() if var.get()]
            if not selected:
                messagebox.showinfo("Nothing selected", "Check at least one app first.")
                return
            if not messagebox.askyesno("Confirm Removal",
                                        f"Remove {len(selected)} app(s) for the current user? Continue?"):
                return
            pkg_list = ",".join(f"'{p}'" for p in selected)
            cmd = (f"$pkgs = @({pkg_list}); foreach ($p in $pkgs) {{ "
                   f"Get-AppxPackage -Name $p | Remove-AppxPackage -ErrorAction SilentlyContinue; "
                   f"Write-Output \"Processed $p\" }}")
            self.runner.run(cmd, use_powershell=True,
                            shell_title=f"Removing {len(selected)} app(s)",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Cleanup ERROR] Remove checked bloat failed: {e}")

