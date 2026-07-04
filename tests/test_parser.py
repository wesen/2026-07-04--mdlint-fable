import textwrap

from mdlinkcheck.parser import parse_text


def parse(md):
    return parse_text(textwrap.dedent(md))


def test_inline_link():
    pf = parse("[text](docs/other.md)\n")
    assert [(l.line, l.target, l.kind) for l in pf.links] == [(1, "docs/other.md", "inline")]


def test_image_link():
    pf = parse("![alt](img/pic.png)\n")
    assert pf.links[0].target == "img/pic.png"


def test_empty_target():
    pf = parse("[x]()\n")
    assert pf.links[0].target == ""


def test_inline_title_absorbed():
    pf = parse('[x](a.md "a title")\n')
    assert pf.links[0].target == "a.md"


def test_multiple_links_one_line():
    pf = parse("[a](one.md) and [b](two.md)\n")
    assert [l.target for l in pf.links] == ["one.md", "two.md"]
    assert all(l.line == 1 for l in pf.links)


def test_line_numbers_1_indexed():
    pf = parse("# Title\n\ntext\n[x](gone.md)\n")
    assert pf.links[0].line == 4


def test_reference_usage_and_definition():
    pf = parse(
        """\
        [good][Ref1]

        [ref1]: real.md
        """
    )
    assert len(pf.links) == 1
    link = pf.links[0]
    assert link.kind == "reference"
    assert link.label == "ref1"          # lowercased at parse time
    assert link.target == "Ref1"         # as written
    assert pf.refdefs == {"ref1": "real.md"}


def test_definition_line_is_not_a_usage():
    pf = parse("[ref]: target.md\n")
    assert pf.links == []
    assert pf.refdefs == {"ref": "target.md"}


def test_reference_not_double_counted_as_inline():
    pf = parse("[text][label]\n")
    assert [l.kind for l in pf.links] == ["reference"]


def test_backtick_fence_excludes_links_and_headings():
    pf = parse(
        """\
        # Real

        ```markdown
        [broken](nope.md)
        # Fake Heading
        ```

        [after](#real)
        """
    )
    assert [l.target for l in pf.links] == ["#real"]
    assert [h.text for h in pf.headings] == ["Real"]


def test_tilde_fence_excluded():
    pf = parse("~~~\n[x](nada.md)\n~~~\n")
    assert pf.links == []


def test_mixed_fence_markers_do_not_close_each_other():
    pf = parse("```\n~~~\n[x](inside.md)\n```\n[y](outside.md)\n")
    assert [l.target for l in pf.links] == ["outside.md"]


def test_unclosed_fence_swallows_rest_of_file():
    pf = parse("```\n[x](gone.md)\n")
    assert pf.links == []


def test_headings_collected():
    pf = parse("# One\n## Two Words\n####### not-a-heading\n")
    assert [h.text for h in pf.headings] == ["One", "Two Words"]


def test_inline_code_span_masked():
    pf = parse("`[not a link](x.md)` but [real](y.md)\n")
    assert [l.target for l in pf.links] == ["y.md"]
