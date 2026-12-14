import customtkinter as ctk
from tkinter import messagebox

from utils import CommandRunner


class NetworkTab(ctk.CTkFrame):
    """Network diagnostics and common fixes: full suite of 29 network commands."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._build()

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
        ctk.CTkLabel(self, text="Diagnose and fix common network problems: no internet, slow "
                                  "connections, DNS failures, or adapter issues.",
                     text_color=self.colors["text_secondary"],
                     font=ctk.CTkFont(size=13),
                     wraplength=900).pack(anchor="w", padx=4, pady=(4, 10))

        # Scrollable container for all cards
        scroll = ctk.CTkScrollableFrame(self,
                                         fg_color="transparent",
                                         scrollbar_button_color=self.colors["border"],
                                         scrollbar_button_hover_color=self.colors["text_muted"])
        scroll.pack(fill="both", expand=True)

        # ──────────────────────────────────────────────
        # [1-4] Information / Display
        # ──────────────────────────────────────────────
        info_card = self._make_card(scroll, "Network Information")
        row = self._make_row(info_card)
        self._make_btn(row, "[1] Show Full Network Configuration",
                       command=self.show_full_config).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[2] Show Current IP Addresses",
                       command=self.show_ip_addresses).pack(side="left", padx=(0, 8))
        row = self._make_row(info_card, pady=(4, 14))
        self._make_btn(row, "[3] Show Public IP Address",
                       command=self.show_public_ip).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[4] Show MAC Address",
                       command=self.show_mac_address).pack(side="left")

        # ──────────────────────────────────────────────
        # [5-8] IP & DNS Management
        # ──────────────────────────────────────────────
        ip_dns_card = self._make_card(scroll, "IP & DNS Management")
        row = self._make_row(ip_dns_card)
        self._make_btn(row, "[5] Release IP",
                       command=self.release_ip).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[6] Renew IP",
                       command=self.renew_ip).pack(side="left", padx=(0, 8))
        row = self._make_row(ip_dns_card, pady=(4, 14))
        self._make_btn(row, "[7] Flush DNS",
                       command=self.flush_dns).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[8] Register DNS",
                       command=self.register_dns).pack(side="left")

        # ──────────────────────────────────────────────
        # [9-14] Protocol & Cache Resets
        # ──────────────────────────────────────────────
        proto_card = self._make_card(scroll, "Protocol & Cache")
        row = self._make_row(proto_card)
        self._make_btn(row, "[9] Reset Winsock",
                       command=self.reset_winsock).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[10] Reset TCP/IP",
                       command=self.reset_tcpip).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[11] Clear ARP Cache",
                       command=self.clear_arp_cache).pack(side="left")
        row = self._make_row(proto_card, pady=(4, 14))
        self._make_btn(row, "[12] Display ARP Table",
                       command=self.display_arp_table).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[13] Show Routing Table",
                       command=self.show_routing_table).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[14] Display DNS Cache",
                       command=self.display_dns_cache).pack(side="left")

        # ──────────────────────────────────────────────
        # [15-16] Network Adapters
        # ──────────────────────────────────────────────
        adapter_card = self._make_card(scroll, "Network Adapters")
        row = self._make_row(adapter_card, pady=(4, 14))
        self._make_btn(row, "[15] Show Network Adapters",
                       command=self.show_network_adapters).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[16] Restart Network Adapter",
                       command=self.restart_adapters).pack(side="left")

        # ──────────────────────────────────────────────
        # [17-22] Diagnostics & Connections
        # ──────────────────────────────────────────────
        diag_card = self._make_card(scroll, "Diagnostics & Connections")
        row = self._make_row(diag_card)
        self._make_btn(row, "[17] Ping Google",
                       command=self.ping_google).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[18] Continuous Ping",
                       command=self.continuous_ping).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[19] Trace Route",
                       command=self.trace_route).pack(side="left")
        row = self._make_row(diag_card, pady=(4, 14))
        self._make_btn(row, "[20] Network PathPing",
                       command=self.pathping).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[21] Check Open Connections",
                       command=self.check_open_connections).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[22] Show Listening Ports",
                       command=self.show_listening_ports).pack(side="left")

        # ──────────────────────────────────────────────
        # [23-24] WiFi
        # ──────────────────────────────────────────────
        wifi_card = self._make_card(scroll, "WiFi")
        row = self._make_row(wifi_card, pady=(4, 14))
        self._make_btn(row, "[23] WiFi Profiles",
                       command=self.wifi_profiles).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[24] Show WiFi Password",
                       command=self.show_wifi_password).pack(side="left")

        # ──────────────────────────────────────────────
        # [25-26] Testing
        # ──────────────────────────────────────────────
        test_card = self._make_card(scroll, "Testing")
        row = self._make_row(test_card, pady=(4, 14))
        self._make_btn(row, "[25] Internet Speed Test",
                       command=self.internet_speed_test).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[26] Network Diagnostics",
                       command=self.network_diagnostics).pack(side="left")

        # ──────────────────────────────────────────────
        # [27-29] Reset & System Tools
        # ──────────────────────────────────────────────
        reset_card = self._make_card(scroll, "Reset & System Tools")
        row = self._make_row(reset_card)
        self._make_btn(row, "[27] Reset Complete Network",
                       command=self.full_reset, danger=True).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[28] Open Network and Sharing Center",
                       command=self.open_network_sharing_center).pack(side="left", padx=(0, 8))
        self._make_btn(row, "[29] Open Network Connections",
                       command=self.open_network_connections).pack(side="left")

        note_row = self._make_row(reset_card, pady=(2, 14))
        ctk.CTkLabel(note_row,
                     text="Note: Winsock/TCP-IP reset requires a restart to fully take effect.",
                     text_color=self.colors["text_muted"],
                     font=ctk.CTkFont(size=11)).pack(anchor="w")

    def _exec_cmd(self, cmd, shell_title, use_powershell=False):
        try:
            self.runner.run(cmd, use_powershell=use_powershell,
                            shell_title=shell_title,
                            buttons_to_disable=self._buttons)
        except Exception as e:
            self.log(f"[Network ERROR] Failed to launch '{shell_title}': {e}")

    # ──────────────────────────────────────────────────────
    # [1] Show Full Network Configuration
    # ──────────────────────────────────────────────────────
    def show_full_config(self):
        self._exec_cmd("ipconfig /all", shell_title="Showing full network configuration")

    # ──────────────────────────────────────────────────────
    # [2] Show Current IP Addresses
    # ──────────────────────────────────────────────────────
    def show_ip_addresses(self):
        self.runner.run("ipconfig",
                        shell_title="Showing current IP addresses",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [3] Show Public IP Address
    # ──────────────────────────────────────────────────────
    def show_public_ip(self):
        self.runner.run("nslookup myip.opendns.com resolver1.opendns.com",
                        shell_title="Showing public IP address",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [4] Show MAC Address
    # ──────────────────────────────────────────────────────
    def show_mac_address(self):
        self.runner.run("getmac /v /fo list",
                        shell_title="Showing MAC addresses",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [5] Release IP
    # ──────────────────────────────────────────────────────
    def release_ip(self):
        self.runner.run("ipconfig /release",
                        shell_title="Releasing IP address",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [6] Renew IP
    # ──────────────────────────────────────────────────────
    def renew_ip(self):
        self.runner.run("ipconfig /renew",
                        shell_title="Renewing IP address",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [7] Flush DNS
    # ──────────────────────────────────────────────────────
    def flush_dns(self):
        self.runner.run("ipconfig /flushdns",
                        shell_title="Flushing DNS cache",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [8] Register DNS
    # ──────────────────────────────────────────────────────
    def register_dns(self):
        self.runner.run("ipconfig /registerdns",
                        shell_title="Registering DNS",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [9] Reset Winsock
    # ──────────────────────────────────────────────────────
    def reset_winsock(self):
        if not messagebox.askyesno("Reset Winsock", "This resets the Winsock catalog to fix "
                                                       "connectivity issues after malware or bad "
                                                       "network software. A restart is recommended "
                                                       "afterward. Continue?"):
            return
        self.runner.run("netsh winsock reset",
                        shell_title="Resetting Winsock catalog",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [10] Reset TCP/IP
    # ──────────────────────────────────────────────────────
    def reset_tcpip(self):
        if not messagebox.askyesno("Reset TCP/IP", "This resets the TCP/IP stack to default. A "
                                                      "restart is recommended afterward. Continue?"):
            return
        self.runner.run("netsh int ip reset",
                        shell_title="Resetting TCP/IP stack",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [11] Clear ARP Cache
    # ──────────────────────────────────────────────────────
    def clear_arp_cache(self):
        self.runner.run("netsh interface ip delete arpcache",
                        shell_title="Clearing ARP cache",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [12] Display ARP Table
    # ──────────────────────────────────────────────────────
    def display_arp_table(self):
        self.runner.run("arp -a",
                        shell_title="Displaying ARP table",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [13] Show Routing Table
    # ──────────────────────────────────────────────────────
    def show_routing_table(self):
        self.runner.run("route print",
                        shell_title="Showing routing table",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [14] Display DNS Cache
    # ──────────────────────────────────────────────────────
    def display_dns_cache(self):
        self.runner.run("ipconfig /displaydns",
                        shell_title="Displaying DNS cache",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [15] Show Network Adapters
    # ──────────────────────────────────────────────────────
    def show_network_adapters(self):
        cmd = "Get-NetAdapter | Format-Table -AutoSize Name, Status, MacAddress, LinkSpeed, InterfaceDescription"
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Showing network adapters",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [16] Restart Network Adapter
    # ──────────────────────────────────────────────────────
    def restart_adapters(self):
        if not messagebox.askyesno("Restart Adapters", "This briefly disables and re-enables all "
                                                          "network adapters, disconnecting you for "
                                                          "a few seconds. Continue?"):
            return
        cmd = ("Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | ForEach-Object { "
               "Write-Output \"Restarting $($_.Name)\"; Disable-NetAdapter -Name $_.Name "
               "-Confirm:$false; Start-Sleep -Seconds 2; Enable-NetAdapter -Name $_.Name "
               "-Confirm:$false }")
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Restarting network adapters",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [17] Ping Google
    # ──────────────────────────────────────────────────────
    def ping_google(self):
        self.runner.run("ping -n 4 google.com",
                        shell_title="Pinging Google",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [18] Continuous Ping
    # ──────────────────────────────────────────────────────
    def continuous_ping(self):
        self.runner.run("ping -n 20 google.com",
                        shell_title="Continuous ping to Google (20 packets)",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [19] Trace Route
    # ──────────────────────────────────────────────────────
    def trace_route(self):
        self.runner.run("tracert google.com",
                        shell_title="Tracing route to Google",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [20] Network PathPing
    # ──────────────────────────────────────────────────────
    def pathping(self):
        self.runner.run("pathping -n -q 5 google.com",
                        shell_title="Running PathPing to Google",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [21] Check Open Connections
    # ──────────────────────────────────────────────────────
    def check_open_connections(self):
        self.runner.run("netstat -an",
                        shell_title="Checking open connections",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [22] Show Listening Ports
    # ──────────────────────────────────────────────────────
    def show_listening_ports(self):
        self.runner.run("netstat -an | findstr LISTENING",
                        shell_title="Showing listening ports",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [23] WiFi Profiles
    # ──────────────────────────────────────────────────────
    def wifi_profiles(self):
        self.runner.run("netsh wlan show profiles",
                        shell_title="Showing WiFi profiles",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [24] Show WiFi Password
    # ──────────────────────────────────────────────────────
    def show_wifi_password(self):
        cmd = ("netsh wlan show profiles | findstr \"All User Profile\" && "
               "echo. && echo --- Showing passwords for each profile --- && "
               "for /f \"tokens=2 delims=:\" %i in "
               "('netsh wlan show profiles ^| findstr \"All User Profile\"') "
               "do @netsh wlan show profile name=%i key=clear | findstr "
               "\"Profile\\|Key Content\"")
        self.runner.run(cmd,
                        shell_title="Showing WiFi passwords",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [25] Internet Speed Test
    # ──────────────────────────────────────────────────────
    def internet_speed_test(self):
        cmd = (
            "Write-Output '=== Internet Speed Test ===';"
            "Write-Output '';"

            # ── Download test (25 MB from Cloudflare) ──
            "Write-Output 'Testing download speed (25 MB from Cloudflare)...';"
            "$dlFile = Join-Path $env:TEMP 'speedtest_dl.tmp';"
            "try {"
            "  $start = Get-Date;"
            "  Invoke-WebRequest -Uri 'https://speed.cloudflare.com/__down?bytes=26214400' "
            "-OutFile $dlFile -UseBasicParsing;"
            "  $end = Get-Date;"
            "  $duration = ($end - $start).TotalSeconds;"
            "  $sizeMB = (Get-Item $dlFile).Length / 1MB;"
            "  $dlSpeed = [math]::Round($sizeMB / $duration * 8, 2);"
            "  Write-Output \"Downloaded $([math]::Round($sizeMB,2)) MB in "
            "$([math]::Round($duration,2)) seconds\";"
            "  Write-Output \"Download Speed: $dlSpeed Mbps\";"
            "  Remove-Item $dlFile -Force -ErrorAction SilentlyContinue"
            "} catch {"
            "  Write-Output \"Download test failed: $_\""
            "};"
            "Write-Output '';"

            # ── Upload test (5 MB to Cloudflare) ──
            "Write-Output 'Testing upload speed (5 MB to Cloudflare)...';"
            "try {"
            "  $upData = New-Object byte[] 5242880;"
            "  $start = Get-Date;"
            "  Invoke-WebRequest -Uri 'https://speed.cloudflare.com/__up' "
            "-Method POST -Body $upData -UseBasicParsing | Out-Null;"
            "  $end = Get-Date;"
            "  $duration = ($end - $start).TotalSeconds;"
            "  $ulSpeed = [math]::Round(5 / $duration * 8, 2);"
            "  Write-Output \"Uploaded 5 MB in $([math]::Round($duration,2)) seconds\";"
            "  Write-Output \"Upload Speed: $ulSpeed Mbps\""
            "} catch {"
            "  Write-Output \"Upload test failed: $_\""
            "};"
            "Write-Output '';"
            "Write-Output '=== Speed Test Complete ==='"
        )
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Running internet speed test",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [26] Network Diagnostics
    # ──────────────────────────────────────────────────────
    def network_diagnostics(self):
        cmd = ("Write-Output '=== Network Diagnostics ===';"
               "Write-Output '--- DNS Resolution ---';"
               "Resolve-DnsName google.com -ErrorAction SilentlyContinue | Format-Table;"
               "Write-Output '--- Gateway Ping ---';"
               "$gw = (Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
               "Select-Object -First 1).NextHop;"
               "if ($gw) { ping -n 2 $gw } else { Write-Output 'No default gateway found' };"
               "Write-Output '--- Internet Ping ---';"
               "ping -n 2 8.8.8.8;"
               "Write-Output '--- DNS Ping ---';"
               "ping -n 2 google.com;"
               "Write-Output '--- Adapter Status ---';"
               "Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize")
        self.runner.run(cmd, use_powershell=True,
                        shell_title="Running network diagnostics",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [27] Reset Complete Network
    # ──────────────────────────────────────────────────────
    def full_reset(self):
        if not messagebox.askyesno("Full Network Reset",
                                    "This runs DNS flush, Winsock reset, TCP/IP reset, and restarts "
                                    "your adapters. A PC restart afterward is strongly recommended. "
                                    "Continue?"):
            return
        cmd = ("ipconfig /flushdns && netsh winsock reset && netsh int ip reset && "
               "powershell -NoProfile -ExecutionPolicy Bypass -Command \""
               "Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | ForEach-Object { "
               "Write-Output 'Restarting ' + $_.Name; Disable-NetAdapter -Name $_.Name "
               "-Confirm:$false; Start-Sleep -Seconds 2; Enable-NetAdapter -Name $_.Name "
               "-Confirm:$false }\"")
        self.runner.run(cmd, shell_title="Running full network reset (DNS flush + Winsock + TCP/IP + adapter restart)",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [28] Open Network and Sharing Center
    # ──────────────────────────────────────────────────────
    def open_network_sharing_center(self):
        self.runner.run("start control.exe /name Microsoft.NetworkAndSharingCenter",
                        shell_title="Opening Network and Sharing Center",
                        buttons_to_disable=self._buttons)

    # ──────────────────────────────────────────────────────
    # [29] Open Network Connections
    # ──────────────────────────────────────────────────────
    def open_network_connections(self):
        self.runner.launch_detached("ncpa.cpl")
