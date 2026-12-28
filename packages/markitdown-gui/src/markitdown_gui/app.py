"""Tkinter front end for markitdown: batch conversion window + settings dialog."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import config
from .core import Result, run_batch

APP_TITLE = "MarkItDown GUI"


def _open_path(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class SettingsDialog(tk.Toplevel):
    def __init__(self, master: tk.Tk, cfg: dict) -> None:
        super().__init__(master)
        self.title("Settings")
        self.resizable(False, False)
        self.transient(master)
        self.cfg = cfg
        self.result: dict | None = None

        self.output_dir = tk.StringVar(value=cfg.get("output_dir") or "")
        self.overwrite = tk.BooleanVar(value=cfg["overwrite"])
        self.enable_plugins = tk.BooleanVar(value=cfg["enable_plugins"])
        self.keep_data_uris = tk.BooleanVar(value=cfg["keep_data_uris"])

        frm = ttk.Frame(self, padding=12)
        frm.grid(sticky="nsew")

        ttk.Label(frm, text="Output folder (empty = next to each source file):").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Entry(frm, textvariable=self.output_dir, width=50).grid(
            row=1, column=0, sticky="ew", pady=(2, 8)
        )
        ttk.Button(frm, text="Browse…", command=self._browse).grid(
            row=1, column=1, padx=(6, 0), pady=(2, 8)
        )

        ttk.Checkbutton(frm, text="Overwrite existing .md files", variable=self.overwrite).grid(
            row=2, column=0, columnspan=2, sticky="w"
        )
        ttk.Checkbutton(
            frm, text="Enable third-party plugins", variable=self.enable_plugins
        ).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(
            frm, text="Keep data URIs (embedded base64 images)", variable=self.keep_data_uris
        ).grid(row=4, column=0, columnspan=2, sticky="w")

        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="OK", command=self._ok).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.grab_set()

    def _browse(self) -> None:
        d = filedialog.askdirectory(initialdir=self.output_dir.get() or None)
        if d:
            self.output_dir.set(d)

    def _ok(self) -> None:
        self.result = {
            "output_dir": self.output_dir.get().strip() or None,
            "overwrite": self.overwrite.get(),
            "enable_plugins": self.enable_plugins.get(),
            "keep_data_uris": self.keep_data_uris.get(),
        }
        self.destroy()


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("860x520")
        self.minsize(640, 400)
        self.cfg = config.load()
        self.files: list[Path] = []
        self.queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.cancel_event: threading.Event | None = None
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll)

    def _build(self) -> None:
        top = ttk.Frame(self, padding=(10, 10, 10, 4))
        top.pack(fill="x")
        self.add_files_btn = ttk.Button(top, text="Add files…", command=self._add_files)
        self.add_files_btn.pack(side="left")
        self.add_folder_btn = ttk.Button(top, text="Add folder…", command=self._add_folder)
        self.add_folder_btn.pack(side="left", padx=6)
        self.remove_btn = ttk.Button(top, text="Remove", command=self._remove)
        self.remove_btn.pack(side="left")
        self.clear_btn = ttk.Button(top, text="Clear", command=self._clear)
        self.clear_btn.pack(side="left", padx=6)
        self.settings_btn = ttk.Button(top, text="Settings…", command=self._settings)
        self.settings_btn.pack(side="right")

        mid = ttk.Frame(self, padding=(10, 4))
        mid.pack(fill="both", expand=True)
        cols = ("file", "status", "output")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="extended")
        for c, text, w in (("file", "File", 340), ("status", "Status", 90), ("output", "Output / error", 360)):
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w, anchor="w", stretch=(c != "status"))
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._open_selected)

        bottom = ttk.Frame(self, padding=(10, 4, 10, 10))
        bottom.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(bottom)
        row.pack(fill="x")
        self.start_btn = ttk.Button(row, text="Convert", command=self._start)
        self.start_btn.pack(side="left")
        self.cancel_btn = ttk.Button(row, text="Cancel", command=self._cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=6)
        ttk.Button(row, text="Open output folder", command=self._open_output).pack(side="right")
        self.status = ttk.Label(row, text="Add files to get started")
        self.status.pack(side="left", padx=12)

    # --- file list ---
    def _add_paths(self, paths: list[Path]) -> None:
        known = set(self.files)
        for p in paths:
            p = Path(p)
            if p.is_file() and p not in known:
                self.files.append(p)
                known.add(p)
                self.tree.insert("", "end", iid=str(p), values=(str(p), "Queued", ""))

    def _add_files(self) -> None:
        paths = filedialog.askopenfilenames(title="Select files to convert")
        self._add_paths([Path(p) for p in paths])

    def _add_folder(self) -> None:
        d = filedialog.askdirectory(title="Select folder")
        if d:
            self._add_paths(sorted(p for p in Path(d).rglob("*") if p.is_file()))

    def _selected(self) -> list[str]:
        return list(self.tree.selection())

    def _remove(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        for iid in self._selected():
            self.files.remove(Path(iid))
            self.tree.delete(iid)

    def _clear(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        self.files.clear()
        self.tree.delete(*self.tree.get_children())
        self.progress["value"] = 0
        self.status.config(text="Add files to get started")

    def _open_selected(self, _e=None) -> None:
        sel = self._selected()
        if len(sel) != 1:
            return
        vals = self.tree.item(sel[0], "values")
        target = Path(vals[2]) if vals[1] == "Done" and vals[2] else Path(sel[0])
        if target.exists():
            _open_path(target)

    # --- settings ---
    def _settings(self) -> None:
        dlg = SettingsDialog(self, self.cfg)
        self.wait_window(dlg)
        if dlg.result is not None:
            self.cfg = dlg.result
            config.save(self.cfg)

    def _open_output(self) -> None:
        out = self.cfg.get("output_dir")
        target = Path(out) if out else (self.files[0].parent if self.files else Path.home())
        if target.exists():
            _open_path(target)

    # --- batch run ---
    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn,
                  self.settings_btn, self.start_btn):
            b.config(state=state)
        self.cancel_btn.config(state="normal" if busy else "disabled")

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        pending = [Path(iid) for iid in self.tree.get_children()]
        if not pending:
            messagebox.showinfo(APP_TITLE, "Add files first.")
            return
        for iid in self.tree.get_children():
            self.tree.set(iid, "status", "Queued")
            self.tree.set(iid, "output", "")
        self.progress.config(maximum=len(pending), value=0)
        self._set_busy(True)
        self.status.config(text="Converting…")
        self.cancel_event = threading.Event()
        self.worker = threading.Thread(
            target=self._run, args=(pending, self.cancel_event), daemon=True
        )
        self.worker.start()

    def _run(self, pending: list[Path], cancel: threading.Event) -> None:
        try:
            run_batch(
                pending,
                Path(self.cfg["output_dir"]) if self.cfg.get("output_dir") else None,
                overwrite=self.cfg["overwrite"],
                enable_plugins=self.cfg["enable_plugins"],
                keep_data_uris=self.cfg["keep_data_uris"],
                cancel=cancel,
                on_progress=lambda i, _t, r: self.queue.put(("result", i, r)),
            )
        except Exception as exc:  # noqa: BLE001 - e.g. broken plugin on startup
            self.queue.put(("fatal", str(exc)))
        self.queue.put(("done", None, None))

    def _cancel(self) -> None:
        if self.cancel_event:
            self.cancel_event.set()
        self.status.config(text="Cancelling after current file…")

    def _poll(self) -> None:
        try:
            while True:
                kind, a, b = self.queue.get_nowait()
                if kind == "result":
                    self._show_result(a, b)
                elif kind == "fatal":
                    messagebox.showerror(APP_TITLE, a)
                elif kind == "done":
                    self._finish()
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _show_result(self, index: int, res: Result) -> None:
        iid = str(res.src)
        if self.tree.exists(iid):
            self.tree.set(iid, "status", "Done" if res.ok else "Error")
            self.tree.set(iid, "output", str(res.dst) if res.ok else (res.error or ""))
        self.progress["value"] = index + 1

    def _finish(self) -> None:
        self._set_busy(False)
        statuses = [self.tree.set(i, "status") for i in self.tree.get_children()]
        done, errors = statuses.count("Done"), statuses.count("Error")
        self.status.config(text=f"Done: {done}, errors: {errors}, skipped: {statuses.count('Queued')}")
        self.progress["value"] = self.progress["maximum"]

    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive() and self.cancel_event:
            self.cancel_event.set()
            self.worker.join(timeout=5)
        self.destroy()


def main() -> None:
    App().mainloop()
