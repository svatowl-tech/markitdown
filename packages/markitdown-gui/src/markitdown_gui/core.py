"""Batch conversion logic, independent of any GUI toolkit."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from markitdown import MarkItDown


@dataclass
class Result:
    src: Path
    dst: Optional[Path] = None
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None


def output_path(src: Path, out_dir: Optional[Path], overwrite: bool) -> Path:
    """Pick a .md path for src, avoiding the source file and existing outputs."""
    base_dir = Path(out_dir) if out_dir else src.parent
    candidate = base_dir / f"{src.stem}.md"
    if overwrite and candidate != src:
        return candidate
    n = 0
    while candidate == src or candidate.exists():
        n += 1
        candidate = base_dir / f"{src.stem} ({n}).md"
    return candidate


def run_batch(
    files: Iterable[Path],
    out_dir: Optional[Path] = None,
    *,
    overwrite: bool = False,
    enable_plugins: bool = False,
    keep_data_uris: bool = False,
    cancel: Optional[threading.Event] = None,
    on_progress: Optional[Callable[[int, int, Result], None]] = None,
    converter: Optional[MarkItDown] = None,
) -> list[Result]:
    """Convert files to Markdown one by one; a failed file does not stop the rest."""
    files = [Path(f) for f in files]
    converter = converter or MarkItDown(enable_plugins=enable_plugins)
    results: list[Result] = []
    total = len(files)
    for i, src in enumerate(files):
        if cancel is not None and cancel.is_set():
            break
        res = Result(src)
        try:
            dst = output_path(src, out_dir, overwrite)
            dst.parent.mkdir(parents=True, exist_ok=True)
            md = converter.convert_local(str(src), keep_data_uris=keep_data_uris)
            dst.write_text(md.markdown, encoding="utf-8")
            res.dst = dst
        except Exception as exc:  # noqa: BLE001 - report per-file failures in the UI
            res.error = str(exc) or type(exc).__name__
        results.append(res)
        if on_progress is not None:
            on_progress(i, total, res)
    return results
