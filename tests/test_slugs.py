from mdlinkcheck.slugs import slugify


def test_spec_example_faq_help():
    # "## FAQ & Help" -> "faq--help": the '&' is removed, both spaces survive
    assert slugify("FAQ & Help") == "faq--help"


def test_lowercase():
    assert slugify("My Title") == "my-title"


def test_strip_whitespace():
    assert slugify("  Padded  ") == "padded"


def test_hyphens_preserved():
    assert slugify("pre-existing") == "pre-existing"


def test_digits_kept():
    assert slugify("Step 2 of 3") == "step-2-of-3"


def test_punctuation_removed():
    assert slugify("What?!") == "what"


def test_unicode_removed():
    assert slugify("Café résumé") == "caf-rsum"


def test_double_space_double_hyphen():
    assert slugify("a  b") == "a--b"


def test_empty():
    assert slugify("") == ""
