"""Unit 10 BR-1 to BR-4, BR-6: the offline check collects every issue."""

import re
import tempfile
from pathlib import Path

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from sieve_as_code._declared import check_declared, load_declared
from sieve_as_code._model import ValidationError
from sieve_as_code._settings import AccountPaths
from tests.unit.test_declared import entry, make_paths, write_files

MARKER = "SENTINEL TEXT"  # a space keeps it outside the plain-key alphabet


@pytest.fixture
def paths(tmp_path: Path) -> AccountPaths:
    return make_paths(tmp_path)


def test_a_clean_declared_set_has_no_issues(paths: AccountPaths) -> None:
    write_files(paths, {"a": entry("a"), "b": entry("b")}, {"sequence": ["b", "a"]})
    assert check_declared(paths) == ()


def test_faults_in_several_files_and_the_order_are_all_reported(
    paths: AccountPaths,
) -> None:  # BR-1, BR-2
    write_files(
        paths,
        {
            "blank": entry("blank", " "),
            "braces": entry("braces", "if true {"),
            "dup1": entry("dup"),
            "dup2": entry("dup"),
            "extra": {**entry("extra"), "tags": 1},
            "fileinto": entry("fileinto", 'require "fileinto";\nfileinto "${x}";'),
            "needs": entry("needs", 'fileinto "A";'),
        },
        {"sequence": ["dup", "ghost"]},
    )
    assert check_declared(paths) == (
        "blank.yaml: raw_sieve: must be a non-blank string",
        "braces.yaml: raw_sieve: line 1: unbalanced '{'",
        "dup2.yaml: name: duplicate of 'dup1.yaml'",
        "extra.yaml: tags: unknown key",
        "fileinto.yaml: raw_sieve: line 2: "
        "fileinto target is not a plain quoted string",
        "needs.yaml: raw_sieve: line 1: 'fileinto' needs require \"fileinto\"",
        "order.yaml: sequence: lists unknown filter 'ghost'",
        "order.yaml: sequence: is missing filter 'blank'",
        "order.yaml: sequence: is missing filter 'braces'",
        "order.yaml: sequence: is missing filter 'extra'",
        "order.yaml: sequence: is missing filter 'fileinto'",
        "order.yaml: sequence: is missing filter 'needs'",
    )


def test_one_script_reports_each_independent_fault(paths: AccountPaths) -> None:
    script = 'fileinto "A";\n}\nreject "no";\nif true {\n'
    write_files(paths, {"a": entry("a", script)}, {"sequence": ["a"]})
    assert check_declared(paths) == (
        "a.yaml: raw_sieve: line 1: 'fileinto' needs require \"fileinto\"",
        "a.yaml: raw_sieve: line 2: unbalanced '}'",
        "a.yaml: raw_sieve: line 3: 'reject' needs require \"reject\"",
        "a.yaml: raw_sieve: line 4: unbalanced '{'",
    )


def test_nothing_after_an_unterminated_string_is_judged(paths: AccountPaths) -> None:
    script = 'keep;\n}\n"open\nif true {'
    write_files(paths, {"a": entry("a", script)}, {"sequence": ["a"]})
    assert check_declared(paths) == (
        "a.yaml: raw_sieve: line 2: unbalanced '}'",
        "a.yaml: raw_sieve: line 3: unterminated string",
    )


def test_disabled_filters_are_checked_too(paths: AccountPaths) -> None:  # Unit 3 BR-23
    script = 'require "fileinto";\nfileinto :flags ["x"];'
    write_files(paths, {"a": entry("a", script, enabled=False)}, {"sequence": ["a"]})
    assert check_declared(paths) == (
        "a.yaml: raw_sieve: line 2: fileinto target is not a plain quoted string",
    )


def test_load_declared_raises_the_same_issues_together(paths: AccountPaths) -> None:
    write_files(paths, {"a": entry("a", " "), "b": entry("b", "{")}, {"sequence": []})
    with pytest.raises(ValidationError) as error:
        load_declared(paths)
    assert error.value.issues == check_declared(paths)
    assert str(error.value) == "\n".join(error.value.issues)


@pytest.mark.parametrize(
    ("make_order", "make_dir", "expected"),
    [
        (
            False,
            False,
            (
                "filters: -: not found; run `import` or create it",
                "order.yaml: -: not found; run `import` or create it",
            ),
        ),
        (True, False, ("filters: -: not found; run `import` or create it",)),
        (False, True, ("order.yaml: -: not found; run `import` or create it",)),
    ],
)
def test_absent_directory_or_order_file_is_an_issue(
    paths: AccountPaths, make_order: bool, make_dir: bool, expected: tuple[str, ...]
) -> None:  # BR-3
    if make_dir:
        paths.filters_dir.mkdir()
    if make_order:
        paths.order_file.write_text("sequence: []\n")
    assert check_declared(paths) == expected


def test_absent_parts_are_skipped_when_files_are_not_required(
    paths: AccountPaths,
) -> None:  # BR-3
    assert check_declared(paths, require_files=False) == ()
    write_files(paths, {"a": entry("a", "{")})
    assert check_declared(paths, require_files=False) == (
        "a.yaml: raw_sieve: line 1: unbalanced '{'",
    )


def test_an_unreadable_file_is_an_issue_not_a_crash(paths: AccountPaths) -> None:
    write_files(paths, {"a": entry("a")}, {"sequence": ["a"]})
    (paths.filters_dir / "a.yaml").chmod(0)
    try:
        issues = check_declared(paths)
    finally:
        (paths.filters_dir / "a.yaml").chmod(0o600)
    assert issues[0] == "a.yaml: -: cannot be read (Permission denied)"


def test_the_check_creates_nothing(paths: AccountPaths, tmp_path: Path) -> None:  # BR-6
    check_declared(paths)
    assert list(tmp_path.iterdir()) == []


def test_a_repeated_yaml_key_is_one_issue_per_repeat_and_the_last_value_wins(
    paths: AccountPaths,
) -> None:  # Unit 10 BR-8
    text = "name: a\nname: b\nraw_sieve: keep;\nraw_sieve: stop;\nname: c\n"
    write_files(paths, {"a": text}, {"sequence": ["c"]})
    assert check_declared(paths) == (
        "a.yaml: -: duplicate key (line 2)",
        "a.yaml: -: duplicate key (line 4)",
        "a.yaml: -: duplicate key (line 5)",
    )


def test_a_file_with_no_usable_name_skips_the_name_based_order_checks(
    paths: AccountPaths,
) -> None:  # Unit 10 BR-9
    write_files(paths, {"a": entry(" "), "b": entry("b")}, {"sequence": ["a", "b"]})
    assert check_declared(paths) == (
        "a.yaml: name: must be a non-blank string",
        "order.yaml: sequence: not checked against filters "
        "— a filter file has no usable name",
    )


def test_an_unreadable_name_file_skips_them_too_but_order_shape_is_still_checked(
    paths: AccountPaths,
) -> None:  # Unit 10 BR-9
    write_files(paths, {"bad": "name: [", "b": entry("b")}, {"sequence": ["b", "b"]})
    assert check_declared(paths) == (
        "bad.yaml: -: cannot read as YAML (line 1)",
        "order.yaml: sequence: lists 'b' twice",
        "order.yaml: sequence: not checked against filters "
        "— a filter file has no usable name",
    )


def test_a_file_with_other_issues_but_a_usable_name_takes_part(
    paths: AccountPaths,
) -> None:  # Unit 10 BR-9
    write_files(paths, {"a": entry("a", "{")}, {"sequence": ["a", "ghost"]})
    assert check_declared(paths) == (
        "a.yaml: raw_sieve: line 1: unbalanced '{'",
        "order.yaml: sequence: lists unknown filter 'ghost'",
    )


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        ("tags", "tags"),
        ("a.b_c-9", "a.b_c-9"),
        ("x y", "<key>"),
        ("é", "<key>"),
        ("k" * 64, "k" * 64),
        ("k" * 65, "<key>"),
    ],
)
def test_an_unknown_key_outside_the_plain_alphabet_is_not_echoed(
    paths: AccountPaths, key: str, shown: str
) -> None:  # Unit 10 BR-10
    write_files(paths, {"a": {**entry("a"), key: 1}}, {"sequence": ["a"]})
    assert check_declared(paths) == (f"a.yaml: {shown}: unknown key",)


def test_two_odd_keys_give_two_identical_lines(paths: AccountPaths) -> None:
    write_files(paths, {"a": {**entry("a"), "x y": 1, "z w": 2}}, {"sequence": ["a"]})
    assert check_declared(paths) == ("a.yaml: <key>: unknown key",) * 2


LINE = re.compile(r"[^\n]+: [^\s:]+: [^\n]+")
BASE = {
    "a.yaml": "name: a\nraw_sieve: keep;\n",
    "b.yaml": "name: b\nraw_sieve: keep;\n",
}
FAULTS: list[tuple[str, str]] = [
    ("a.yaml", "name: a\nraw_sieve: 'if true {'\n"),
    ("b.yaml", "name: b\nraw_sieve: ' '\n"),
    ("c.yaml", "name: c\nraw_sieve: 'fileinto \"X\";'\n"),
    ("d.yaml", 'name: d\nraw_sieve: \'require "fileinto"; fileinto "${v}";\'\n'),
    ("e.yaml", "name: a\nraw_sieve: keep;\n"),
    ("f.yaml", f"name: f\nraw_sieve: keep;\n{MARKER} k: 1\n"),
    ("g.yaml", "name: g\nname: h\nraw_sieve: keep;\n"),
    ("h.yaml", f"name: [{MARKER}\n"),
    ("i.yaml", f"name: i\nraw_sieve: keep;\nenabled: {MARKER}\n"),
    ("j.yaml", "name: ' '\nraw_sieve: keep;\n"),
    ("k.yaml", f"- {MARKER}\n"),
    ("order.yaml", "sequence: [a, b, ghost, ghost]\n"),
    ("order.yaml", f"sequence: [a, b]\n{MARKER} extra: 1\n"),
    ("order.yaml", f"sequence: [{{{MARKER}: 1}}]\n"),
]


@given(st.lists(st.integers(0, len(FAULTS) - 1), min_size=2, max_size=5, unique=True))
def test_several_faults_at_once_keep_every_line_well_formed_and_clean(
    chosen: list[int],
) -> None:
    files = {**BASE, "order.yaml": "sequence: [a, b]\n"}
    for index in chosen:
        name, text = FAULTS[index]
        files[name] = text
    with tempfile.TemporaryDirectory() as root:
        paths = make_paths(Path(root))
        paths.filters_dir.mkdir()
        for name, text in files.items():
            target = (
                paths.order_file if name == "order.yaml" else paths.filters_dir / name
            )
            target.write_text(text)
        issues = check_declared(paths)
    assert issues
    assert all(LINE.fullmatch(line) for line in issues)
    assert MARKER not in "".join(issues)


@given(
    st.text(max_size=30),
    st.text(max_size=30),
    st.sampled_from(["script", "enabled", "yaml", "key", "order-shape"]),
)
def test_a_planted_marker_never_reaches_an_issue_line(
    junk: str, more: str, where: str
) -> None:  # Unit 10 BR-4
    # Names and order entries are shown by design (FR-CHK.4); every other value is not.
    planted = f"{MARKER}{junk}"
    text = {
        "script": yaml.safe_dump({"name": "a", "raw_sieve": f'"{planted}\n{{'}),
        "enabled": yaml.safe_dump(
            {"name": "a", "raw_sieve": "keep;", "enabled": planted}
        ),
        "yaml": f"name: [{planted}\n{more}",
        "key": yaml.safe_dump({"name": "a", "raw_sieve": "keep;", f"{planted} ": more}),
        "order-shape": yaml.safe_dump({"name": "a", "raw_sieve": "keep;"}),
    }[where]
    order = (
        f"sequence: {yaml.safe_dump([{planted: more}])}"
        if where == "order-shape"
        else "sequence: [a]\n"
    )
    with tempfile.TemporaryDirectory() as root:
        paths = make_paths(Path(root))
        paths.filters_dir.mkdir()
        (paths.filters_dir / "a.yaml").write_text(text)
        paths.order_file.write_text(order)
        issues = check_declared(paths)
    assert issues
    assert MARKER not in "".join(issues)


def test_a_structured_key_is_an_unreadable_file_not_a_crash(
    paths: AccountPaths,
) -> None:
    write_files(
        paths, {"a": "? [x]\n: 1\nname: a\nraw_sieve: keep;\n"}, {"sequence": []}
    )
    assert check_declared(paths)[0].startswith("a.yaml: -: cannot read as YAML")
