# Sysfus Toolkit

A Windows desktop GUI for common system maintenance and repair tasks:

- 💽 **Disk & Storage** — space remaining/used for all mounted drives, SMART/health status, TRIM, chkdsk, Disk Cleanup, and defragmentation
- ⚡ **Battery** — charge, design/full-charge capacity, estimated health, cycle/runtime data, and conservative power-plan optimization
- 🖥 **System Info** — CPU/GPU temperatures when exposed by Windows or NVIDIA tools, plus OS-install and BIOS-date estimates
- 🚀 **SSD Details & Speed** — physical-drive firmware, bus, health counters, and Windows sequential read-speed testing
- 🧠 **RAM** — live usage, installed module info, Windows Memory Diagnostic, kill memory-hungry processes
- 🗄 **Windows File Repair** — System File Checker (SFC), DISM component-store repair, and filesystem error scan
- 🧹 **Cleanup & Bloatware** — scan/delete temp & cache files, empty Recycle Bin, remove preinstalled bloatware apps
- 🔌 **USB / External Drives** — detect removable drives, scan/repair corrupted pendrives & external HDDs, format as a last resort
- 🌐 **Network** — adapter info, connectivity test, DNS flush, Winsock/TCP-IP reset, adapter restart, Wi-Fi scan
- 🛡 **Malware & Digital ID Protection** — links to VirusTotal, browser privacy tests, Have I Been Pwned, TAFCOP, and the national cybercrime reporting portal

All actions run Windows' own built-in tools under the hood (`chkdsk`, `sfc`,
`DISM`, `netsh`, `ipconfig`, PowerShell cmdlets like `Get-PhysicalDisk` and
`Remove-AppxPackage`) — nothing is downloaded or installed, and every
destructive action asks for confirmation first.

## Requirements

- **Windows 10 or 11** (most features rely on Windows-only tools)
- **Python 3.9+**
- The `psutil` package

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

**Run it as Administrator** (right-click `main.py`'s shortcut → "Run as
administrator", or launch a terminal as admin and run the command above).
Most repair actions — chkdsk /f, SFC, DISM, Winsock/TCP-IP reset, adapter
restart — silently fail without elevated privileges. If you forget, the app
shows a "Restart as Admin" button in the top bar.

## Project structure

```
sysfix/
├── main.py                # App window, tabs, shared activity log
├── utils.py                # Admin check, threaded command runner
├── requirements.txt
└── tabs/
    ├── storage_tab.py       # Disk space, drive health, TRIM, chkdsk, SSD details and speed test
    ├── battery_tab.py        # Battery health and power-plan controls
    ├── ram_tab.py            # RAM usage, modules, diagnostic, process list
    ├── disk_tab.py            # Legacy module retained for compatibility
    ├── cleanup_tab.py          # Temp files + bloatware removal
    ├── usb_tab.py               # Removable drive scan/repair/format
    └── network_tab.py           # Connectivity + network resets
```

## Notes & safety

- Every irreversible action (deleting files, removing apps, formatting a
  drive) shows a confirmation dialog first. **Formatting requires typing the
  drive letter to confirm.**
- `chkdsk /f` on your system (boot) drive can't run while Windows is using
  it — the app auto-answers "yes" to schedule the check for your next
  restart.
- Winsock reset, TCP/IP reset, and DISM/SFC repairs work best followed by a
  restart.
- Windows does not normally store the laptop purchase date. System Info shows
  Windows installation and BIOS release dates as labeled estimates; thermal
  readings also depend on firmware or vendor tools exposing sensors.
- Bloatware removal only uninstalls the app for your current Windows user
  account (via `Remove-AppxPackage`) — it can be reinstalled anytime from
  the Microsoft Store if you change your mind.
- The bundled "common bloatware" list only includes preinstalled consumer
  apps (Xbox extras, Bing widgets, Candy Crush, etc.) — nothing essential to
  Windows itself. You can also list *all* installed apps and choose exactly
  which ones to remove.

## Packaging as a standalone .exe (optional)

If you want to hand this to someone without Python installed:

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name SysFixToolkit main.py
```

The executable will be created in `dist/SysFixToolkit.exe`. Because it needs
admin rights, consider adding a manifest (`--uac-admin` flag in PyInstaller)
so Windows prompts for elevation automatically on launch:

```bash
pyinstaller --noconfirm --onefile --windowed --uac-admin --name SysFixToolkit main.py
```
