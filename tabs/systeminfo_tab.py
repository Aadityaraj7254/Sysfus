"""
systeminfo_tab.py - System Information & Quick Tools for Sysfus Toolkit

Displays comprehensive system information (OS, CPU, GPU, RAM, motherboard,
BIOS, network), computes an overall PC performance score, and provides
quick-launch buttons for power-user tools like God Mode, Control Panel,
services.msc, Device Manager, Safe Mode, etc.
"""

import os
import platform
import socket
import subprocess
import threading
import time
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from utils import CommandRunner, is_admin

try:
    import psutil
except ImportError:
    psutil = None


# ── Quick-launch tool definitions ─────────────────────────────────────────
# (label, description, command/action)
QUICK_TOOLS = [
    {
        "label": "God Mode",
        "desc": "Master Control Panel — all settings in one place",
        "action": "godmode",
    },
    {
        "label": "Control Panel",
        "desc": "Classic Windows Control Panel",
        "cmd": "control",
    },
    {
        "label": "Services",
        "desc": "services.msc — Manage Windows services",
        "cmd": "services.msc",
    },
    {
        "label": "Device Manager",
        "desc": "devmgmt.msc — Hardware & drivers",
        "cmd": "devmgmt.msc",
    },
    {
        "label": "Disk Management",
        "desc": "diskmgmt.msc — Partitions & volumes",
        "cmd": "diskmgmt.msc",
    },
    {
        "label": "Task Manager",
        "desc": "taskmgr — Processes, performance, startup",
        "cmd": "taskmgr",
    },
    {
        "label": "Event Viewer",
        "desc": "eventvwr.msc — System logs & diagnostics",
        "cmd": "eventvwr.msc",
    },
    {
        "label": "Registry Editor",
        "desc": "regedit — Windows Registry",
        "cmd": "regedit",
    },
    {
        "label": "System Config",
        "desc": "msconfig — Boot options & services",
        "cmd": "msconfig",
    },
    {
        "label": "Group Policy",
        "desc": "gpedit.msc — Local Group Policy Editor",
        "cmd": "gpedit.msc",
    },
    {
        "label": "Enable Group Policy",
        "desc": "Install gpedit.msc on Windows Home Edition",
        "action": "enable_gpedit",
    },
    {
        "label": "Computer Mgmt",
        "desc": "compmgmt.msc — Combined management console",
        "cmd": "compmgmt.msc",
    },
    {
        "label": "Firewall",
        "desc": "Windows Defender Firewall settings",
        "cmd": "firewall.cpl",
    },
    {
        "label": "Programs & Features",
        "desc": "appwiz.cpl — Installed programs",
        "cmd": "appwiz.cpl",
    },
    {
        "label": "System Properties",
        "desc": "sysdm.cpl — System name, hardware, advanced",
        "cmd": "sysdm.cpl",
    },
    {
        "label": "Environment Vars",
        "desc": "Edit system & user environment variables",
        "cmd": "rundll32 sysdm.cpl,EditEnvironmentVariables",
    },
    {
        "label": "Windows Update",
        "desc": "Open Windows Update settings page",
        "cmd": "ms-settings:windowsupdate",
    },
    {
        "label": "Safe Mode",
        "desc": "Reboot into Safe Mode (confirmation required)",
        "action": "safemode",
    },
    {
        "label": "Safe Mode + Network",
        "desc": "Reboot into Safe Mode with Networking",
        "action": "safemode_net",
    },
]


def _run_wmic(query):
    """Run a WMIC query and return stripped output."""
    try:
        r = subprocess.run(
            f"wmic {query}",
            shell=True, capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        # WMIC /value output has \r\r\n line endings and Key=Value format
        raw = r.stdout.replace('\r', '').strip()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        if not lines:
            return "N/A"
        # For /value queries, extract the part after '='
        for line in lines:
            if '=' in line:
                return line.split('=', 1)[1].strip() or "N/A"
        # Fallback: return second line (skip header) or first
        return lines[1] if len(lines) > 1 else lines[0]
    except Exception:
        return "N/A"


def _run_ps(command):
    """Run a PowerShell one-liner and return stripped output."""
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", command],
            capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return r.stdout.strip() or "N/A"
    except Exception:
        return "N/A"


def _get_gpu_vram_bytes():
    r"""Get the true GPU VRAM in bytes, handling >4GB GPUs.

    Win32_VideoController.AdapterRAM is a uint32 (caps at ~4 GB).
    The real value lives in the registry as a 64-bit QWORD at:
      HKLM\SYSTEM\ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*
      -> HardwareInformation.qwMemorySize
    Falls back to AdapterRAM if the registry key is not available.
    """
    # Try registry first (64-bit accurate)
    try:
        raw = _run_ps(
            "Get-ItemProperty -Path "
            "'HKLM:\\SYSTEM\\ControlSet001\\Control\\Class"
            "\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0*' "
            "-Name 'HardwareInformation.qwMemorySize' "
            "-ErrorAction SilentlyContinue | "
            "Sort-Object 'HardwareInformation.qwMemorySize' -Descending | "
            "Select-Object -First 1 -ExpandProperty 'HardwareInformation.qwMemorySize'"
        )
        val = int(raw)
        if val > 0:
            return val
    except Exception:
        pass

    # Fallback: WMI AdapterRAM (uint32, caps at ~4GB)
    try:
        raw = _run_ps(
            "(Get-CimInstance Win32_VideoController | "
            "Sort-Object AdapterRAM -Descending | "
            "Select-Object -First 1).AdapterRAM"
        )
        return int(raw)
    except Exception:
        return 0


class SystemInfoTab(ctk.CTkFrame):
    """System information, PC score, and quick-launch power-user tools."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._info_labels = {}   # key -> CTkLabel for updating values
        self._score_labels = {}  # category -> (label, bar)
        self._build()

    # ── Helpers ────────────────────────────────────────────────────────────

    def _make_card(self, parent, title):
        card = ctk.CTkFrame(parent, fg_color=self.colors["bg_card"],
                            corner_radius=12, border_width=1,
                            border_color=self.colors["border"])
        if title:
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

    def _info_row(self, parent, label, value="Scanning...", row=0):
        """Add a key-value info row inside a grid parent."""
        ctk.CTkLabel(
            parent, text=label, anchor="w", width=170,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=self.colors["text_secondary"],
        ).grid(row=row, column=0, sticky="w", padx=(16, 8), pady=2)

        val_lbl = ctk.CTkLabel(
            parent, text=value, anchor="w",
            font=ctk.CTkFont(size=12),
            text_color=self.colors["text_primary"],
        )
        val_lbl.grid(row=row, column=1, sticky="w", padx=(0, 16), pady=2)
        return val_lbl

    # ── Main Build ────────────────────────────────────────────────────────

    def _build(self):
        # Outer scrollable frame so everything fits
        scroll = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["text_muted"],
        )
        scroll.pack(fill="both", expand=True)

        # ── Top action bar ────────────────────────────────────────────
        top_bar = ctk.CTkFrame(scroll, fg_color="transparent")
        top_bar.pack(fill="x", pady=(0, 8))

        self._make_btn(top_bar, "⟳  Refresh System Info",
                       command=self._refresh_info).pack(side="left", padx=(0, 8))
        self._make_btn(top_bar, "📊  Calculate PC Score",
                       command=self._calc_score).pack(side="left", padx=(0, 8))
        self._make_btn(top_bar, "📋  Export to Log",
                       command=self._export_to_log).pack(side="left")

        # Two-column layout: Info on left, Score on right
        columns = ctk.CTkFrame(scroll, fg_color="transparent")
        columns.pack(fill="both", expand=True, pady=(0, 8))
        columns.columnconfigure(0, weight=3)
        columns.columnconfigure(1, weight=2)

        # ── LEFT COLUMN: System Information ───────────────────────────
        left = ctk.CTkFrame(columns, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self._build_info_section(left)

        # ── RIGHT COLUMN: PC Score ────────────────────────────────────
        right = ctk.CTkFrame(columns, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self._build_score_section(right)

        # ── Quick Tools section (full width) ──────────────────────────
        self._build_tools_section(scroll)

        # Auto-scan on load
        self.after(300, self._refresh_info)

    # ── System Info Section ───────────────────────────────────────────────

    def _build_info_section(self, parent):
        sections = [
            ("Operating System", [
                ("os_name", "OS"),
                ("os_version", "Version"),
                ("os_build", "Build"),
                ("os_arch", "Architecture"),
                ("hostname", "Computer Name"),
                ("username", "User"),
                ("uptime", "Uptime"),
            ]),
            ("Processor (CPU)", [
                ("cpu_name", "CPU"),
                ("cpu_cores", "Cores / Threads"),
                ("cpu_freq", "Frequency"),
                ("cpu_usage", "Current Usage"),
                ("cpu_temp", "Temperature"),
            ]),
            ("Memory (RAM)", [
                ("ram_total", "Total RAM"),
                ("ram_used", "Used / Available"),
                ("ram_percent", "Usage"),
            ]),
            ("Graphics (GPU)", [
                ("gpu_name", "GPU"),
                ("gpu_driver", "Driver Version"),
                ("gpu_vram", "Video RAM"),
                ("gpu_temp", "Temperature"),
            ]),
            ("Motherboard & BIOS", [
                ("mb_manufacturer", "Manufacturer"),
                ("mb_product", "Model"),
                ("bios_version", "BIOS Version"),
                ("bios_date", "BIOS Date"),
                ("first_use", "First Use (OS install estimate)"),
                ("manufacture_date", "Manufacture Date (estimate)"),
            ]),
            ("Storage", [
                ("disk_summary", "Drives"),
            ]),
            ("Network", [
                ("net_adapters", "Adapters"),
                ("net_ip", "IP Address"),
                ("net_mac", "MAC Address"),
            ]),
        ]

        for section_title, fields in sections:
            card = self._make_card(parent, section_title)
            card.pack(fill="x", pady=(0, 6))

            grid = ctk.CTkFrame(card, fg_color="transparent")
            grid.pack(fill="x", padx=0, pady=(2, 10))

            for i, (key, label) in enumerate(fields):
                val_lbl = self._info_row(grid, label, value="Scanning...", row=i)
                self._info_labels[key] = val_lbl

    # ── PC Score Section ──────────────────────────────────────────────────

    def _build_score_section(self, parent):
        card = self._make_card(parent, "Overall PC Score")
        card.pack(fill="x", pady=(0, 6))

        # Overall score display
        self._overall_score_label = ctk.CTkLabel(
            card, text="—",
            font=ctk.CTkFont(size=48, weight="bold"),
            text_color=self.colors["accent"],
        )
        self._overall_score_label.pack(pady=(8, 0))

        self._overall_rating_label = ctk.CTkLabel(
            card, text="Click 'Calculate PC Score'",
            font=ctk.CTkFont(size=13),
            text_color=self.colors["text_muted"],
        )
        self._overall_rating_label.pack(pady=(0, 12))

        # Category breakdowns — matches WinSAT properties
        categories = ["CPU", "Memory", "Disk", "Graphics", "Gaming Graphics"]
        for cat in categories:
            row_frame = ctk.CTkFrame(card, fg_color="transparent")
            row_frame.pack(fill="x", padx=16, pady=3)

            ctk.CTkLabel(
                row_frame, text=cat, width=120, anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=self.colors["text_secondary"],
            ).pack(side="left")

            bar = ctk.CTkProgressBar(
                row_frame, width=130, height=14,
                fg_color=self.colors["border"],
                progress_color=self.colors["accent"],
                corner_radius=7,
            )
            bar.set(0)
            bar.pack(side="left", padx=(8, 8))

            score_lbl = ctk.CTkLabel(
                row_frame, text="—", width=50, anchor="w",
                font=ctk.CTkFont(size=12),
                text_color=self.colors["text_primary"],
            )
            score_lbl.pack(side="left")

            self._score_labels[cat] = (score_lbl, bar)

        # Spacer
        ctk.CTkFrame(card, fg_color="transparent", height=12).pack()

        # Legend
        legend_card = self._make_card(parent, "Score Legend (WinSAT)")
        legend_card.pack(fill="x", pady=(0, 6))
        ratings = [
            ("9.0 – 9.9", "Outstanding", self.colors["success"]),
            ("7.0 – 8.9", "Excellent", "#22d3ee"),
            ("5.0 – 6.9", "Good", self.colors["accent"]),
            ("3.0 – 4.9", "Fair", self.colors["warning"]),
            ("1.0 – 2.9", "Basic", self.colors["danger"]),
        ]
        for score_range, label, color in ratings:
            row = ctk.CTkFrame(legend_card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=1)
            dot = ctk.CTkFrame(row, fg_color=color, width=10, height=10,
                               corner_radius=5)
            dot.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=f"{score_range}  —  {label}",
                         font=ctk.CTkFont(size=11),
                         text_color=self.colors["text_muted"]).pack(side="left")
        ctk.CTkFrame(legend_card, fg_color="transparent", height=4).pack()
        ctk.CTkLabel(legend_card,
                     text="Scores from Windows System Assessment Tool (WinSAT).\n"
                          "Overall = Base Score (lowest subscore).",
                     font=ctk.CTkFont(size=10),
                     text_color=self.colors["text_muted"],
                     justify="left").pack(anchor="w", padx=16, pady=(0, 8))

    # ── Quick Tools Section ───────────────────────────────────────────────

    def _build_tools_section(self, parent):
        card = self._make_card(parent, "⚡ Quick Tools & Launchers")
        card.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            card,
            text="Launch Windows management tools and utilities directly.",
            text_color=self.colors["text_secondary"],
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", padx=16, pady=(0, 8))

        # Grid of tool buttons (4 columns)
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(0, 14))

        cols = 4
        for i, tool in enumerate(QUICK_TOOLS):
            r, c = divmod(i, cols)

            tool_frame = ctk.CTkFrame(grid, fg_color=self.colors["bg_dark"],
                                      corner_radius=8, border_width=1,
                                      border_color=self.colors["border"])
            tool_frame.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
            grid.columnconfigure(c, weight=1)

            inner = ctk.CTkFrame(tool_frame, fg_color="transparent")
            inner.pack(fill="both", expand=True, padx=10, pady=8)

            # Determine command
            if "action" in tool:
                action = tool["action"]
                cmd_fn = lambda a=action: self._run_action(a)
            else:
                cmd_str = tool["cmd"]
                cmd_fn = lambda c=cmd_str: self._launch_tool(c)

            is_danger = tool.get("action", "").startswith("safemode")

            btn = ctk.CTkButton(
                inner,
                text=tool["label"],
                command=cmd_fn,
                fg_color=self.colors["danger"] if is_danger else self.colors["accent"],
                hover_color=self.colors["danger_hover"] if is_danger else self.colors["accent_hover"],
                font=ctk.CTkFont(size=11, weight="bold"),
                corner_radius=6,
                height=30,
            )
            btn.pack(fill="x")
            self._buttons.append(btn)

            ctk.CTkLabel(
                inner, text=tool["desc"],
                font=ctk.CTkFont(size=10),
                text_color=self.colors["text_muted"],
                wraplength=200,
            ).pack(anchor="w", pady=(4, 0))

    # ── Tool Launch Handlers ──────────────────────────────────────────────

    def _launch_tool(self, cmd):
        """Launch a system tool / MSC snap-in."""
        try:
            if cmd == "gpedit.msc":
                gpedit_path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "gpedit.msc")
                if not os.path.exists(gpedit_path):
                    if messagebox.askyesno(
                        "Group Policy Editor Not Installed",
                        "Group Policy Editor (gpedit.msc) is missing because Windows Home Edition does not include it by default.\n\n"
                        "Would you like to enable / install Group Policy Editor now?"
                    ):
                        self._enable_gpedit()
                    return

            self.log(f"[System Info] Launching: {cmd}")
            if cmd.lower().endswith(".msc"):
                subprocess.Popen(["mmc.exe", cmd],
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            elif cmd.lower().startswith("rundll32 "):
                subprocess.Popen(cmd, shell=True,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                os.startfile(cmd)
        except Exception as e:
            self.log(f"[ERROR] Could not launch {cmd}: {e}")

    def _run_action(self, action):
        """Handle special actions (God Mode, Safe Mode, etc.)."""
        if action == "godmode":
            self._open_god_mode()
        elif action == "safemode":
            self._enter_safe_mode(with_network=False)
        elif action == "safemode_net":
            self._enter_safe_mode(with_network=True)
        elif action == "enable_gpedit":
            self._enable_gpedit()

    def _enable_gpedit(self):
        """Install/enable Group Policy Editor (gpedit.msc) on Windows Home Edition via DISM packages."""
        if not is_admin():
            messagebox.showwarning(
                "Administrator Rights Required",
                "Installing Group Policy Editor requires Administrator rights.\n\n"
                "Please click 'Restart as Admin' at the top right of the app first."
            )
            return

        self.log("[System Info] Enabling Group Policy Editor (gpedit.msc) via DISM packages...")
        cmd = (
            "$tools = Get-ChildItem \"$env:SystemRoot\\servicing\\Packages\\Microsoft-Windows-GroupPolicy-ClientTools-Package~*.mum\"; "
            "foreach ($t in $tools) { dism /online /norestart /add-package:\"$($t.FullName)\" }; "
            "$exts = Get-ChildItem \"$env:SystemRoot\\servicing\\Packages\\Microsoft-Windows-GroupPolicy-ClientExtensions-Package~*.mum\"; "
            "foreach ($e in $exts) { dism /online /norestart /add-package:\"$($e.FullName)\" }; "
            "Write-Output 'Group Policy Editor installation complete! You can now launch gpedit.msc.'"
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Enabling Group Policy Editor (gpedit.msc)",
                        buttons_to_disable=self._buttons)

    def _open_god_mode(self):
        """Create and open the God Mode folder."""
        god_mode_path = os.path.join(
            os.path.expanduser("~"), "Desktop",
            "GodMode.{ED7BA470-8E54-465E-825C-99712043E01C}"
        )
        try:
            if not os.path.exists(god_mode_path):
                os.makedirs(god_mode_path, exist_ok=True)
            os.startfile(god_mode_path)
            self.log("[System Info] God Mode folder opened on Desktop.")
        except Exception as e:
            self.log(f"[ERROR] Could not open God Mode: {e}")

    def _enter_safe_mode(self, with_network=False):
        mode = "Safe Mode with Networking" if with_network else "Safe Mode"
        if not messagebox.askyesno(
            f"Reboot into {mode}",
            f"This will configure Windows to boot into {mode} and RESTART your computer immediately.\n\n"
            "Make sure you have saved all your work.\n\n"
            "To exit Safe Mode later, run 'msconfig', uncheck 'Safe boot' on the Boot tab, and restart.\n\n"
            "Continue?"
        ):
            return

        if with_network:
            cmd = 'bcdedit /set {current} safeboot network & shutdown /r /t 5 /c "Rebooting into Safe Mode with Networking"'
        else:
            cmd = 'bcdedit /set {current} safeboot minimal & shutdown /r /t 5 /c "Rebooting into Safe Mode"'

        self.log(f"[System Info] Configuring {mode} and restarting in 5 seconds...")
        self.runner.run(cmd, shell_title=f"Entering {mode}",
                        buttons_to_disable=self._buttons)

    # ── System Info Refresh ───────────────────────────────────────────────

    def _refresh_info(self):
        """Gather all system info on a background thread."""
        self.log("[System Info] Scanning system information...")

        def _set(key, value):
            """Thread-safe label update via main thread."""
            if key in self._info_labels:
                self.after(0, lambda k=key, v=value:
                           self._info_labels[k].configure(text=str(v)))

        def _worker():
            try:
                # ── OS ────────────────────────────────────────────────
                _set("os_name", platform.system() + " " + platform.release())
                _set("os_version", platform.version())
                _set("os_build", _run_ps(
                    "(Get-CimInstance Win32_OperatingSystem).BuildNumber"))
                _set("os_arch", platform.machine())
                _set("hostname", platform.node())
                try:
                    _set("username", os.getlogin())
                except Exception:
                    _set("username", os.environ.get("USERNAME", "N/A"))

                # Uptime
                if psutil:
                    boot = psutil.boot_time()
                    up_sec = time.time() - boot
                    days = int(up_sec // 86400)
                    hours = int((up_sec % 86400) // 3600)
                    mins = int((up_sec % 3600) // 60)
                    _set("uptime", f"{days}d {hours}h {mins}m")
                else:
                    _set("uptime", "N/A (psutil not available)")
            except Exception as e:
                self.log(f"[System Info] OS info error: {e}")

            try:
                # ── CPU ───────────────────────────────────────────────
                cpu_name = _run_ps(
                    "(Get-CimInstance Win32_Processor).Name")
                _set("cpu_name", cpu_name)

                if psutil:
                    cores = psutil.cpu_count(logical=False) or "?"
                    threads = psutil.cpu_count(logical=True) or "?"
                    _set("cpu_cores", f"{cores} cores / {threads} threads")

                    freqs = psutil.cpu_freq()
                    if freqs:
                        current = f"{freqs.current:.0f}" if freqs.current else "?"
                        maximum = f"{freqs.max:.0f}" if freqs.max else "?"
                        _set("cpu_freq", f"{current} MHz (max {maximum} MHz)")
                    else:
                        # Fallback to PowerShell
                        max_speed = _run_ps(
                            "(Get-CimInstance Win32_Processor).MaxClockSpeed")
                        _set("cpu_freq", f"{max_speed} MHz")

                    _set("cpu_usage", f"{psutil.cpu_percent(interval=1):.1f}%")
                else:
                    _set("cpu_cores", _run_ps(
                        "'$((Get-CimInstance Win32_Processor).NumberOfCores) cores / $((Get-CimInstance Win32_Processor).NumberOfLogicalProcessors) threads'"))
                    _set("cpu_freq", _run_ps(
                        "(Get-CimInstance Win32_Processor).MaxClockSpeed") + " MHz")
                    _set("cpu_usage", "N/A")

                cpu_temp = _run_ps(
                    "$temps = Get-CimInstance -Namespace root/wmi "
                    "-ClassName MSAcpi_ThermalZoneTemperature "
                    "-ErrorAction SilentlyContinue | "
                    "Where-Object CurrentTemperature | "
                    "ForEach-Object {[math]::Round(($_.CurrentTemperature / 10) - 273.15, 1)}; "
                    "if ($temps) {$temps | Sort-Object -Descending | Select-Object -First 1}"
                )
                _set("cpu_temp", f"{cpu_temp} C" if cpu_temp != "N/A" else "Unavailable")
            except Exception as e:
                self.log(f"[System Info] CPU info error: {e}")

            try:
                # ── RAM ───────────────────────────────────────────────
                if psutil:
                    vm = psutil.virtual_memory()
                    total_gb = vm.total / (1024 ** 3)
                    used_gb = vm.used / (1024 ** 3)
                    avail_gb = vm.available / (1024 ** 3)
                    _set("ram_total", f"{total_gb:.1f} GB")
                    _set("ram_used", f"{used_gb:.1f} GB used / {avail_gb:.1f} GB free")
                    _set("ram_percent", f"{vm.percent}%")
                else:
                    total_ram = _run_ps(
                        "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)")
                    _set("ram_total", f"{total_ram} GB")
                    _set("ram_used", "N/A")
                    _set("ram_percent", "N/A")
            except Exception as e:
                self.log(f"[System Info] RAM info error: {e}")

            try:
                # ── GPU ───────────────────────────────────────────────
                # Sort by VRAM descending to pick the primary (dedicated) GPU
                gpu_name = _run_ps(
                    "(Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1).Name")
                _set("gpu_name", gpu_name)

                gpu_driver = _run_ps(
                    "(Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1).DriverVersion")
                _set("gpu_driver", gpu_driver)

                # Use registry-based helper for accurate VRAM (handles >4GB)
                vram_bytes = _get_gpu_vram_bytes()
                if vram_bytes > 0:
                    vram_gb = vram_bytes / (1024 ** 3)
                    if vram_gb >= 1.0:
                        _set("gpu_vram", f"{vram_gb:.1f} GB")
                    else:
                        _set("gpu_vram", f"{vram_bytes / (1024**2):.0f} MB")
                else:
                    _set("gpu_vram", "N/A")
                gpu_temp = _run_ps(
                    "if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { "
                    "nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits }"
                )
                _set("gpu_temp", f"{gpu_temp} C" if gpu_temp != "N/A" else "Unavailable")
            except Exception as e:
                self.log(f"[System Info] GPU info error: {e}")

            try:
                # ── Motherboard / BIOS ────────────────────────────────
                _set("mb_manufacturer", _run_ps(
                    "(Get-CimInstance Win32_BaseBoard).Manufacturer"))
                _set("mb_product", _run_ps(
                    "(Get-CimInstance Win32_BaseBoard).Product"))
                _set("bios_version", _run_ps(
                    "(Get-CimInstance Win32_BIOS).SMBIOSBIOSVersion"))
                _set("bios_date", _run_ps(
                    "(Get-CimInstance Win32_BIOS).ReleaseDate.ToString('yyyy-MM-dd')"))
                _set("first_use", _run_ps(
                    "(Get-CimInstance Win32_OperatingSystem).InstallDate.ToString('yyyy-MM-dd')"))
                _set("manufacture_date", _run_ps(
                    "(Get-CimInstance Win32_BIOS).ReleaseDate.ToString('yyyy-MM-dd')"))
            except Exception as e:
                self.log(f"[System Info] Motherboard info error: {e}")

            try:
                # ── Storage ───────────────────────────────────────────
                if psutil:
                    disk_lines = []
                    for part in psutil.disk_partitions(all=False):
                        if "cdrom" in part.opts or part.fstype == "":
                            continue
                        try:
                            usage = psutil.disk_usage(part.mountpoint)
                            total = usage.total / (1024 ** 3)
                            free = usage.free / (1024 ** 3)
                            disk_lines.append(
                                f"{part.device} {part.fstype} "
                                f"{total:.0f}GB ({free:.0f}GB free)")
                        except Exception:
                            disk_lines.append(f"{part.device} (unavailable)")
                    _set("disk_summary", " │ ".join(disk_lines) if disk_lines else "N/A")
                else:
                    _set("disk_summary", "N/A")
            except Exception as e:
                self.log(f"[System Info] Storage info error: {e}")

            try:
                # ── Network ───────────────────────────────────────────
                if psutil:
                    addrs = psutil.net_if_addrs()
                    adapters = list(addrs.keys())
                    _set("net_adapters", ", ".join(adapters[:5]) +
                         (f" (+{len(adapters)-5} more)" if len(adapters) > 5 else ""))

                    # Find first non-loopback IPv4
                    ip_found = False
                    for name, addr_list in addrs.items():
                        if ip_found:
                            break
                        for addr in addr_list:
                            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                                _set("net_ip", f"{addr.address} ({name})")
                                ip_found = True
                                break

                    # Find MAC
                    mac_found = False
                    for name, addr_list in addrs.items():
                        if mac_found:
                            break
                        for addr in addr_list:
                            if addr.family == psutil.AF_LINK and addr.address and addr.address != "00:00:00:00:00:00":
                                _set("net_mac", f"{addr.address} ({name})")
                                mac_found = True
                                break
                else:
                    _set("net_adapters", "N/A")
                    _set("net_ip", "N/A")
                    _set("net_mac", "N/A")
            except Exception as e:
                self.log(f"[System Info] Network info error: {e}")

            self.log("[System Info] System information scan complete.")

        threading.Thread(target=_worker, daemon=True).start()


    # ── PC Score Calculator ───────────────────────────────────────────────

    def _calc_score(self):
        """Retrieve PC scores from Windows System Assessment Tool (WinSAT)."""
        self.log("[System Info] Retrieving WinSAT scores...")
        self._overall_score_label.configure(text="...")
        self._overall_rating_label.configure(
            text="Reading WinSAT...", text_color=self.colors["warning"])

        def _worker():
            scores = {}

            try:
                # Query WinSAT scores
                cpu_raw = _run_ps("(Get-CimInstance Win32_WinSAT).CPUScore")
                mem_raw = _run_ps("(Get-CimInstance Win32_WinSAT).MemoryScore")
                disk_raw = _run_ps("(Get-CimInstance Win32_WinSAT).DiskScore")
                gfx_raw = _run_ps("(Get-CimInstance Win32_WinSAT).GraphicsScore")
                d3d_raw = _run_ps("(Get-CimInstance Win32_WinSAT).D3DScore")
                overall_raw = _run_ps("(Get-CimInstance Win32_WinSAT).WinSPRLevel")
                state_raw = _run_ps("(Get-CimInstance Win32_WinSAT).WinSATAssessmentState")

                # Check if WinSAT has ever been run
                # State: 1 = valid, 2 = needs update, 0 = never run
                try:
                    state = int(state_raw)
                except (ValueError, TypeError):
                    state = 0

                if state == 0 or overall_raw == "N/A" or float(overall_raw) == 0:
                    self.log("[System Info] WinSAT has not been run yet. Running assessment...")
                    self.log("[System Info] This may take 1-2 minutes. Please wait...")

                    self.after(0, lambda: self._overall_rating_label.configure(
                        text="Running WinSAT assessment (1-2 min)...",
                        text_color=self.colors["warning"]))

                    # Run WinSAT formal assessment
                    import subprocess as sp
                    proc = sp.run(
                        ["winsat", "formal"],
                        capture_output=True, text=True, timeout=300,
                        creationflags=getattr(sp, "CREATE_NO_WINDOW", 0),
                    )
                    self.log("[System Info] WinSAT assessment complete. Reading scores...")

                    # Re-read scores after assessment
                    cpu_raw = _run_ps("(Get-CimInstance Win32_WinSAT).CPUScore")
                    mem_raw = _run_ps("(Get-CimInstance Win32_WinSAT).MemoryScore")
                    disk_raw = _run_ps("(Get-CimInstance Win32_WinSAT).DiskScore")
                    gfx_raw = _run_ps("(Get-CimInstance Win32_WinSAT).GraphicsScore")
                    d3d_raw = _run_ps("(Get-CimInstance Win32_WinSAT).D3DScore")
                    overall_raw = _run_ps("(Get-CimInstance Win32_WinSAT).WinSPRLevel")

                # Parse scores
                scores["CPU"] = round(float(cpu_raw), 1)
                scores["Memory"] = round(float(mem_raw), 1)
                scores["Disk"] = round(float(disk_raw), 1)
                scores["Graphics"] = round(float(gfx_raw), 1)
                scores["Gaming Graphics"] = round(float(d3d_raw), 1)

                overall = round(float(overall_raw), 1)

            except Exception as e:
                self.log(f"[System Info] WinSAT error: {e}")
                self.log("[System Info] Could not retrieve WinSAT scores. "
                         "Try running 'winsat formal' as administrator.")
                self.after(0, lambda: self._overall_score_label.configure(
                    text="—", text_color=self.colors["danger"]))
                self.after(0, lambda: self._overall_rating_label.configure(
                    text="WinSAT unavailable — run as Admin",
                    text_color=self.colors["danger"]))
                return

            # Determine rating text and color
            if overall >= 9.0:
                rating, color = "Outstanding", self.colors["success"]
            elif overall >= 7.0:
                rating, color = "Excellent", "#22d3ee"
            elif overall >= 5.0:
                rating, color = "Good", self.colors["accent"]
            elif overall >= 3.0:
                rating, color = "Fair", self.colors["warning"]
            else:
                rating, color = "Basic", self.colors["danger"]

            # Update UI on main thread
            def _update():
                self._overall_score_label.configure(text=str(overall), text_color=color)
                self._overall_rating_label.configure(text=f"{rating} (WinSAT Base Score)",
                                                     text_color=color)

                for cat, (lbl, bar) in self._score_labels.items():
                    s = scores.get(cat, 0)
                    # WinSAT scores are typically 1.0–9.9
                    bar.set(min(s / 9.9, 1.0))
                    lbl.configure(text=f"{s}")

                    # Color the bar
                    if s >= 8.0:
                        bar.configure(progress_color=self.colors["success"])
                    elif s >= 6.0:
                        bar.configure(progress_color=self.colors["accent"])
                    elif s >= 4.0:
                        bar.configure(progress_color=self.colors["warning"])
                    else:
                        bar.configure(progress_color=self.colors["danger"])

            self.after(0, _update)
            self.log(f"[System Info] WinSAT Scores — "
                     f"Overall: {overall} ({rating}), "
                     f"CPU: {scores['CPU']}, Memory: {scores['Memory']}, "
                     f"Disk: {scores['Disk']}, Graphics: {scores['Graphics']}, "
                     f"Gaming/3D: {scores['Gaming Graphics']}")

        threading.Thread(target=_worker, daemon=True).start()

    # ── Export to Log ─────────────────────────────────────────────────────

    def _export_to_log(self):
        """Dump all current info values to the activity log."""
        self.log("\n" + "=" * 60)
        self.log("  SYSTEM INFORMATION REPORT")
        self.log("=" * 60)
        for key, lbl in self._info_labels.items():
            try:
                text = lbl.cget("text")
            except Exception:
                text = "?"
            nice_key = key.replace("_", " ").title()
            self.log(f"  {nice_key:.<28s} {text}")
        self.log("=" * 60 + "\n")
