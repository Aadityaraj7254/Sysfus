"""
utils.py - Shared helpers for Sysfus Toolkit
Handles: admin privilege checks, running shell/PowerShell commands on a
background thread (so the GUI never freezes), and streaming their output
into the shared on-screen console log.
"""

import ctypes
import os
import subprocess
import sys
import threading


def is_admin() -> bool:
    """Return True if the current process has Windows administrator rights."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        # Not on Windows / ctypes call failed - assume not admin
        return False


def relaunch_as_admin():
    """Re-launch this same script elevated (triggers the Windows UAC prompt)."""
    try:
        params = " ".join(f'"{a}"' for a in sys.argv)
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, None, 1
        )
        sys.exit(0)
    except Exception as e:
        raise RuntimeError(f"Could not relaunch as admin: {e}")


def format_bytes(n: float) -> str:
    """Human readable byte size, e.g. 1536 -> '1.5 KB'."""
    if n is None:
        return "N/A"
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if abs(n) < 1024.0:
            return f"{n:3.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} EB"


class CommandRunner:
    """
    Runs shell / PowerShell commands on a background thread and streams
    their stdout+stderr, line by line, into a callback that is safe to
    update Tk widgets (caller is responsible for marshalling to the
    Tk main thread via `root.after`, which each tab does).
    """

    def __init__(self, log_callback, done_callback=None):
        """
        log_callback(line: str)          -> called for every output line
        done_callback(returncode: int)   -> called once the process exits
        """
        self.log_callback = log_callback
        self.done_callback = done_callback
        self._proc = None
        self._thread = None
        self._running = False
        self._stopped = False

    @property
    def is_running(self):
        return self._running

    def stop(self):
        """Kill the running subprocess and its child processes."""
        if not self._running or not self._proc:
            return
        self._stopped = True
        try:
            # Kill entire process tree on Windows
            pid = self._proc.pid
            subprocess.Popen(
                f"taskkill /T /F /PID {pid}",
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            try:
                self._proc.kill()
            except Exception:
                pass
        self.log_callback("\n[STOPPED] Task terminated by user.\n")

    def run(self, command, use_powershell=False, shell_title=None,
            buttons_to_disable=None):
        """
        Launch `command` (a string) asynchronously.
        If use_powershell=True, wraps command so it runs inside PowerShell
        (needed for cmdlets like Get-PhysicalDisk, Remove-AppxPackage, etc.)

        buttons_to_disable: optional list of CTkButton widgets to disable
        while the command is running, then re-enable when done.
        """
        if shell_title:
            self.log_callback(f"\n>>> {shell_title}")
        self.log_callback(f"$ {command}\n")

        # Disable buttons
        if buttons_to_disable:
            for btn in buttons_to_disable:
                try:
                    btn.configure(state="disabled")
                except Exception:
                    pass

        self._running = True
        self._stopped = False

        def target():
            try:
                if use_powershell:
                    full_cmd = [
                        "powershell.exe",
                        "-NoProfile",
                        "-ExecutionPolicy", "Bypass",
                        "-Command", command,
                    ]
                    self._proc = subprocess.Popen(
                        full_cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        bufsize=1,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                else:
                    self._proc = subprocess.Popen(
                        command,
                        shell=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        bufsize=1,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )

                for line in iter(self._proc.stdout.readline, ""):
                    if line:
                        try:
                            self.log_callback(line.rstrip("\n"))
                        except Exception:
                            pass
                try:
                    self._proc.stdout.close()
                except Exception:
                    pass
                rc = self._proc.wait()
                if not self._stopped:
                    try:
                        self.log_callback(f"\n[process exited with code {rc}]\n")
                    except Exception:
                        pass
                if self.done_callback:
                    try:
                        self.done_callback(rc)
                    except Exception:
                        pass
            except FileNotFoundError as e:
                if not self._stopped:
                    try:
                        self.log_callback(f"[ERROR] Command not found: {e}")
                    except Exception:
                        pass
                if self.done_callback:
                    try:
                        self.done_callback(-1)
                    except Exception:
                        pass
            except Exception as e:
                if not self._stopped:
                    try:
                        self.log_callback(f"[ERROR] {e}")
                    except Exception:
                        pass
                if self.done_callback:
                    try:
                        self.done_callback(-1)
                    except Exception:
                        pass
            finally:
                self._running = False
                self._proc = None
                # Re-enable buttons on main thread
                if buttons_to_disable:
                    for btn in buttons_to_disable:
                        try:
                            btn.configure(state="normal")
                        except Exception:
                            pass

        self._thread = threading.Thread(target=target, daemon=True)
        self._thread.start()

    def launch_detached(self, command):
        """Fire-and-forget launch of a native GUI tool (e.g. mdsched.exe)."""
        try:
            os.startfile(command)
            self.log_callback(f"[launched] {command}")
        except Exception as e:
            self.log_callback(f"[ERROR] Could not launch {command}: {e}")


IS_WINDOWS = sys.platform.startswith("win")
