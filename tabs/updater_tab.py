"""
updater_tab.py - Software Updater for Sysfus Toolkit

Scans all installed software using `winget list`, identifies apps with
available updates via `winget upgrade`, and lets the user selectively
update individual apps through the GUI.
"""

import re
import threading
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from utils import CommandRunner


class UpdaterTab(ctk.CTkFrame):
    """Scan installed software and update selected apps via winget."""

    def __init__(self, parent, log, colors):
        super().__init__(parent, fg_color="transparent")
        self.log = log
        self.colors = colors
        self.runner = CommandRunner(self.log)
        self._buttons = []
        self._app_rows = {}       # id -> {frame, checkbox_var, name, version, available, winget_id}
        self._updatable = {}      # winget_id -> row info for apps with updates
        self._all_apps = []       # full list for filtering
        self._select_all_var = tk.BooleanVar(value=False)
        self._render_generation = 0
        self._build()

    # ── Helpers ────────────────────────────────────────────────────────────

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

    def _disable_buttons(self):
        for btn in self._buttons:
            try:
                btn.configure(state="disabled")
            except Exception:
                pass

    def _enable_buttons(self):
        for btn in self._buttons:
            try:
                btn.configure(state="normal")
            except Exception:
                pass

    def _set_status(self, text, color):
        """Update the status label safely from worker or UI threads."""
        self.after(0, lambda: self.status_label.configure(
            text=text, text_color=color))

    def _finish_scan(self):
        self.after(0, self._enable_buttons)

    # ── UI Build ──────────────────────────────────────────────────────────

    def _build(self):
        # Description
        ctk.CTkLabel(
            self,
            text="Scan for installed software and available updates using Windows Package Manager (winget). "
                 "Select the apps you want to update, then click Update Selected.",
            text_color=self.colors["text_secondary"],
            font=ctk.CTkFont(size=13),
            wraplength=1000,
        ).pack(anchor="w", padx=4, pady=(4, 10))

        # ── Top bar: search + buttons ─────────────────────────────────
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", pady=(0, 8))

        # Buttons
        btn_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        btn_frame.pack(fill="x")

        self._make_btn(btn_frame, "⟳  Scan for Updates",
                       command=self._scan_updates).pack(side="left", padx=(0, 8))
        self._make_btn(btn_frame, "📋  List All Installed",
                       command=self._scan_all_installed).pack(side="left", padx=(0, 8))
        self._make_btn(btn_frame, "⬆  Update Selected",
                       command=self._update_selected, danger=False).pack(side="left", padx=(0, 8))
        self._make_btn(btn_frame, "⬆  Update All",
                       command=self._update_all, danger=True).pack(side="left")
        self._make_btn(btn_frame, "🗑  Uninstall Selected",
                   command=self._uninstall_selected, danger=True).pack(side="left")

        # ── Column header ─────────────────────────────────────────────
        header_card = ctk.CTkFrame(self, fg_color=self.colors["bg_card"],
                                   corner_radius=10, height=38)
        header_card.pack(fill="x", pady=(0, 2))
        header_card.pack_propagate(False)

        header_inner = ctk.CTkFrame(header_card, fg_color="transparent")
        header_inner.pack(fill="both", expand=True, padx=16, pady=0)

        # Select all checkbox
        self._select_all_cb = ctk.CTkCheckBox(
            header_inner, text="",
            variable=self._select_all_var,
            command=self._toggle_select_all,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            border_color=self.colors["border"],
            checkmark_color="#ffffff",
            corner_radius=4,
            width=24,
        )
        self._select_all_cb.pack(side="left", padx=(0, 8))

        for text, w in [("Application", 320), ("Installed Ver.", 140),
                        ("Available Ver.", 140), ("Source", 100), ("Status", 100)]:
            ctk.CTkLabel(
                header_inner, text=text, width=w, anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=self.colors["text_secondary"],
            ).pack(side="left", padx=(0, 4))

        # ── Scrollable app list ───────────────────────────────────────
        self.app_list_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=self.colors["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"],
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["text_muted"],
        )
        self.app_list_frame.pack(fill="both", expand=True, pady=(0, 6))

        # ── Status bar ────────────────────────────────────────────────
        self.status_label = ctk.CTkLabel(
            self, text="Click 'Scan for Updates' to check for available software updates.",
            font=ctk.CTkFont(size=12),
            text_color=self.colors["text_muted"],
        )
        self.status_label.pack(anchor="w", padx=4, pady=(2, 4))

    # ── List rendering ────────────────────────────────────────────────────

    def _clear_app_list(self):
        self._render_generation += 1
        for widget in self.app_list_frame.winfo_children():
            widget.destroy()
        self._app_rows.clear()
        self._all_apps.clear()
        self._updatable.clear()
        self._select_all_var.set(False)

    def _add_app_row(self, name, installed_ver, available_ver, source, winget_id):
        """Add one app row to the scrollable list."""
        has_update = bool(
            available_ver and available_ver != "—" and
            available_ver != installed_ver
        )

        row_idx = len(self._app_rows)
        row = ctk.CTkFrame(self.app_list_frame, fg_color="transparent", height=36)
        row.pack(fill="x", padx=8, pady=1)
        row.pack_propagate(False)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=8, pady=0)

        # Checkbox
        var = tk.BooleanVar(value=has_update)
        cb = ctk.CTkCheckBox(
            inner, text="", variable=var,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            border_color=self.colors["border"],
            checkmark_color="#ffffff",
            corner_radius=4,
            width=24,
        )
        cb.pack(side="left", padx=(0, 8))

        # App name
        name_lbl = ctk.CTkLabel(
            inner, text=name, width=320, anchor="w",
            font=ctk.CTkFont(size=12),
            text_color=self.colors["text_primary"],
        )
        name_lbl.pack(side="left", padx=(0, 4))

        # Installed version
        ctk.CTkLabel(
            inner, text=installed_ver or "—", width=140, anchor="w",
            font=ctk.CTkFont(size=11),
            text_color=self.colors["text_muted"],
        ).pack(side="left", padx=(0, 4))

        # Available version
        avail_color = self.colors["success"] if has_update else self.colors["text_muted"]
        ctk.CTkLabel(
            inner, text=available_ver or "—", width=140, anchor="w",
            font=ctk.CTkFont(size=11, weight="bold" if has_update else "normal"),
            text_color=avail_color,
        ).pack(side="left", padx=(0, 4))

        # Source
        ctk.CTkLabel(
            inner, text=source or "—", width=100, anchor="w",
            font=ctk.CTkFont(size=11),
            text_color=self.colors["text_muted"],
        ).pack(side="left", padx=(0, 4))

        # Status badge
        if has_update:
            status_text = "Update ↑"
            status_fg = self.colors["warning"]
        else:
            status_text = "Up to date"
            status_fg = self.colors["text_muted"]

        ctk.CTkLabel(
            inner, text=status_text, width=100, anchor="w",
            font=ctk.CTkFont(size=11, weight="bold" if has_update else "normal"),
            text_color=status_fg,
        ).pack(side="left")

        # Alternate row shading
        if row_idx % 2 == 0:
            row.configure(fg_color=self.colors["bg_card"])
        else:
            row.configure(fg_color=self.colors["bg_card_hover"])

        row_info = {
            "frame": row,
            "inner": inner,
            "var": var,
            "name": name,
            "installed_ver": installed_ver,
            "available_ver": available_ver,
            "source": source,
            "winget_id": winget_id,
            "has_update": has_update,
        }
        self._app_rows[winget_id or f"_row_{row_idx}"] = row_info
        self._all_apps.append(row_info)

        if has_update:
            self._updatable[winget_id] = row_info

    def _render_apps(self, apps, status_text):
        """Add rows in small batches so a large list does not freeze Tk."""
        batch_size = 25
        generation = self._render_generation

        def render_batch(start):
            if generation != self._render_generation:
                return
            for app in apps[start:start + batch_size]:
                self._add_app_row(
                    name=app["name"], installed_ver=app["version"],
                    available_ver=app.get("available", ""),
                    source=app.get("source", ""), winget_id=app["id"])
            rendered = min(start + batch_size, len(apps))
            self.status_label.configure(
                text=f"Loading software list… {rendered}/{len(apps)}",
                text_color=self.colors["warning"])
            if rendered < len(apps):
                self.after(10, lambda: render_batch(rendered))
            else:
                self.status_label.configure(text=status_text,
                                             text_color=self.colors["success"])
                self.log(f"[Software Updater] Rendered {len(apps)} application(s).")
                self._enable_buttons()

        render_batch(0)

    def _append_new_apps(self, apps, rendered_ids):
        """Render only newly parsed rows from a streaming winget scan."""
        for app in apps:
            app_id = app.get("id") or app.get("name")
            if app_id in rendered_ids:
                continue
            rendered_ids.add(app_id)
            self._add_app_row(
                name=app["name"], installed_ver=app["version"],
                available_ver=app.get("available", ""),
                source=app.get("source", ""), winget_id=app.get("id", ""))

    # ── Parsing winget output ─────────────────────────────────────────────

    def _parse_winget_table(self, text, expect_available=False):
        """
        Parse the table output from `winget list` or `winget upgrade`.
        Winget outputs fixed-width columns. We find the header line with dashes
        to figure out column positions.
        """
        lines = text.strip().splitlines()
        results = []

        separator_index = next(
            (index for index, line in enumerate(lines)
             if re.match(r"^\s*-{3,}", line)), None)
        if separator_index is None:
            return results

        header = lines[separator_index - 1] if separator_index else ""
        starts = [match.start() for match in re.finditer(r"\S+", header)]
        if len(starts) < 3:
            return results

        # Redirected winget output wraps long names and IDs. Parse by the
        # separator's fixed column boundaries and join continuation lines.
        widths = [starts[index + 1] - starts[index]
                  for index in range(len(starts) - 1)] + [None]
        fields = None

        def finish_row(row_fields):
            if not row_fields or len(row_fields) < 3:
                return
            name, winget_id, version = row_fields[:3]
            available = row_fields[3] if len(row_fields) > 3 else ""
            source = row_fields[4] if len(row_fields) > 4 else ""
            if not name or not winget_id or not version:
                return
            if expect_available and not available:
                return
            results.append({"name": name, "id": winget_id,
                            "version": version, "available": available,
                            "source": source})

        for line in lines[separator_index + 1:]:
            stripped = line.strip()
            if (not stripped or stripped.startswith(('|', '/', '\\')) or
                    'upgrades available' in stripped.lower()):
                continue
            columns = []
            for index, start in enumerate(starts):
                end = starts[index + 1] if index + 1 < len(starts) else len(line)
                columns.append(line[start:end].strip() if start < len(line) else "")
            if columns[0]:
                finish_row(fields)
                fields = columns
            elif fields:
                for index, value in enumerate(columns):
                    if value:
                        fields[index] = f"{fields[index]} {value}".strip()
        finish_row(fields)

        return results

    # ── Scan actions ──────────────────────────────────────────────────────

    def _scan_updates(self):
        """Use winget upgrade to find apps with available updates."""
        self._disable_buttons()
        self._clear_app_list()
        self.status_label.configure(
            text="⏳  Scanning for available updates… (this may take a moment)",
            text_color=self.colors["warning"],
        )
        self.log("[Software Updater] Scanning for available updates via winget...")

        def _worker():
            try:
                import subprocess
                proc = subprocess.run(
                    ["winget", "list", "--upgrade-available", "--include-unknown",
                     "--accept-source-agreements", "--disable-interactivity"],
                    capture_output=True, text=True, timeout=120,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                output = proc.stdout or ""
                stderr = proc.stderr or ""

                combined_output = f"{output}\n{stderr}"
                if "not recognized" in combined_output.lower():
                    self.log("[ERROR] winget is not installed or not in PATH. "
                             "Please install App Installer from the Microsoft Store.")
                    self._set_status("❌  winget not found. Install 'App Installer' from Microsoft Store.", self.colors["danger"])
                    self._finish_scan()
                    return

                apps = self._parse_winget_table(output, expect_available=True)
                self.log(f"[Software Updater] Parsed {len(apps)} update row(s).")

                if not apps:
                    self.log("[INFO] No updates available, or winget produced no parsable output.")
                    self.log(f"[DEBUG] winget stdout:\n{output[:1000]}")
                    self._set_status("✅  All software is up to date!", self.colors["success"])
                    self._finish_scan()
                    return

                # Populate UI from main thread
                def _populate():
                    self._render_apps(
                        apps,
                        f"✅  Found {len(apps)} update(s) available.")
                    self.log(f"[Software Updater] Found {len(apps)} update(s) available "
                             f"out of {len(apps)} app(s) scanned.")

                self.after(0, _populate)

            except FileNotFoundError:
                self.log("[ERROR] winget command not found. Please install App Installer "
                         "from the Microsoft Store.")
                self._set_status("❌  winget not found. Install 'App Installer' from Microsoft Store.", self.colors["danger"])
                self._finish_scan()
            except subprocess.TimeoutExpired:
                self.log("[ERROR] winget timed out. Try again.")
                self._set_status("❌  Scan timed out. Please try again.", self.colors["danger"])
                self._finish_scan()
            except Exception as e:
                self.log(f"[ERROR] {e}")
                self._set_status(f"❌  Error: {e}", self.colors["danger"])
                self._finish_scan()

        threading.Thread(target=_worker, daemon=True).start()

    def _scan_all_installed(self):
        """Use winget list to show all installed software."""
        self._disable_buttons()
        self._clear_app_list()
        self.status_label.configure(
            text="⏳  Listing all installed software… (this may take a moment)",
            text_color=self.colors["warning"],
        )
        self.log("[Software Updater] Listing all installed software via winget...")

        def _worker():
            try:
                import subprocess
                proc = subprocess.run(
                    ["winget", "list", "--accept-source-agreements",
                     "--disable-interactivity"],
                    capture_output=True, text=True, timeout=120,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                output = proc.stdout or ""
                if output:
                    self.log(f"[Software Updater] winget returned {len(output.splitlines())} output lines.")

                apps = self._parse_winget_table(output, expect_available=False)
                self.log(f"[Software Updater] Parsed {len(apps)} installed application row(s).")

                if not apps:
                    self.log("[INFO] No software found or winget produced no parsable output.")
                    self.log(f"[DEBUG] winget stdout:\n{output[:1000]}")
                    self._set_status("⚠  No installed software detected.", self.colors["warning"])
                    self._finish_scan()
                    return

                def _populate():
                    self._render_apps(
                        apps,
                        f"✅  Found {len(apps)} installed application(s). "
                        "Use 'Scan for Updates' to check for available updates.")

                self.after(0, _populate)

            except FileNotFoundError:
                self.log("[ERROR] winget command not found.")
                self._set_status("❌  winget not found. Install 'App Installer' from Microsoft Store.", self.colors["danger"])
                self._finish_scan()
            except subprocess.TimeoutExpired:
                self.log("[ERROR] winget timed out while listing installed software.")
                self._set_status("❌  Listing timed out. Please try again.", self.colors["danger"])
                self._finish_scan()
            except Exception as e:
                self.log(f"[ERROR] {e}")
                self._set_status(f"❌  Error: {e}", self.colors["danger"])
                self._finish_scan()

        threading.Thread(target=_worker, daemon=True).start()

    # ── Update actions ────────────────────────────────────────────────────

    def _get_selected_ids(self):
        """Return list of winget IDs for apps with checked checkboxes."""
        selected = []
        for wid, info in self._app_rows.items():
            if info["var"].get() and info.get("winget_id"):
                selected.append(info["winget_id"])
        return selected

    def _update_selected(self):
        """Update only the apps the user has checked."""
        selected = self._get_selected_ids()
        if not selected:
            messagebox.showinfo("Nothing Selected",
                                "Check the apps you want to update first.\n\n"
                                "Tip: Click 'Scan for Updates' to find apps with updates available.")
            return

        if not messagebox.askyesno("Confirm Update",
                                    f"Update {len(selected)} selected app(s)?\n\n"
                                    "Some updates may require you to close the app being updated."):
            return

        self._disable_buttons()
        self.status_label.configure(
            text=f"⏳  Updating {len(selected)} app(s)…",
            text_color=self.colors["warning"],
        )
        self.log(f"[Software Updater] Starting update for {len(selected)} app(s)...")

        def _worker():
            import subprocess
            success = 0
            failed = 0
            for i, wid in enumerate(selected, 1):
                app_name = ""
                for info in self._app_rows.values():
                    if info.get("winget_id") == wid:
                        app_name = info["name"]
                        break

                self.log(f"\n[{i}/{len(selected)}] Updating: {app_name} ({wid})")

                self.after(0, lambda t=f"⏳  [{i}/{len(selected)}] Updating {app_name}…":
                           self.status_label.configure(text=t,
                                                       text_color=self.colors["warning"]))

                try:
                    proc = subprocess.Popen(
                        ["winget", "upgrade", "--id", wid,
                         "--silent", "--accept-package-agreements",
                         "--accept-source-agreements", "--disable-interactivity"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        bufsize=1,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    for line in iter(proc.stdout.readline, ""):
                        if line.strip():
                            self.log(f"  {line.rstrip()}")
                    proc.stdout.close()
                    rc = proc.wait()
                    if rc == 0:
                        self.log(f"[✓] {app_name} updated successfully.")
                        success += 1
                    else:
                        self.log(f"[✗] {app_name} update finished with code {rc}.")
                        failed += 1
                except Exception as e:
                    self.log(f"[ERROR] Failed to update {app_name}: {e}")
                    failed += 1

            summary = f"✅  Update complete: {success} succeeded, {failed} failed."
            self.log(f"\n[Software Updater] {summary}")
            self.after(0, lambda: self.status_label.configure(
                text=summary,
                text_color=self.colors["success"] if failed == 0 else self.colors["warning"]))
            self.after(0, self._enable_buttons)

        threading.Thread(target=_worker, daemon=True).start()

    def _update_all(self):
        """Run winget upgrade --all to update everything."""
        if not messagebox.askyesno(
            "Update All Software",
            "This will attempt to update ALL software with available updates.\n\n"
            "Some updates may require you to close apps or restart your computer.\n\n"
            "Continue?"
        ):
            return

        self.log("[Software Updater] Updating ALL software via winget upgrade --all ...")
        self.status_label.configure(
            text="⏳  Updating all software… this may take several minutes.",
            text_color=self.colors["warning"],
        )

        cmd = ("winget upgrade --all --silent --disable-interactivity "
               "--accept-package-agreements --accept-source-agreements")
        self.runner.run(
            cmd, use_powershell=False,
            shell_title="Updating all software",
            buttons_to_disable=self._buttons,
        )

    def _uninstall_selected(self):
        """Uninstall checked software entries through winget."""
        selected = self._get_selected_ids()
        if not selected:
            messagebox.showinfo(
                "Nothing Selected",
                "List installed software, check the application to remove, "
                "then click Uninstall Selected.")
            return
        if not messagebox.askyesno(
                "Confirm Uninstall",
                f"Uninstall {len(selected)} selected application(s)?"):
            return

        self._disable_buttons()
        self.status_label.configure(
            text=f"⏳  Uninstalling {len(selected)} application(s)…",
            text_color=self.colors["warning"])

        def worker():
            import subprocess
            success = failed = 0
            for winget_id in selected:
                self.log(f"[Software Updater] Uninstalling {winget_id}...")
                try:
                    process = subprocess.run(
                        ["winget", "uninstall", "--id", winget_id, "--exact",
                         "--silent", "--accept-source-agreements",
                         "--disable-interactivity"],
                        capture_output=True, text=True, timeout=180,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    for line in (process.stdout or "").splitlines():
                        if line.strip():
                            self.log(f"  {line.rstrip()}")
                    if process.returncode == 0:
                        success += 1
                        self.log(f"[OK] Uninstalled {winget_id}.")
                    else:
                        failed += 1
                        self.log(f"[ERROR] Could not uninstall {winget_id} (code {process.returncode}).")
                except Exception as error:
                    failed += 1
                    self.log(f"[ERROR] Could not uninstall {winget_id}: {error}")
            summary = f"Uninstall complete: {success} succeeded, {failed} failed."
            self.after(0, lambda: self.status_label.configure(
                text=summary,
                text_color=self.colors["success"] if failed == 0 else self.colors["warning"]))
            self.after(0, self._enable_buttons)

        threading.Thread(target=worker, daemon=True).start()

    def _toggle_select_all(self):
        """Toggle all listed checkboxes."""
        val = self._select_all_var.get()
        for info in self._all_apps:
            info["var"].set(val)
