"""Unit 10 BR-1 to BR-4, BR-6: the offline check collects every issue."""

import tempfile
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sieve_as_code._declared import check_declared, load_declared
from sieve_as_code._model import ValidationError
from sieve_as_code._settings import AccountPaths
from tests.unit.test_declared import entry, make_paths, write_files

SECRET = "SENTINEL-SCRIPT-TEXT"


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
            "text": "name: [",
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
        "text.yaml: -: cannot read as YAML (line 1)",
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


@given(st.text(min_size=1, max_size=40).filter(lambda t: t.strip()))
def test_issues_never_contain_script_or_yaml_text(junk: str) -> None:  # BR-4
    marked = f"{SECRET}{junk}"
    with tempfile.TemporaryDirectory() as root:
        files = make_paths(Path(root))
        write_files(files, {"a": entry("a", f'"{marked}\n{{')}, {"sequence": ["a"]})
        (files.filters_dir / "b.yaml").write_text(f"name: [{marked}\n")
        issues = check_declared(files)
    assert issues
    assert SECRET not in "".join(issues)
