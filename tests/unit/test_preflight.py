"""Unit 10 BR-5, BR-7 and Unit 9 BR-21, BR-22: the check runs before any session."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

import sieve_as_code as api
from sieve_as_code._model import ValidationError
from sieve_as_code._settings import AccountPaths
from tests.fake_proton import FakeProton

Call = Callable[[], Any]


@pytest.fixture
def account(
    fake_proton: FakeProton, work_account: AccountPaths, monkeypatch: pytest.MonkeyPatch
) -> AccountPaths:
    monkeypatch.setenv("SIEVE_AS_CODE_ACCOUNT", "work")
    return work_account


def declare(paths: AccountPaths, script: str) -> None:
    paths.filters_dir.mkdir(parents=True, exist_ok=True)
    entry = {"name": "a", "raw_sieve": script}
    (paths.filters_dir / "a.yaml").write_text(yaml.safe_dump(entry))
    paths.order_file.write_text(yaml.safe_dump({"sequence": ["a"]}))


WRAPPERS: dict[str, Call] = {
    "plan": lambda: api.plan(),
    "apply": lambda: api.apply(confirmed=True),
    "import_live": lambda: api.import_live(),
    "import_sieve_files": lambda: api.import_sieve_files([]),
    "apply_retroactive": lambda: api.apply_retroactive(
        "a", confirmed_name="a", reason="r"
    ),
}


@pytest.mark.parametrize("name", WRAPPERS)
def test_a_failing_check_stops_before_any_proton_call(
    account: AccountPaths, fake_proton: FakeProton, name: str
) -> None:  # BR-5
    declare(account, "if true {")
    with pytest.raises(ValidationError) as error:
        WRAPPERS[name]()
    assert error.value.issues == ("a.yaml: raw_sieve: line 1: unbalanced '{'",)
    assert fake_proton.calls == []


def test_plan_audit_logs_invalid_when_the_check_fails(
    account: AccountPaths, fake_proton: FakeProton
) -> None:  # BR-5, FR-PLAN.4
    declare(account, "if true {")
    with pytest.raises(ValidationError):
        api.plan()
    record = json.loads(account.audit_log.read_text())
    assert (record["kind"], record["outcome"], record["detail"]) == (
        "check",
        "invalid",
        {},
    )


def test_a_failing_audit_write_does_not_hide_the_check_issues(
    account: AccountPaths, fake_proton: FakeProton
) -> None:  # BR-5
    declare(account, "if true {")
    account.audit_log.mkdir(parents=True)
    with pytest.raises(ValidationError) as error:
        api.plan()
    assert error.value.issues


def test_other_commands_do_not_audit_a_failed_check(
    account: AccountPaths, fake_proton: FakeProton
) -> None:
    declare(account, "if true {")
    with pytest.raises(ValidationError):
        api.apply()
    assert not account.audit_log.exists()


def test_a_clean_set_reaches_proton(
    account: AccountPaths, fake_proton: FakeProton
) -> None:
    declare(account, "keep;")
    assert api.plan().outcome == "drift"
    assert fake_proton.calls


@pytest.mark.parametrize("name", ["import_live", "apply_retroactive"])
def test_commands_that_work_without_declared_files_skip_an_absent_set(
    account: AccountPaths, fake_proton: FakeProton, name: str
) -> None:  # Unit 10 BR-3
    try:
        WRAPPERS[name]()
    except ValidationError as error:
        assert not error.issues
    assert fake_proton.calls


def test_a_bad_account_name_is_not_an_issue_list(account: AccountPaths) -> None:  # BR-7
    with pytest.raises(ValidationError) as error:
        api.check_declared(account="../x")
    assert error.value.issues == ()


def test_check_declared_is_offline_and_returns_a_frozen_report(
    account: AccountPaths, fake_proton: FakeProton, tmp_path: Path
) -> None:  # Unit 9 BR-21
    declare(account, "if true {")
    report = api.check_declared()
    assert not report.clean and len(report.issues) == 1
    assert fake_proton.calls == [] and not account.audit_log.exists()
    declare(account, "keep;")
    assert api.check_declared().clean
