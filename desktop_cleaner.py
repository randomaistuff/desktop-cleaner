"""
Desktop Cleaner - Hide desktop icons by moving them to backup.
Select which icons to KEEP; all others get moved to a safe backup folder.
Nothing is deleted - everything can be restored.
"""

import os
import shutil
import json
from pathlib import Path
from datetime import datetime
import customtkinter as ctk
from tkinter import messagebox
import threading

# App config
APP_NAME = "Desktop Cleaner"
BACKUP_FOLDER_NAME = "_DesktopCleaner_Backup"
STATE_FILE = "cleaner_state.json"

# Dark theme - refined aesthetic
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def get_desktop_path():
    """Get the user's Desktop folder path."""
    return Path(os.environ.get("USERPROFILE", os.path.expanduser("~"))) / "Desktop"


def get_backup_path():
    """Get the backup folder path (inside Desktop but hidden-ish)."""
    return get_desktop_path() / BACKUP_FOLDER_NAME


def load_desktop_items():
    """Get all files and folders on the Desktop (excluding our backup folder)."""
    desktop = get_desktop_path()
    backup = get_backup_path()
    app_dir = Path(__file__).resolve().parent  # Don't move the app itself
    items = []

    if not desktop.exists():
        return items

    for item in desktop.iterdir():
        # Skip backup folder, app folder, and hidden system stuff
        if item.name.startswith(".") or item == backup:
            continue
        if item.resolve() == app_dir:
            continue  # Never move the Desktop Cleaner app folder
        items.append(item)
    return sorted(items, key=lambda x: x.name.lower())


def load_state():
    """Load which items were moved (for restore tracking)."""
    state_path = Path(__file__).parent / STATE_FILE
    if state_path.exists():
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"moved_items": [], "last_clean": None}


def save_state(moved_items):
    """Save backup state."""
    state_path = Path(__file__).parent / STATE_FILE
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "moved_items": [str(p) for p in moved_items],
                "last_clean": datetime.now().isoformat(),
            },
            f,
            indent=2,
        )


def clear_state():
    """Clear saved state."""
    state_path = Path(__file__).parent / STATE_FILE
    if state_path.exists():
        state_path.unlink()


class DesktopCleanerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(APP_NAME)
        self.geometry("520x620")
        self.minsize(400, 500)

        # Colors - warm dark theme
        self.colors = {
            "bg": "#1a1a1f",
            "surface": "#242429",
            "surface_hover": "#2d2d33",
            "accent": "#e07c4e",
            "accent_hover": "#f09060",
            "keep": "#4ade80",
            "remove": "#f87171",
            "text": "#e4e4e7",
            "text_dim": "#71717a",
        }

        self.configure(fg_color=self.colors["bg"])
        self._set_appearance_mode("dark")

        self.checkboxes = {}  # path -> checkbox var
        self.desktop_items = []
        self._build_ui()
        self.refresh_list()

    def _build_ui(self):
        # Main container
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=24, pady=24)

        # Header
        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))
        title = ctk.CTkLabel(
            header,
            text="🧹 Desktop Cleaner",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=self.colors["text"],
        )
        title.pack(anchor="w")
        subtitle = ctk.CTkLabel(
            header,
            text="Select icons to KEEP on your desktop. Unchecked items will be moved to a safe backup folder.",
            font=ctk.CTkFont(size=13),
            text_color=self.colors["text_dim"],
            wraplength=450,
        )
        subtitle.pack(anchor="w")

        # Search bar
        search_frame = ctk.CTkFrame(main, fg_color="transparent")
        search_frame.pack(fill="x", pady=(0, 8))
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._populate_list())
        self.search_entry = ctk.CTkEntry(
            search_frame,
            placeholder_text="🔍 Search icons...",
            textvariable=self.search_var,
            height=36,
            font=ctk.CTkFont(size=14),
            fg_color=self.colors["surface"],
            border_color=self.colors["surface_hover"],
            text_color=self.colors["text"],
        )
        self.search_entry.pack(fill="x")

        # Selection controls
        controls = ctk.CTkFrame(main, fg_color="transparent")
        controls.pack(fill="x", pady=(0, 12))
        ctk.CTkButton(
            controls,
            text="✓ Keep All",
            width=100,
            command=self._keep_all,
            fg_color=self.colors["keep"],
            hover_color="#22c55e",
            text_color="#0a0a0b",
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            controls,
            text="✗ Keep None",
            width=100,
            command=self._keep_none,
            fg_color=self.colors["remove"],
            hover_color="#ef4444",
            text_color="#0a0a0b",
        ).pack(side="left", padx=(0, 16))

        self.keep_all_folders_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            controls,
            text="📁 Keep all folders",
            variable=self.keep_all_folders_var,
            command=self._update_status,
            font=ctk.CTkFont(size=13),
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            text_color=self.colors["text"],
        ).pack(side="left")

        # Scrollable list
        list_frame = ctk.CTkFrame(main, fg_color=self.colors["surface"], corner_radius=12)
        list_frame.pack(fill="both", expand=True, pady=(0, 16))

        self.list_scroll = ctk.CTkScrollableFrame(
            list_frame,
            fg_color="transparent",
            scrollbar_button_color=self.colors["surface_hover"],
            scrollbar_button_hover_color=self.colors["accent"],
        )
        self.list_scroll.pack(fill="both", expand=True, padx=12, pady=12)

        # Status / empty message
        self.status_label = ctk.CTkLabel(
            main,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=self.colors["text_dim"],
        )
        self.status_label.pack(anchor="w", pady=(0, 12))

        # Action buttons
        btn_frame = ctk.CTkFrame(main, fg_color="transparent")
        btn_frame.pack(fill="x")

        self.refresh_btn = ctk.CTkButton(
            btn_frame,
            text="🔄 Refresh",
            command=self.refresh_list,
            fg_color=self.colors["surface"],
            hover_color=self.colors["surface_hover"],
            width=100,
        )
        self.refresh_btn.pack(side="left", padx=(0, 12))

        self.clean_btn = ctk.CTkButton(
            btn_frame,
            text="Clean Desktop",
            command=self._clean_desktop,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            height=40,
            font=ctk.CTkFont(weight="bold"),
        )
        self.clean_btn.pack(side="left", padx=(0, 12))

        self.restore_btn = ctk.CTkButton(
            btn_frame,
            text="Restore All",
            command=self._restore_all,
            fg_color=self.colors["surface"],
            hover_color=self.colors["surface_hover"],
            width=110,
        )
        self.restore_btn.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_frame,
            text="📂 Open Backup",
            command=self._open_backup,
            fg_color="transparent",
            hover_color=self.colors["surface"],
            width=100,
        ).pack(side="left")

    def _keep_all(self):
        for var in self.checkboxes.values():
            var.set(True)
        self._update_status()

    def _keep_none(self):
        for var in self.checkboxes.values():
            var.set(False)
        self._update_status()

    def _update_status(self):
        keep_all_folders = getattr(self, "keep_all_folders_var", None) and self.keep_all_folders_var.get()
        total = len(self.checkboxes)
        if total == 0:
            self.status_label.configure(text="No desktop items found.")
        else:
            to_move = [
                p for p, var in self.checkboxes.items()
                if not var.get() and not (keep_all_folders and p.is_dir())
            ]
            kept = total - len(to_move)
            base = f"Keeping {kept} of {total} items. {len(to_move)} will be moved to backup."
            if keep_all_folders:
                folder_count = sum(1 for p in self.checkboxes if p.is_dir())
                base += f" (all {folder_count} folders kept)"
            query = (self.search_var.get() or "").strip()
            if query:
                visible = sum(1 for i in self.desktop_items if query.lower() in i.name.lower())
                if visible != total:
                    base += f" (showing {visible} matches)"
            self.status_label.configure(text=base)

    def _populate_list(self):
        """Populate the scrollable list (filtered by search)."""
        for w in self.list_scroll.winfo_children():
            w.destroy()

        query = (self.search_var.get() or "").strip().lower()
        filtered = (
            [i for i in self.desktop_items if query in i.name.lower()]
            if query
            else self.desktop_items
        )

        for item in filtered:
            frame = ctk.CTkFrame(
                self.list_scroll, fg_color="transparent", height=40
            )
            frame.pack(fill="x", pady=2)

            var = self.checkboxes[item]

            icon = "📁" if item.is_dir() else "📄"
            cb = ctk.CTkCheckBox(
                frame,
                text=f"  {icon}  {item.name}",
                variable=var,
                command=self._update_status,
                font=ctk.CTkFont(size=14),
                fg_color=self.colors["accent"],
                hover_color=self.colors["accent_hover"],
                text_color=self.colors["text"],
                checkbox_width=22,
                checkbox_height=22,
            )
            cb.pack(side="left", fill="x", expand=True, anchor="w")

        self._update_status()

        # Check if we have items in backup
        backup = get_backup_path()
        if backup.exists() and any(backup.iterdir()):
            self.restore_btn.configure(state="normal")
        else:
            self.restore_btn.configure(state="normal")  # always show

    def refresh_list(self):
        """Refresh the list of desktop items from disk."""
        self.checkboxes.clear()
        self.desktop_items = load_desktop_items()

        for item in self.desktop_items:
            if item not in self.checkboxes:
                self.checkboxes[item] = ctk.BooleanVar(value=True)

        self._populate_list()

    def _clean_desktop(self):
        keep_all_folders = self.keep_all_folders_var.get()
        to_move = [
            p for p, var in self.checkboxes.items()
            if not var.get() and not (keep_all_folders and p.is_dir())
        ]
        if not to_move:
            messagebox.showinfo(
                APP_NAME,
                "All items are set to stay. Nothing to clean.",
            )
            return

        # Safety confirmation
        msg = (
            f"Move {len(to_move)} item(s) to backup?\n\n"
            f"They will go to:\n{get_backup_path()}\n\n"
            "Nothing is deleted. You can restore anytime."
        )
        if not messagebox.askyesno(APP_NAME + " - Confirm", msg, icon="question"):
            return

        self.clean_btn.configure(state="disabled", text="Cleaning...")
        self.refresh_btn.configure(state="disabled")

        def do_clean():
            try:
                backup = get_backup_path()
                backup.mkdir(parents=True, exist_ok=True)
                moved = []
                for item in to_move:
                    if item.exists():
                        dest = backup / item.name
                        # Handle name collisions
                        c = 1
                        while dest.exists():
                            stem = item.stem
                            suffix = item.suffix if item.suffix else ""
                            dest = backup / f"{stem}_{c}{suffix}"
                            c += 1
                        shutil.move(str(item), str(dest))
                        moved.append(dest)
                save_state(moved)
                self.after(0, self._clean_done)
            except Exception as e:
                self.after(0, lambda: self._clean_error(str(e)))

        threading.Thread(target=do_clean, daemon=True).start()

    def _clean_done(self):
        self.clean_btn.configure(state="normal", text="Clean Desktop")
        self.refresh_btn.configure(state="normal")
        messagebox.showinfo(APP_NAME, "Desktop cleaned! Items moved to backup.")
        self.refresh_list()

    def _clean_error(self, err):
        self.clean_btn.configure(state="normal", text="Clean Desktop")
        self.refresh_btn.configure(state="normal")
        messagebox.showerror(APP_NAME, f"Error: {err}")

    def _open_backup(self):
        """Open backup folder in Explorer for user to verify files."""
        backup = get_backup_path()
        if backup.exists():
            os.startfile(backup)
        else:
            messagebox.showinfo(
                APP_NAME,
                "No backup yet. Clean your desktop first to create the backup folder.",
            )

    def _restore_all(self):
        backup = get_backup_path()
        desktop = get_desktop_path()
        if not backup.exists():
            messagebox.showinfo(APP_NAME, "No backup found. Nothing to restore.")
            return

        items = list(backup.iterdir())
        if not items:
            messagebox.showinfo(APP_NAME, "Backup folder is empty.")
            return

        if not messagebox.askyesno(
            APP_NAME + " - Restore",
            f"Restore {len(items)} item(s) back to Desktop?",
            icon="question",
        ):
            return

        self.restore_btn.configure(state="disabled", text="Restoring...")

        def do_restore():
            try:
                for item in backup.iterdir():
                    dest = desktop / item.name
                    c = 1
                    while dest.exists():
                        stem = item.stem
                        suffix = item.suffix if item.suffix else ""
                        dest = desktop / f"{stem}_{c}{suffix}"
                        c += 1
                    shutil.move(str(item), str(dest))
                # Remove empty backup folder
                if backup.exists() and not any(backup.iterdir()):
                    backup.rmdir()
                clear_state()
                self.after(0, self._restore_done)
            except Exception as e:
                self.after(0, lambda: self._restore_error(str(e)))

        threading.Thread(target=do_restore, daemon=True).start()

    def _restore_done(self):
        self.restore_btn.configure(state="normal", text="Restore All")
        messagebox.showinfo(APP_NAME, "All items restored to Desktop.")
        self.refresh_list()

    def _restore_error(self, err):
        self.restore_btn.configure(state="normal", text="Restore All")
        messagebox.showerror(APP_NAME, f"Restore error: {err}")


if __name__ == "__main__":
    app = DesktopCleanerApp()
    app.mainloop()
