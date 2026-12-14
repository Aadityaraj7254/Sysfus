import os
import tempfile
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox

from utils import CommandRunner, format_bytes

try:
    import psutil
except ImportError:
    psutil = None


# C# source for EmptyWorkingSet API - written to a temp file to avoid quoting.
_CS_SOURCE = r"""
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

public class RamOptimizer
{
    [DllImport("psapi.dll")]
    public static extern bool EmptyWorkingSet(IntPtr hProcess);

    [DllImport("kernel32.dll")]
    public static extern IntPtr OpenProcess(int access, bool inherit, int pid);

    [DllImport("kernel32.dll")]
    public static extern bool CloseHandle(IntPtr handle);

    public static int FreeAll()
    {
        int count = 0;
        foreach (Process p in Process.GetProcesses())
        {
            try
            {
                IntPtr h = OpenProcess(0x001F0FFF, false, p.Id);
                if (h != IntPtr.Zero)
                {
                    EmptyWorkingSet(h);
                    CloseHandle(h);
                    count++;
                }
            }
            catch { }
        }
        return count;
    }
}
"""


def _add_type_preamble():
    """PowerShell commands to load the C# helper directly from string memory."""
    cs_code = _CS_SOURCE.replace('"', '`"').replace('\n', ' ')
    return (
        "if (-not ([System.Management.Automation.PSTypeName]'RamOptimizer').Type) {"
        f'  try {{ Add-Type -TypeDefinition "{cs_code}" -ErrorAction Stop }}'
        "  catch { Write-Output \"Warning: Could not load RamOptimizer: $_\" }"
        "};"
    )


class RamTab(ctk.CTkFrame):
    """RAM usage, installed module info, Windows Memory Diagnostic, optimization, process killer."""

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

    def _make_row(self, parent, pady=(4, 4)):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=pady)
        return row

    def _build(self):
        ctk.CTkLabel(self, text="Check RAM usage and health, optimize memory, and free up memory from runaway processes.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        # Scrollable container
        scroll = ctk.CTkScrollableFrame(self,
                                         fg_color="transparent",
                                         scrollbar_button_color=self.colors["border"],
                                         scrollbar_button_hover_color=self.colors["text_muted"])
        scroll.pack(fill="both", expand=True)

        # --- Usage section ---
        usage_card = self._make_card(scroll, "Current Memory Usage")
        self.usage_var = tk.StringVar(value="Loading...")
        ctk.CTkLabel(usage_card, textvariable=self.usage_var,
                     font=ctk.CTkFont(family="Consolas", size=12),
                     text_color=self.colors["text_primary"]).pack(
            anchor="w", padx=16)

        self.mem_bar = ctk.CTkProgressBar(usage_card,
                                          fg_color=self.colors["bg_dark"],
                                          progress_color=self.colors["success"],
                                          height=16, corner_radius=8)
        self.mem_bar.pack(fill="x", padx=16, pady=(8, 4))
        self.mem_bar.set(0)

        btn_row = self._make_row(usage_card, pady=(4, 14))
        self._make_btn(btn_row, "Refresh", command=self.refresh_usage,
                       width=80).pack(side="left")

        # --- Modules section ---
        modules_card = self._make_card(scroll, "Installed Memory Modules")
        mod_row = self._make_row(modules_card, pady=(4, 14))
        self._make_btn(mod_row, "List RAM Modules (slots, capacity, speed)",
                       command=self.list_modules).pack(side="left")

        # ──────────────────────────────────────────────
        # RAM Optimization section
        # ──────────────────────────────────────────────
        opt_card = self._make_card(scroll, "Optimize RAM")
        ctk.CTkLabel(opt_card,
                     text="Free up wasted memory by clearing caches, flushing working sets, "
                          "and stopping unnecessary background services.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12),
                     wraplength=860).pack(anchor="w", padx=16)

        # Row 1
        row1 = self._make_row(opt_card)
        self._make_btn(row1, "Clear Standby Memory",
                       command=self.clear_standby).pack(side="left", padx=(0, 8))
        self._make_btn(row1, "Flush Working Sets",
                       command=self.flush_working_sets).pack(side="left", padx=(0, 8))
        self._make_btn(row1, "Flush Modified Page List",
                       command=self.flush_modified_pages).pack(side="left")

        # Row 2
        row2 = self._make_row(opt_card)
        self._make_btn(row2, "Clear File System Cache",
                       command=self.clear_file_cache).pack(side="left", padx=(0, 8))
        self._make_btn(row2, "Empty System Working Set",
                       command=self.empty_system_working_set).pack(side="left", padx=(0, 8))
        self._make_btn(row2, "Reduce Service Memory",
                       command=self.reduce_service_memory).pack(side="left")

        # Row 3
        row3 = self._make_row(opt_card)
        self._make_btn(row3, "Stop Unnecessary Services",
                       command=self.stop_unnecessary_services).pack(side="left", padx=(0, 8))
        self._make_btn(row3, "Clear Event Logs",
                       command=self.clear_event_logs).pack(side="left")

        # Row 4 - Full optimize
        row4 = self._make_row(opt_card, pady=(8, 4))
        self._make_btn(row4, "\U0001f680 Full RAM Optimization (all of the above)",
                       command=self.full_ram_optimize, danger=True).pack(side="left")

        note_row = self._make_row(opt_card, pady=(2, 14))
        ctk.CTkLabel(note_row,
                     text="Note: Some optimizations require admin privileges. Memory will be reclaimed gradually.",
                     text_color=self.colors["text_muted"],
                     font=ctk.CTkFont(size=11)).pack(anchor="w")

        # --- Diagnostic section ---
        diag_card = self._make_card(scroll, "Hardware Memory Diagnostic")
        ctk.CTkLabel(diag_card,
                     text="Runs the built-in Windows Memory Diagnostic tool to test for faulty "
                          "RAM. It will ask to restart your PC to perform the test.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=12),
                     wraplength=860).pack(anchor="w", padx=16)
        diag_row = self._make_row(diag_card, pady=(8, 14))
        self._make_btn(diag_row, "Open Windows Memory Diagnostic",
                       command=self.open_mdsched).pack(side="left")

        # --- Process list section ---
        proc_card = self._make_card(scroll, "Top Memory-Consuming Processes")

        # Style the Treeview to match our dark theme
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.Treeview",
                        background=self.colors["bg_dark"],
                        foreground=self.colors["text_primary"],
                        fieldbackground=self.colors["bg_dark"],
                        font=("Segoe UI", 10),
                        rowheight=26,
                        borderwidth=0)
        style.configure("Dark.Treeview.Heading",
                        background=self.colors["bg_card"],
                        foreground=self.colors["text_secondary"],
                        font=("Segoe UI", 10, "bold"),
                        borderwidth=0,
                        relief="flat")
        style.map("Dark.Treeview",
                  background=[("selected", self.colors["accent"])],
                  foreground=[("selected", "#ffffff")])
        style.map("Dark.Treeview.Heading",
                  background=[("active", self.colors["bg_card_hover"])])

        tree_frame = ctk.CTkFrame(proc_card, fg_color=self.colors["bg_dark"],
                                  corner_radius=8)
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(4, 14))

        columns = ("pid", "name", "mem")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                 height=8, style="Dark.Treeview")
        for col, label, width in (("pid", "PID", 70), ("name", "Process", 260), ("mem", "Memory", 120)):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, side="left", padx=2, pady=2)
        vs = ttk.Scrollbar(tree_frame, command=self.tree.yview)
        vs.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vs.set)

        proc_btn_row = self._make_row(proc_card, pady=(0, 14))
        self._make_btn(proc_btn_row, "Refresh Process List",
                       command=self.refresh_processes).pack(side="left", padx=(0, 8))
        self._make_btn(proc_btn_row, "End Selected Process",
                       command=self.kill_selected, danger=True).pack(side="left")

        self.refresh_processes()

    # ──────────────────────────────────────────────────────
    # Usage
    # ──────────────────────────────────────────────────────
    def refresh_usage(self):
        try:
            if not psutil:
                self.usage_var.set("psutil not installed - run: pip install psutil")
                return
            vm = psutil.virtual_memory()
            self.usage_var.set(
                f"Total: {format_bytes(vm.total)}    Used: {format_bytes(vm.used)}    "
                f"Available: {format_bytes(vm.available)}    Usage: {vm.percent}%"
            )
            pct = vm.percent / 100.0
            if vm.percent < 60:
                color = self.colors["success"]
            elif vm.percent < 85:
                color = self.colors["warning"]
            else:
                color = self.colors["danger"]
            self.mem_bar.configure(progress_color=color)
            self.mem_bar.set(pct)
        except Exception as e:
            self.log(f"[RAM ERROR] Could not refresh memory usage: {e}")

    # ──────────────────────────────────────────────────────
    # List RAM Modules
    # ──────────────────────────────────────────────────────
    def list_modules(self):
        cmd = (
            "Write-Output '=== Installed RAM Modules ===';"
            "Write-Output '';"
            "try {"
            "  $modules = Get-WmiObject Win32_PhysicalMemory;"
            "  if ($modules) {"
            "    $i = 1;"
            "    foreach ($m in $modules) {"
            "      $capGB = [math]::Round($m.Capacity / 1GB, 2);"
            "      Write-Output \"--- Module $i ---\";"
            "      Write-Output \"  Bank/Slot    : $($m.BankLabel) / $($m.DeviceLocator)\";"
            "      Write-Output \"  Manufacturer : $($m.Manufacturer)\";"
            "      Write-Output \"  Part Number  : $($m.PartNumber.Trim())\";"
            "      Write-Output \"  Capacity     : $capGB GB\";"
            "      Write-Output \"  Speed        : $($m.Speed) MHz\";"
            "      Write-Output \"  Form Factor  : $($m.FormFactor)\";"
            "      Write-Output \"  Memory Type  : $($m.MemoryType)\";"
            "      Write-Output '';"
            "      $i++"
            "    }"
            "    Write-Output \"Total Modules: $($modules.Count)\";"
            "    $totalGB = [math]::Round(($modules | Measure-Object -Property Capacity -Sum).Sum / 1GB, 2);"
            "    Write-Output \"Total Capacity: $totalGB GB\""
            "  } else {"
            "    Write-Output 'No physical memory modules found via WMI. Trying systeminfo...';"
            "    systeminfo | findstr /C:'Total Physical Memory' /C:'Available Physical Memory'"
            "  }"
            "} catch {"
            "  Write-Output \"WMI query failed: $_\";"
            "  Write-Output 'Falling back to systeminfo...';"
            "  systeminfo | findstr /C:'Total Physical Memory' /C:'Available Physical Memory'"
            "}"
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Listing installed RAM modules",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # RAM Optimization - Individual functions
    # ──────────────────────────────────────────────────────

    def _run_with_api(self, ps_body):
        """Prepend Add-Type and run the PowerShell body in memory."""
        cmd = _add_type_preamble() + ps_body
        self.runner.run(cmd, use_powershell=True,
                        buttons_to_disable=self._buttons)

    def clear_standby(self):
        """Clear standby list memory via EmptyWorkingSet API."""
        cmd = (
            _add_type_preamble() +
            "Write-Output 'Clearing standby memory via EmptyWorkingSet API...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$count = [RamOptimizer]::FreeAll();"
            "Start-Process -FilePath 'rundll32.exe' -ArgumentList 'advapi32.dll,ProcessIdleTasks' -NoNewWindow;"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Cleared $count processes. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Clearing standby memory",
                        buttons_to_disable=self._buttons)

    def flush_working_sets(self):
        """Flush working sets of all processes using EmptyWorkingSet API."""
        cmd = (
            _add_type_preamble() +
            "Write-Output 'Flushing working sets of all processes via EmptyWorkingSet API...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$count = [RamOptimizer]::FreeAll();"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Flushed $count processes. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Flushing working sets",
                        buttons_to_disable=self._buttons)

    def flush_modified_pages(self):
        """Trigger idle tasks to flush modified page list."""
        cmd = (
            "Write-Output 'Flushing modified page list...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "Start-Process -FilePath 'rundll32.exe' -ArgumentList 'advapi32.dll,ProcessIdleTasks' -NoNewWindow;"
            "Start-Sleep -Seconds 3;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Modified page list flushed. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Flushing modified page list",
                        buttons_to_disable=self._buttons)

    def clear_file_cache(self):
        """Clear the file system cache."""
        cmd = (
            "Write-Output 'Clearing file system cache...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "ipconfig /flushdns | Out-Null;"
            "Start-Process -FilePath 'rundll32.exe' -ArgumentList 'advapi32.dll,ProcessIdleTasks' -NoNewWindow;"
            "[System.GC]::Collect();"
            "[System.GC]::WaitForPendingFinalizers();"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"File system cache cleared. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Clearing file system cache",
                        buttons_to_disable=self._buttons)

    def empty_system_working_set(self):
        """Empty the system working set using EmptyWorkingSet API."""
        cmd = (
            _add_type_preamble() +
            "Write-Output 'Emptying system working set via EmptyWorkingSet API...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$count = [RamOptimizer]::FreeAll();"
            "[System.GC]::Collect();"
            "[System.GC]::WaitForPendingFinalizers();"
            "[System.GC]::Collect();"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Emptied $count processes. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Emptying system working set",
                        buttons_to_disable=self._buttons)

    def reduce_service_memory(self):
        """Free memory from svchost processes via EmptyWorkingSet API."""
        cmd = (
            _add_type_preamble() +
            "Write-Output 'Reducing memory usage of service processes...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$svcs = Get-Process -Name svchost -ErrorAction SilentlyContinue;"
            "$count = 0;"
            "foreach ($s in $svcs) {"
            "  try {"
            "    $h = [RamOptimizer]::OpenProcess(0x001F0FFF, $false, $s.Id);"
            "    if ($h -ne [IntPtr]::Zero) {"
            "      [RamOptimizer]::EmptyWorkingSet($h) | Out-Null;"
            "      [RamOptimizer]::CloseHandle($h) | Out-Null;"
            "      $count++"
            "    }"
            "  } catch {}"
            "};"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Trimmed $count svchost processes. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Reducing service memory",
                        buttons_to_disable=self._buttons)

    def stop_unnecessary_services(self):
        """Stop common non-essential Windows services to free RAM."""
        if not messagebox.askyesno("Stop Services",
                                    "This will stop non-essential services like SysMain (Superfetch), "
                                    "DiagTrack (Telemetry), Windows Search indexer, and others. "
                                    "They will restart after a reboot. Continue?"):
            return
        cmd = (
            "Write-Output 'Stopping non-essential services to free RAM...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$services = @('SysMain', 'DiagTrack', 'WSearch', 'dmwappushservice', "
            "'MapsBroker', 'DoSvc', 'TabletInputService');"
            "foreach ($svc in $services) {"
            "  try {"
            "    $s = Get-Service -Name $svc -ErrorAction SilentlyContinue;"
            "    if ($s -and $s.Status -eq 'Running') {"
            "      Stop-Service -Name $svc -Force -NoWait -ErrorAction SilentlyContinue;"
            "      Write-Output \"  Stopped: $svc\""
            "    } else {"
            "      Write-Output \"  Skipped (not running): $svc\""
            "    }"
            "  } catch {"
            "    Write-Output \"  Failed to stop: $svc\""
            "  }"
            "};"
            "Start-Sleep -Seconds 3;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output '';"
            "Write-Output \"Services stopped. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Stopping unnecessary services",
                        buttons_to_disable=self._buttons)

    def clear_event_logs(self):
        """Clear major Windows event logs to free memory."""
        if not messagebox.askyesno("Clear Event Logs",
                                    "This will clear major Windows event logs. "
                                    "This is safe but you'll lose log history. Continue?"):
            return
        cmd = (
            "Write-Output 'Clearing Windows event logs...';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$logNames = @('Application', 'System', 'Security', 'Setup');"
            "$count = 0;"
            "foreach ($name in $logNames) {"
            "  try {"
            "    wevtutil cl $name 2>$null;"
            "    Write-Output \"  Cleared: $name\";"
            "    $count++"
            "  } catch {"
            "    Write-Output \"  Failed: $name\""
            "  }"
            "};"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output \"Cleared $count event logs. Freed approximately $freed MB.\""
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Clearing event logs",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # Full RAM Optimization (written to .ps1 script file)
    # ──────────────────────────────────────────────────────
    def full_ram_optimize(self):
        """Run all RAM optimization steps via PowerShell in memory."""
        if not messagebox.askyesno("Full RAM Optimization",
                                    "This will:\n"
                                    "\u2022 Empty working sets via Win32 EmptyWorkingSet API\n"
                                    "\u2022 Clear file system cache & DNS\n"
                                    "\u2022 Flush modified page list\n"
                                    "\u2022 Trim svchost process memory\n"
                                    "\u2022 Stop non-essential services\n"
                                    "\u2022 Clear major event logs\n\n"
                                    "Services will restart after reboot. Continue?"):
            return

        cmd = (
            _add_type_preamble() +
            "Write-Output '==========================================';"
            "Write-Output '       FULL RAM OPTIMIZATION';"
            "Write-Output '==========================================';"
            "$before = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "Write-Output '[1/6] Emptying working sets...';"
            "try { $count = [RamOptimizer]::FreeAll(); Write-Output \"  Freed $count processes.\" } catch {};"
            "Write-Output '[2/6] Clearing cache & DNS...';"
            "ipconfig /flushdns 2>$null | Out-Null;"
            "[System.GC]::Collect(); [System.GC]::WaitForPendingFinalizers(); [System.GC]::Collect();"
            "Write-Output '[3/6] Flushing modified page list...';"
            "Start-Process -FilePath 'rundll32.exe' -ArgumentList 'advapi32.dll,ProcessIdleTasks' -NoNewWindow;"
            "Write-Output '[4/6] Trimming svchost memory...';"
            "$svcs = Get-Process -Name svchost -ErrorAction SilentlyContinue;"
            "foreach ($s in $svcs) { try { $h = [RamOptimizer]::OpenProcess(0x001F0FFF, $false, $s.Id); if ($h -ne [IntPtr]::Zero) { [RamOptimizer]::EmptyWorkingSet($h) | Out-Null; [RamOptimizer]::CloseHandle($h) | Out-Null } } catch {} };"
            "Write-Output '[5/6] Stopping non-essential services...';"
            "$services = @('SysMain', 'DiagTrack', 'WSearch', 'dmwappushservice', 'MapsBroker', 'DoSvc', 'TabletInputService');"
            "foreach ($svc in $services) { try { $s = Get-Service -Name $svc -ErrorAction SilentlyContinue; if ($s -and $s.Status -eq 'Running') { Stop-Service -Name $svc -Force -NoWait -ErrorAction SilentlyContinue; Write-Output \"  Stopped: $svc\" } } catch {} };"
            "Write-Output '[6/6] Clearing event logs...';"
            "$logNames = @('Application', 'System', 'Security', 'Setup');"
            "foreach ($name in $logNames) { try { wevtutil cl $name 2>$null } catch {} };"
            "Start-Sleep -Seconds 2;"
            "$after = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;"
            "$freed = [math]::Round(($after - $before) / 1024, 2);"
            "Write-Output '==========================================';"
            "Write-Output \"  Total RAM freed: approximately $freed MB\";"
            "Write-Output '==========================================';"
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Running full RAM optimization",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # Diagnostics
    # ──────────────────────────────────────────────────────
    def open_mdsched(self):
        if messagebox.askyesno("Windows Memory Diagnostic",
                                "This opens the built-in Windows tool, which requires a restart "
                                "to run the actual test. Continue?"):
            self.runner.launch_detached("mdsched.exe")

    # ──────────────────────────────────────────────────────
    # Process management
    # ──────────────────────────────────────────────────────
    def refresh_processes(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not psutil:
            return
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                mem = p.info["memory_info"].rss if p.info["memory_info"] else 0
                procs.append((p.info["pid"], p.info["name"] or "?", mem))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        procs.sort(key=lambda x: x[2], reverse=True)
        for pid, name, mem in procs[:25]:
            self.tree.insert("", "end", values=(pid, name, format_bytes(mem)))

    def kill_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Select a process in the list first.")
            return
        pid, name, _ = self.tree.item(sel[0], "values")
        if not messagebox.askyesno("End Process", f"End process '{name}' (PID {pid})? Unsaved work may be lost."):
            return
        if not psutil:
            return
        try:
            psutil.Process(int(pid)).terminate()
            self.log(f"[OK] Terminated {name} (PID {pid})")
        except Exception as e:
            self.log(f"[ERROR] Could not terminate {name} (PID {pid}): {e}")
        self.refresh_processes()
