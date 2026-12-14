import json
import subprocess
import threading
import customtkinter as ctk
from tkinter import messagebox

from utils import CommandRunner


def _run_ps(command):
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", command], capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout.strip()
    except Exception:
        return ""


class BatteryTab(ctk.CTkFrame):
    """Battery health information and conservative Windows power controls."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._build()
        self.after(300, self.refresh)

    def _card(self, title):
        card = ctk.CTkFrame(self._content, fg_color=self.colors["bg_card"],
                            corner_radius=12, border_width=1,
                            border_color=self.colors["border"])
        card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(card, text=title,
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=self.colors["text_primary"]).pack(
                         anchor="w", padx=18, pady=(14, 6))
        return card

    def _button(self, parent, text, command):
        w = max(140, len(text) * 8 + 24)
        button = ctk.CTkButton(parent, text=text, command=command,
                               fg_color=self.colors["accent"],
                               hover_color=self.colors["accent_hover"],
                               font=ctk.CTkFont(size=12),
                               width=w, height=36, corner_radius=8)
        button.pack(side="left", padx=(0, 10))
        self._buttons.append(button)

    def _build(self):
        self._content = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._content.pack(fill="both", expand=True)
        ctk.CTkLabel(self._content, text="Battery data is provided by Windows and may be unavailable on desktop PCs or unsupported firmware.",
                     text_color=self.colors["text_secondary"], wraplength=900).pack(
                         anchor="w", padx=4, pady=(4, 10))

        info = self._card("Battery Health")
        grid = ctk.CTkFrame(info, fg_color="transparent")
        grid.pack(fill="x", padx=16, pady=(2, 12))
        fields = [("status", "Status"), ("charge", "Current Charge"),
                  ("design", "Design Capacity"), ("full", "Full Charge Capacity"),
                  ("health", "Estimated Health"), ("voltage", "Voltage"),
                  ("cycles", "Cycle Count"), ("runtime", "Estimated Runtime")]
        self._values = {}
        for row, (key, label) in enumerate(fields):
            ctk.CTkLabel(grid, text=label, width=180, anchor="w",
                         text_color=self.colors["text_secondary"]).grid(
                             row=row, column=0, sticky="w", pady=2)
            value = ctk.CTkLabel(grid, text="Scanning...", anchor="w",
                                 text_color=self.colors["text_primary"])
            value.grid(row=row, column=1, sticky="w", pady=2)
            self._values[key] = value

        actions = self._card("Battery Usage")
        ctk.CTkLabel(actions, text="Apply a balanced plan with shorter display and sleep timeouts while on battery.",
                     text_color=self.colors["text_secondary"], wraplength=860).pack(
                         anchor="w", padx=16)
        row = ctk.CTkFrame(actions, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(8, 14))
        self._button(row, "Refresh Battery Details", self.refresh)
        self._button(row, "Optimize Battery Usage", self.optimize)
        self._button(row, "Show Power Plans", self.show_power_plans)

    def refresh(self):
        try:
            self.log("[Battery] Reading battery health and power status...")
            command = ("$b=Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue; "
                   "$s=Get-CimInstance -Namespace root/wmi -Class BatteryStaticData -ErrorAction SilentlyContinue; "
                   "$d=Get-CimInstance -Namespace root/wmi -Class BatteryFullChargedCapacity -ErrorAction SilentlyContinue; "
                   "$c=Get-CimInstance -Namespace root/wmi -Class BatteryStatus -ErrorAction SilentlyContinue; "
                   "if ($b) { [pscustomobject]@{Status=$b.Status;Charge=$b.EstimatedChargeRemaining; "
                   "Design=($s.DesignedCapacity | Select-Object -First 1); "
                   "Full=($d.FullChargedCapacity | Select-Object -First 1); "
                   "Voltage=($c.Voltage | Select-Object -First 1);Runtime=$b.EstimatedRunTime; "
                   "Cycles=($c.CycleCount | Select-Object -First 1)} | ConvertTo-Json -Compress }")

            def _worker():
                try:
                    raw = _run_ps(command)
                    try:
                        data = json.loads(raw)
                    except (json.JSONDecodeError, TypeError):
                        data = {}

                    def value(key):
                        result = data.get(key)
                        return "Unavailable" if result in (None, "") else str(result)

                    design = data.get("Design")
                    full = data.get("Full")
                    if design and full:
                        try:
                            health = f"{(float(full) / float(design) * 100):.1f}%"
                        except Exception:
                            health = "Unavailable"
                    else:
                        health = "Unavailable"
                    values = {
                        "status": value("Status"),
                        "charge": f"{value('Charge')}%",
                        "design": f"{value('Design')} mWh",
                        "full": f"{value('Full')} mWh",
                        "health": health,
                        "voltage": f"{value('Voltage')} mV",
                        "cycles": value("Cycles"),
                        "runtime": f"{value('Runtime')} minutes",
                    }
                    self.after(0, lambda: [self._values[key].configure(text=text)
                                           for key, text in values.items() if key in self._values])
                    self.log("[Battery] Battery details refresh complete.")
                except Exception as e:
                    self.log(f"[Battery ERROR] Refresh worker failed: {e}")

            threading.Thread(target=_worker, daemon=True).start()
        except Exception as e:
            self.log(f"[Battery ERROR] Could not start refresh: {e}")

    def optimize(self):
        try:
            if not messagebox.askyesno("Optimize Battery Usage",
                                       "Set the Power Saver plan and shorten battery display/sleep timeouts?"):
                return
            command = ("powercfg /setactive a1841308-3541-4fab-bc81-f71556f20b4a && "
                       "powercfg /change monitor-timeout-dc 5 && "
                       "powercfg /change standby-timeout-dc 15 && "
                       "powercfg /change hibernate-timeout-dc 30")
            self.runner.run(command, shell_title="Optimizing battery power settings",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Battery ERROR] Could not optimize battery settings: {e}")

    def show_power_plans(self):
        try:
            self.runner.run("powercfg /list", shell_title="Listing Windows power plans",
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Battery ERROR] Could not list power plans: {e}")