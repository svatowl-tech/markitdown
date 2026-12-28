import threading
import zipfile
from pathlib import Path

import pytest

from markitdown_gui import config
from markitdown_gui.core import output_path, run_batch


def _make_docx(path: Path, text: str) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>',
        )
        z.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>",
        )


def test_output_path_default_next_to_source(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("x")
    assert output_path(src, None, overwrite=True) == tmp_path / "a.md"


def test_output_path_into_out_dir(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("x")
    out = tmp_path / "out"
    assert output_path(src, out, overwrite=True) == out / "a.md"


def test_output_path_collision_gets_numbered(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("x")
    (tmp_path / "a.md").write_text("old")
    assert output_path(src, None, overwrite=False) == tmp_path / "a (1).md"
    (tmp_path / "a (1).md").write_text("old")
    assert output_path(src, None, overwrite=False) == tmp_path / "a (2).md"


def test_output_path_never_overwrites_source_md(tmp_path):
    src = tmp_path / "notes.md"
    src.write_text("# hi")
    assert output_path(src, None, overwrite=True) == tmp_path / "notes (1).md"


def test_batch_converts_txt_and_docx(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "a.txt").write_text("hello world")
    _make_docx(src / "b.docx", "docx text")
    out = tmp_path / "out"
    seen = []
    results = run_batch(
        [src / "a.txt", src / "b.docx"], out, on_progress=lambda i, t, r: seen.append((i, t, r.ok))
    )
    assert [r.ok for r in results] == [True, True]
    assert "hello world" in (out / "a.md").read_text(encoding="utf-8")
    assert "docx text" in (out / "b.md").read_text(encoding="utf-8")
    assert seen == [(0, 2, True), (1, 2, True)]


def test_batch_overwrite_flag(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("new text")
    (tmp_path / "a.md").write_text("old text")
    run_batch([src], None, overwrite=False)
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "old text"
    assert (tmp_path / "a (1).md").exists()
    run_batch([src], None, overwrite=True)
    assert "new text" in (tmp_path / "a.md").read_text(encoding="utf-8")


def test_failed_file_does_not_stop_batch(tmp_path):
    good = tmp_path / "good.txt"
    good.write_text("fine")
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    results = run_batch([tmp_path / "missing.txt", good, subdir])
    assert results[0].ok is False and results[0].error
    assert results[1].ok is True and results[1].dst == tmp_path / "good.md"
    assert results[2].ok is False and results[2].error


def test_cancel_stops_after_current_file(tmp_path):
    files = []
    for n in range(3):
        f = tmp_path / f"f{n}.txt"
        f.write_text(f"file {n}")
        files.append(f)
    cancel = threading.Event()

    def on_progress(i, _t, _r):
        if i == 0:
            cancel.set()

    results = run_batch(files, tmp_path / "out", cancel=cancel, on_progress=on_progress)
    assert len(results) == 1
    assert (tmp_path / "out" / "f0.md").exists()
    assert not (tmp_path / "out" / "f1.md").exists()


def test_config_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config.settings_path().is_relative_to(tmp_path)
    assert config.load() == config.DEFAULTS
    cfg = dict(config.DEFAULTS, overwrite=True, output_dir=str(tmp_path), keep_data_uris=True)
    config.save(cfg)
    assert config.load() == cfg


def test_config_ignores_corrupt_file(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    p = config.settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{not json", encoding="utf-8")
    assert config.load() == config.DEFAULTS
