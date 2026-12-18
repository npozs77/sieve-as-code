"""Issue #11: two live filters with one name, through import, plan, apply, restore."""

from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sieve_as_code._apply import apply_plan
from sieve_as_code._backup import write_backup
from sieve_as_code._client import ProtonClient, connect
from sieve_as_code._importer import import_live
from sieve_as_code._live import _number_duplicates
from sieve_as_code._model import Filter
from sieve_as_code._plan import plan
from sieve_as_code._restore import restore
from sieve_as_code._settings import AccountPaths
from tests.fake_proton import FakeProton

WRITES = {"create", "update", "delete", "enable", "disable", "reorder"}
FIRST, SECOND = "# first\nstop;\n", "# second\nstop;\n"


@pytest.fixture
def client(fake_proton: FakeProton, work_account: AccountPaths) -> ProtonClient:
    fake_proton.add_filter("Rule", FIRST)
    fake_proton.add_filter("Rule", SECOND)
    return connect(work_account)


def writes(fake: FakeProton) -> list[tuple[str, tuple[str, ...]]]:
    return [(c.verb, tuple(c.argv)) for c in fake.calls if c.verb in WRITES]


def scripts(fake: FakeProton) -> dict[str, str]:
    return {e["id"]: e["sieve"] for e in fake.filters}


def imported(paths: AccountPaths, client: ProtonClient) -> None:
    report = import_live(paths, client)
    assert report.ok and [r.name for r in report.renamed] == ["Rule (1)"]


def test_import_writes_both_under_their_listed_names(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    imported(work_account, client)
    files = sorted(p.name for p in work_account.filters_dir.glob("*.yaml"))
    assert len(files) == 2
    order = work_account.order_file.read_text(encoding="utf-8")
    assert "Rule (1)" in order
    assert [e["name"] for e in fake_proton.filters] == ["Rule", "Rule"]  # BR-2
    assert writes(fake_proton) == []


def test_plan_right_after_import_is_clean(
    client: ProtonClient, work_account: AccountPaths
) -> None:
    imported(work_account, client)
    result = plan(work_account, client)
    assert result.outcome == "clean"
    assert (result.entries, result.reorder, result.informational) == ((), None, ())


def test_apply_after_import_writes_nothing(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    imported(work_account, client)
    report = apply_plan(work_account, client, True, True)
    assert report.ok and report.succeeded == ()
    assert writes(fake_proton) == []


def edit(paths: AccountPaths, name: str, old: str, new: str) -> None:
    for path in paths.filters_dir.glob("*.yaml"):
        text = path.read_text(encoding="utf-8")
        if f"name: {name}\n" in text or f"name: '{name}'\n" in text:
            path.write_text(text.replace(old, new), encoding="utf-8")
            return
    raise AssertionError(name)


def test_a_change_to_the_second_touches_only_the_second(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    imported(work_account, client)
    edit(work_account, "Rule (1)", "second", "changed")
    assert apply_plan(work_account, client, True, False).ok
    assert [e["sieve"].strip() for e in fake_proton.filters] == [
        FIRST.strip(),
        "# changed\nstop;",
    ]
    assert [v for v, _ in writes(fake_proton)] == ["update"]


@pytest.mark.parametrize("allow_delete", [False, True])
def test_removing_the_second_deletes_or_disables_only_the_second(
    client: ProtonClient,
    work_account: AccountPaths,
    fake_proton: FakeProton,
    allow_delete: bool,
) -> None:
    imported(work_account, client)
    keep = fake_proton.filters[0]["id"]
    for path in work_account.filters_dir.glob("*.yaml"):
        if "second" in path.read_text(encoding="utf-8"):
            path.unlink()
    work_account.order_file.write_text("sequence:\n- Rule\n", encoding="utf-8")
    assert apply_plan(work_account, client, True, allow_delete).ok
    assert (
        fake_proton.filters[0]["id"] == keep and fake_proton.filters[0]["status"] == 1
    )
    if allow_delete:
        assert [e["id"] for e in fake_proton.filters] == [keep]
    else:
        assert [e["status"] for e in fake_proton.filters] == [1, 0]


def test_swapping_the_two_converges_to_a_clean_plan(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    imported(work_account, client)
    work_account.order_file.write_text(
        "sequence:\n- Rule (1)\n- Rule\n", encoding="utf-8"
    )
    report = apply_plan(work_account, client, True, False)
    assert report.ok
    after = plan(work_account, client)
    assert after.outcome == "clean", after
    assert [e["sieve"] for e in fake_proton.filters] == [SECOND, FIRST]


def test_restore_brings_both_back(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    snapshot = write_backup(work_account, client).path
    gone = fake_proton.filters.pop()
    fake_proton.filters[0]["sieve"] = "# drifted\nstop;\n"
    report = restore(snapshot, work_account, client, True)
    assert report.ok, report
    assert sorted(e["sieve"] for e in fake_proton.filters) == sorted([FIRST, SECOND])
    assert gone["sieve"] == SECOND
    assert [e["name"] for e in fake_proton.filters] == [
        "Rule",
        "Rule (1)",
    ]  # named as listed


def test_restore_over_two_unchanged_filters_writes_nothing(
    client: ProtonClient, work_account: AccountPaths, fake_proton: FakeProton
) -> None:
    snapshot: Path = write_backup(work_account, client).path
    fake_proton.calls.clear()
    report = restore(snapshot, work_account, client, True)
    assert report.ok and writes(fake_proton) == []


@given(st.permutations(["a", "b", "c", "d"]))
def test_a_name_stays_with_its_filter_whatever_the_order(ids: list[str]) -> None:
    filters = tuple(Filter("Rule", f"# {i}\nstop;", True, live_id=i) for i in ids)
    numbered, _ = _number_duplicates(filters)
    assert {f.live_id: f.name for f in numbered} == {
        "a": "Rule",
        "b": "Rule (1)",
        "c": "Rule (2)",
        "d": "Rule (3)",
    }
