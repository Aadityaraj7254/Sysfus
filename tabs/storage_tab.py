import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox

from utils import CommandRunner, format_bytes

try:
    import psutil
except ImportError:
    psutil = None


class StorageTab(ctk.CTkFrame):
    """Physical drive / SSD health: SMART status, TRIM, chkdsk scan & fix."""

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
        ctk.CTkLabel(self._content, text="Check the physical health of your drives (SSD/HDD) and fix common issues.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        usage_card = self._make_card(self, "Disk Space")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("StorageDark.Treeview", background=self.colors["bg_dark"], foreground=self.colors["text_primary"], fieldbackground=self.colors["bg_dark"], font=("Segoe UI", 10), rowheight=26, borderwidth=0)
        style.configure("StorageDark.Treeview.Heading", background=self.colors["bg_card"], foreground=self.colors["text_secondary"], font=("Segoe UI", 10, "bold"), borderwidth=0, relief="flat")
        style.map("StorageDark.Treeview", background=[("selected", self.colors["accent"])], foreground=[("selected", "#ffffff")])
        tree_frame = ctk.CTkFrame(usage_card, fg_color=self.colors["bg_dark"], corner_radius=8)
        tree_frame.pack(fill="x", padx=16, pady=(4, 4))
        columns = ("drive", "fs", "total", "used", "remaining", "pct")
        self.usage_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=5, style="StorageDark.Treeview")
        for col, label, width in (("drive", "Drive", 70), ("fs", "File System", 90), ("total", "Total", 105), ("used", "Used", 105), ("remaining", "Remaining", 105), ("pct", "Used %", 75)):
            self.usage_tree.heading(col, text=label)
            self.usage_tree.column(col, width=width, anchor="w")
        self.usage_tree.pack(fill="x", padx=2, pady=2)
        usage_row = ctk.CTkFrame(usage_card, fg_color="transparent")
        usage_row.pack(fill="x", padx=16, pady=(4, 14))
        self._make_btn(usage_row, "Refresh Space", command=self.refresh_usage, width=110).pack(side="right")
        tools_card = self._make_card(self, "Windows Disk Tools")
        tools_row = ctk.CTkFrame(tools_card, fg_color="transparent")
        tools_row.pack(fill="x", padx=16, pady=(4, 14))
        self._make_btn(tools_row, "Disk Defragmentation", command=self.open_defrag, width=170).pack(side="left", padx=(0, 8))
        self._make_btn(tools_row, "Disk Cleanup", command=self.open_cleanup, width=130).pack(side="left")

        repair_card = self._make_card(self, "Repair Windows System Files")
        ctk.CTkLabel(repair_card,
                 text="Run SFC to repair protected system files, or DISM to repair the Windows component store.",
                 text_color=self.colors["text_secondary"], font=ctk.CTkFont(size=12),
                 wraplength=860).pack(anchor="w", padx=16)
        repair_row = ctk.CTkFrame(repair_card, fg_color="transparent")
        repair_row.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(repair_row, "Run SFC /scannow", command=self.run_sfc).pack(side="left", padx=(0, 8))
        self._make_btn(repair_row, "Run DISM RestoreHealth", command=self.run_dism).pack(side="left")

        # --- Health check section ---
        health_card = self._make_card(self, "Drive Health")
        row = ctk.CTkFrame(health_card, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(4, 14))
        self._make_btn(row, "Check SMART / Health Status",
                       command=self.check_smart).pack(side="left", padx=(0, 8))
        self._make_btn(row, "List Drives (model, size, type)",
                       command=self.list_drives).pack(side="left")

        details_card = self._make_card(self, "SSD Details & Speed Test")
        ctk.CTkLabel(details_card,
                     text="Shows controller, bus, firmware, health counters, and a Windows read-speed test. "
                         "The speed test reads the selected drive and may take a moment.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12), wraplength=860).pack(
                        anchor="w", padx=16)
        details_row = ctk.CTkFrame(details_card, fg_color="transparent")
        details_row.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(details_row, "Full SSD Details",
                       command=self.full_drive_details).pack(side="left", padx=(0, 8))
        self._make_btn(details_row, "Run SSD Read-Speed Test",
                       command=self.ssd_speed_test).pack(side="left")

        # --- TRIM section ---
        trim_card = self._make_card(self, "SSD TRIM")
        ctk.CTkLabel(trim_card,
                     text="TRIM keeps SSDs fast by letting the drive reclaim unused blocks. "
                          "It should normally be enabled.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12),
                     wraplength=860).pack(anchor="w", padx=16)
        row2 = ctk.CTkFrame(trim_card, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=(8, 14))
        self._make_btn(row2, "Check TRIM Status",
                       command=self.check_trim).pack(side="left", padx=(0, 8))
        self._make_btn(row2, "Enable TRIM",
                       command=self.enable_trim).pack(side="left")

        # --- Scan / fix section ---
        scan_card = self._make_card(self, "Scan & Fix Drive Errors (chkdsk)")
        drive_row = ctk.CTkFrame(scan_card, fg_color="transparent")
        drive_row.pack(fill="x", padx=16, pady=(4, 0))
        ctk.CTkLabel(drive_row, text="Drive:",
                     text_color=self.colors["text_primary"],
                     font=ctk.CTkFont(size=12)).pack(side="left")
        self.drive_var = tk.StringVar()
        self.drive_combo = ctk.CTkComboBox(drive_row, variable=self.drive_var,
                                           width=80, state="readonly",
                                           fg_color=self.colors["bg_dark"],
                                           border_color=self.colors["border"],
                                           button_color=self.colors["accent"],
                                           dropdown_fg_color=self.colors["bg_card"],
                                           font=ctk.CTkFont(size=12))
        self.drive_combo.pack(side="left", padx=(8, 12))
        self._populate_drives()
        self._make_btn(drive_row, "Refresh", command=self._populate_drives,
                       width=80).pack(side="left")

        action_row = ctk.CTkFrame(scan_card, fg_color="transparent")
        action_row.pack(fill="x", padx=16, pady=(8, 4))
        self._make_btn(action_row, "Scan Only (read-only, safe)",
                       command=self.scan_only).pack(side="left", padx=(0, 8))
        self._make_btn(action_row, "Scan & Fix Errors (/f /r)",
                       command=self.scan_and_fix, danger=True).pack(side="left")

        ctk.CTkLabel(scan_card,
                     text="Note: fixing the system drive requires a restart; Windows will "
                          "offer to schedule the scan for next boot.",
                     text_color=self.colors["text_muted"],
                     font=ctk.CTkFont(size=11),
                     wraplength=860).pack(anchor="w", padx=16, pady=(2, 14))

    def refresh_usage(self):
        try:
            self.log("[Disk & Storage] Refreshing mounted drive space...")
            for item in self.usage_tree.get_children():
                try:
                    self.usage_tree.delete(item)
                except Exception:
                    pass
            if not psutil:
                return
            for part in psutil.disk_partitions(all=False):
                if "cdrom" in part.opts:
                    continue
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                except (PermissionError, FileNotFoundError, OSError, Exception):
                    continue
                self.usage_tree.insert("", "end", values=(
                    part.device.rstrip("\\"), part.fstype or "N/A",
                    format_bytes(usage.total), format_bytes(usage.used),
                    format_bytes(usage.free), f"{usage.percent}%"))
            self.log("[Disk & Storage] Drive space refresh complete.")
        except Exception as e:
            self.log(f"[Storage ERROR] Refresh usage failed: {e}")

    def open_defrag(self):
        try:
            self.log("[Disk & Storage] Opening Disk Defragmentation.")
            self.runner.launch_detached("dfrgui.exe")
        except Exception as e:
            self.log(f"[Storage ERROR] Could not open Defrag: {e}")

    def open_cleanup(self):
        try:
            self.log("[Disk & Storage] Opening Disk Cleanup.")
            self.runner.launch_detached("cleanmgr.exe")
        except Exception as e:
            self.log(f"[Storage ERROR] Could not open Disk Cleanup: {e}")

    def run_sfc(self):
        try:
            if not messagebox.askyesno("Run SFC", "Scan all protected system files now? This may take 10-20 minutes."):
                return
            self.runner.run("sfc /scannow", shell_title="Running System File Checker",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Storage ERROR] Run SFC failed: {e}")

    def run_dism(self):
        try:
            if not messagebox.askyesno("Run DISM", "Repair the Windows component store now? This may take a while."):
                return
            self.runner.run("DISM /Online /Cleanup-Image /RestoreHealth",
                            shell_title="Running DISM RestoreHealth",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Storage ERROR] Run DISM failed: {e}")

    def _populate_drives(self):
        try:
            drives = []
            if psutil:
                for part in psutil.disk_partitions(all=False):
                    try:
                        if "cdrom" in part.opts or part.fstype == "":
                            continue
                        letter = part.device.rstrip("\\")
                        drives.append(letter)
                    except Exception:
                        continue
            if not drives:
                drives = ["C:"]
            self.drive_combo.configure(values=drives)
            if drives:
                self.drive_var.set(drives[0])
        except Exception as e:
            self.log(f"[Storage ERROR] Populate drives failed: {e}")

    # ---- actions ----
    def check_smart(self):
        cmd = ("Get-PhysicalDisk | Select-Object FriendlyName, MediaType, "
               "HealthStatus, OperationalStatus, Size | Format-Table -AutoSize | Out-String -Width 200")
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Checking SMART / health status",
                        buttons_to_disable=self._buttons)

    def list_drives(self):
        cmd = ("Get-CimInstance Win32_DiskDrive | Select-Object Model, InterfaceType, "
               "MediaType, Size | Format-Table -AutoSize | Out-String -Width 200")
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Listing physical drives",
                        buttons_to_disable=self._buttons)

    def full_drive_details(self):
        cmd = ("Get-PhysicalDisk | Select-Object FriendlyName, SerialNumber, MediaType, "
               "BusType, FirmwareVersion, HealthStatus, OperationalStatus, Size, "
               "LogicalSectorSize, PhysicalSectorSize | Format-List | Out-String -Width 240; "
               "Get-StorageReliabilityCounter -PhysicalDisk (Get-PhysicalDisk) "
               "-ErrorAction SilentlyContinue | Select-Object DeviceId,Temperature,"
               "Wear,PowerOnHours,ReadErrorsTotal,WriteErrorsTotal,BytesRead,BytesWritten "
               "| Format-List | Out-String -Width 240")
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Reading full physical-drive details",
                        buttons_to_disable=self._buttons)

    def ssd_speed_test(self):
        drive = self.drive_var.get() or "C:"
        self.runner.run(
            f"winsat disk -drive {drive.rstrip(':')} -seq -read -count 2",
            shell_title=f"Testing sequential read speed on {drive}",
            buttons_to_disable=self._buttons)

    def check_trim(self):
        self.runner.run("fsutil behavior query DisableDeleteNotify",
                         shell_title="Checking TRIM status (0 = TRIM enabled, 1 = disabled)",
                         buttons_to_disable=self._buttons)

    def enable_trim(self):
        if not messagebox.askyesno("Enable TRIM", "This will enable TRIM for all NTFS volumes. Continue?"):
            return
        self.runner.run("fsutil behavior set DisableDeleteNotify 0",
                        shell_title="Enabling TRIM",
                        buttons_to_disable=self._buttons)

    def scan_only(self):
        drive = self.drive_var.get() or "C:"
        self.runner.run(f'chkdsk {drive}',
                        shell_title=f"Scanning {drive} (read-only)",
                        buttons_to_disable=self._buttons)

    def scan_and_fix(self):
        drive = self.drive_var.get() or "C:"
        if not messagebox.askyesno(
                "Confirm Fix",
                f"This will run 'chkdsk {drive} /f /r'. If {drive} is your system drive, "
                f"Windows will ask to schedule this for the next restart - this tool answers "
                f"'Y' automatically. Continue?"):
            return
        # /f fixes errors, /r locates bad sectors and recovers readable info.
        # "echo Y|" auto-answers the "schedule on next restart?" prompt for locked drives.
        self.runner.run(f'echo Y| chkdsk {drive} /f /r',
                        shell_title=f"Scanning & fixing {drive}",
                        buttons_to_disable=self._buttons)
