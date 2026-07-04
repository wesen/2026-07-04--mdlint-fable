import textwrap
from pathlib import Path

from mdlinkcheck.checker import check
from mdlinkcheck.parser import parse_file


def write(root, relpath, content):
    p = root / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


def scan(root, *relpaths):
    parsed = [
        parse_file(root / r, rel=Path(r).as_posix()) for r in sorted(relpaths)
    ]
    return check(parsed)


def test_resolves_relative_to_containing_file(tmp_path):
    write(tmp_path, "docs/a.md", "[sib](sibling.md)\n")
    write(tmp_path, "docs/sibling.md", "# Sib\n")
    rep = scan(tmp_path, "docs/a.md")
    assert rep.broken == []
    assert rep.links_checked == 1


def test_parent_traversal(tmp_path):
    write(tmp_path, "docs/a.md", "[up](../top.md)\n")
    write(tmp_path, "top.md", "# Top\n")
    rep = scan(tmp_path, "docs/a.md")
    assert rep.broken == []


def test_missing_file(tmp_path):
    write(tmp_path, "a.md", "[gone](missing.md)\n")
    rep = scan(tmp_path, "a.md")
    assert [(b.target, b.reason) for b in rep.broken] == [("missing.md", "missing-file")]


def test_directory_target_valid(tmp_path):
    write(tmp_path, "a.md", "[dir](docs)\n")
    (tmp_path / "docs").mkdir()
    rep = scan(tmp_path, "a.md")
    assert rep.broken == []


def test_same_file_anchor(tmp_path):
    write(tmp_path, "a.md", "# My Title\n\n[ok](#my-title)\n[bad](#nope)\n")
    rep = scan(tmp_path, "a.md")
    assert [(b.target, b.reason) for b in rep.broken] == [("#nope", "missing-anchor")]
    assert rep.links_checked == 2


def test_cross_file_anchor(tmp_path):
    write(tmp_path, "a.md", "[ok](b.md#faq--help)\n[bad](b.md#faq-help)\n")
    write(tmp_path, "b.md", "## FAQ & Help\n")
    rep = scan(tmp_path, "a.md")
    assert [(b.target, b.reason) for b in rep.broken] == [
        ("b.md#faq-help", "missing-anchor")
    ]


def test_missing_file_beats_missing_anchor(tmp_path):
    write(tmp_path, "a.md", "[x](gone.md#section)\n")
    rep = scan(tmp_path, "a.md")
    assert rep.broken[0].reason == "missing-file"


def test_anchor_in_fence_of_target_does_not_count(tmp_path):
    write(tmp_path, "a.md", "[x](b.md#fake-heading)\n")
    write(tmp_path, "b.md", "text\n\n```\n# Fake Heading\n```\n")
    rep = scan(tmp_path, "a.md")
    assert rep.broken[0].reason == "missing-anchor"


def test_externals_skipped_not_checked(tmp_path):
    write(
        tmp_path,
        "a.md",
        "[w](https://example.com)\n[h](http://example.com)\n[m](mailto:x@y.z)\n",
    )
    rep = scan(tmp_path, "a.md")
    assert rep.links_skipped == 3
    assert rep.links_checked == 0
    assert rep.broken == []


def test_empty_target(tmp_path):
    write(tmp_path, "a.md", "[x]()\n")
    rep = scan(tmp_path, "a.md")
    assert rep.broken[0].reason == "empty-target"
    assert rep.links_checked == 1


def test_undefined_reference(tmp_path):
    write(tmp_path, "a.md", "[x][nodef]\n")
    rep = scan(tmp_path, "a.md")
    assert [(b.target, b.reason) for b in rep.broken] == [
        ("nodef", "undefined-reference")
    ]
    assert rep.links_checked == 1


def test_reference_resolves_case_insensitively(tmp_path):
    write(tmp_path, "a.md", "[good][RefLabel]\n\n[reflabel]: real.md\n")
    write(tmp_path, "real.md", "# R\n")
    rep = scan(tmp_path, "a.md")
    assert rep.broken == []


def test_reference_to_missing_file(tmp_path):
    write(tmp_path, "a.md", "[x][r]\n\n[r]: void.md\n")
    rep = scan(tmp_path, "a.md")
    assert [(b.target, b.reason) for b in rep.broken] == [("void.md", "missing-file")]


def test_reference_to_external_is_skipped(tmp_path):
    write(tmp_path, "a.md", "[x][r]\n\n[r]: https://example.com\n")
    rep = scan(tmp_path, "a.md")
    assert rep.links_skipped == 1
    assert rep.links_checked == 0


def test_broken_sorted_by_file_then_line(tmp_path):
    write(tmp_path, "b.md", "[x](g1.md)\n\n[y](g2.md)\n")
    write(tmp_path, "a.md", "[z](g3.md)\n")
    rep = scan(tmp_path, "a.md", "b.md")
    assert [(b.file, b.line) for b in rep.broken] == [
        ("a.md", 1),
        ("b.md", 1),
        ("b.md", 3),
    ]
