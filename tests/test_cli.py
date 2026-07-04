import json

import pytest

from mdlinkcheck.cli import main


def test_clean_dir_exit_0(tmp_path, capsys):
    (tmp_path / "a.md").write_text("# A\n\nNo links.\n", encoding="utf-8")
    assert main([str(tmp_path), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep == {
        "files_scanned": 1,
        "links_checked": 0,
        "links_skipped": 0,
        "broken": [],
    }


def test_broken_link_exit_1_and_schema(tmp_path, capsys):
    (tmp_path / "a.md").write_text("[gone](missing.md)\n", encoding="utf-8")
    assert main([str(tmp_path), "--json"]) == 1
    rep = json.loads(capsys.readouterr().out)
    assert rep["broken"] == [
        {"file": "a.md", "line": 1, "target": "missing.md", "reason": "missing-file"}
    ]


def test_nonexistent_directory_exit_2(tmp_path, capsys):
    assert main([str(tmp_path / "nope")]) == 2
    out = capsys.readouterr()
    assert out.out == ""  # errors go to stderr only
    assert "not a directory" in out.err


def test_unknown_flag_exits_2(tmp_path):
    with pytest.raises(SystemExit) as e:
        main([str(tmp_path), "--bogus"])
    assert e.value.code == 2


def test_ignore_glob(tmp_path, capsys):
    (tmp_path / "keep.md").write_text("# K\n", encoding="utf-8")
    (tmp_path / "drafts").mkdir()
    (tmp_path / "drafts" / "skip.md").write_text("[x](nope.md)\n", encoding="utf-8")
    assert main([str(tmp_path), "--json", "--ignore", "drafts/*"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["files_scanned"] == 1


def test_human_output_names_target(tmp_path, capsys):
    (tmp_path / "a.md").write_text("[bad](gone.md)\n", encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    assert "gone.md" in capsys.readouterr().out
