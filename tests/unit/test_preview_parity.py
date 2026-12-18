"""Unit 11 BR-1 to BR-6: preview of lists, comparators, no-op flags and counts."""

import json
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from sieve_as_code import cli
from sieve_as_code._client import ProtonClient, connect
from sieve_as_code._model import ClientError
from sieve_as_code._retroactive import audit_all, preview
from sieve_as_code._settings import AccountPaths
from tests.fake_proton import FakeProton
from tests.unit.test_retroactive import NEWS, NEWS_RULE, RETURNING_GUARD, mail

FRESH = settings(
    suppress_health_check=[HealthCheck.function_scoped_fixture], max_examples=25
)
LISTED = 'if header :list "from" ":addrbook:personal?label=Team" { fileinto "News"; }'
ACTING = 'if address :domain "from" "news.example" {{ {}expire "day" "30"; }}\n'
REQUIRE = 'require ["fileinto", "imap4flags", "vnd.proton.expire"];\n'


@pytest.fixture
def client(fake_proton: FakeProton, work_account: AccountPaths) -> ProtonClient:
    fake_proton.folders.append({"id": "F1", "name": "News", "path": "News"})
    return connect(work_account)


def group_calls(fake: FakeProton) -> list[Any]:
    return [c for c in fake.calls if c.path[0] == "contacts"]


# Unit 8 BR-36, Unit 2 BR-22


def test_a_list_test_previews_group_members_ignoring_case(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    fake_proton.add_filter("L", REQUIRE + LISTED)
    fake_proton.groups["Team"] = ["Alice@Team.Example"]
    mail(fake_proton, "in", from_address="alice@team.example")
    mail(fake_proton, "out", from_address="bob@team.example")
    shown = preview(work_account, client, "L")
    assert [e.message_id for e in shown.entries] == ["in"]
    assert not shown.approximate


def test_a_group_is_read_once_per_call_and_only_when_needed(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:  # Unit 11 BR-3
    fake_proton.groups["Team"] = []
    fake_proton.add_filter("A", REQUIRE + LISTED)
    fake_proton.add_filter("B", REQUIRE + LISTED)
    fake_proton.add_filter("C", NEWS)
    mail(fake_proton, "m1")
    audit_all(work_account, client)
    assert len(group_calls(fake_proton)) == 1
    fake_proton.calls.clear()
    preview(work_account, client, "C")
    assert group_calls(fake_proton) == []


def test_a_group_proton_refuses_is_not_previewable_without_naming_it(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:  # Unit 11 BR-4
    fake_proton.add_filter("L", REQUIRE + LISTED)
    mail(fake_proton, "m1")
    shown = preview(work_account, client, "L")
    assert (shown.previewable, shown.reason) == (False, "contact group not readable")
    row = audit_all(work_account, client).rows[0]
    assert row.changes is None and "Team" not in str(row.note)


def test_a_malformed_group_answer_propagates(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:  # Unit 11 BR-4
    fake_proton.add_filter("L", REQUIRE + LISTED)
    fake_proton.outputs["contacts groups get"] = json.dumps({"members": [{}]})
    mail(fake_proton, "m1")
    with pytest.raises(ClientError, match="unexpected proton output"):
        preview(work_account, client, "L")


def test_no_group_name_or_address_reaches_the_audit_log(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:  # NFR-SAFE.2
    fake_proton.add_filter("L", REQUIRE + LISTED)
    fake_proton.groups["Team"] = ["secret.member@team.example"]
    mail(fake_proton, "m1", from_address="secret.member@team.example")
    audit_all(work_account, client)
    log = work_account.audit_log.read_text(encoding="utf-8")
    assert "Team" not in log and "secret.member" not in log


# Unit 8 BR-35


def test_comparators_octet_exact_unicode_approximate(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    octet = 'address :comparator "i;octet" :is "from" "m1@NEWS.example"'
    folded = 'address :comparator "i;unicode-casemap" :is "from" "m1@NEWS.example"'
    fake_proton.add_filter("O", f'if {octet} {{ fileinto "News"; }}')
    fake_proton.add_filter("U", f'if {folded} {{ fileinto "News"; }}')
    mail(fake_proton, "m1")
    exact, approximate = (preview(work_account, client, n) for n in ("O", "U"))
    assert exact.entries == () and not exact.approximate
    assert len(approximate.entries) == 1 and approximate.approximate_by == (
        "comparator",
    )
    rows = {r.name: r.note for r in audit_all(work_account, client).rows}
    assert rows == {"O": None, "U": "approximate: comparator"}


def test_an_unknown_comparator_is_not_previewable(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    script = 'if header :comparator "i;ascii-numeric" :is "subject" "1" { stop; }'
    fake_proton.add_filter("N", script)
    mail(fake_proton, "m1")
    shown = preview(work_account, client, "N")
    assert shown.reason == ":comparator at line 1"


# Unit 8 BR-34


@pytest.mark.parametrize(
    "test", ['address :domain :is "to" "x.org"', 'address :matches "to" "t@x.org"']
)
def test_a_to_test_with_a_part_or_plain_matches_uses_the_search(
    fake_proton: FakeProton,
    client: ProtonClient,
    work_account: AccountPaths,
    test: str,
) -> None:
    fake_proton.add_filter("T", f'if {test} {{ fileinto "News"; }}')
    mail(fake_proton, "hit")
    mail(fake_proton, "miss")
    fake_proton.recipients = {"hit": ["t@x.org"]}
    shown = preview(work_account, client, "T")
    assert [e.message_id for e in shown.entries] == ["hit"]
    assert shown.approximate_by == ("recipient search",)


# Unit 8 BR-37


def test_other_flag_names_count_as_no_ops_and_never_as_changes(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    fake_proton.add_filter("F", REQUIRE + 'addflag "\\\\Order";')
    mail(fake_proton, "m1")
    mail(fake_proton, "m2")
    shown = preview(work_account, client, "F")
    assert (shown.entries, shown.already, shown.noop_flags) == ((), 0, 2)
    assert audit_all(work_account, client).rows[0].noop_flags == 2


# Unit 8 BR-38, Unit 11 BR-5


def test_visible_expiry_only_already_and_drafts_split_the_acted_on_messages(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    fake_proton.add_filter("S", REQUIRE + ACTING.format('fileinto "News"; '))
    mail(fake_proton, "move", labels=["5", "0"])
    mail(fake_proton, "draft", labels=["1", "8", "0"])
    mail(fake_proton, "placed", labels=["5", "F1"])
    mail(fake_proton, "other", from_address="a@else.example")
    shown = preview(work_account, client, "S")
    assert sorted(e.message_id for e in shown.entries) == ["draft", "move", "placed"]
    assert (shown.visible, shown.expiry_only, shown.already, shown.drafts) == (
        2,
        1,
        0,
        1,
    )
    row = audit_all(work_account, client).rows[0]
    assert (row.changes, row.visible, row.expiry_only, row.drafts) == (3, 2, 1, 1)


def test_a_matched_message_with_nothing_left_is_already_there(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    fake_proton.add_filter("N", NEWS)
    mail(fake_proton, "placed", labels=["5", "F1"])
    shown = preview(work_account, client, "N")
    assert (shown.entries, shown.already) == ((), 1)
    assert audit_all(work_account, client).rows[0].already == 1


@FRESH
@given(
    st.lists(
        st.tuples(st.booleans(), st.booleans(), st.booleans(), st.booleans()),
        max_size=8,
    )
)
def test_the_preview_and_the_audit_count_alike_and_partition(
    fake_proton: FakeProton,
    client: ProtonClient,
    work_account: AccountPaths,
    spec: list[tuple[bool, bool, bool, bool]],
) -> None:  # Unit 11 BR-2, BR-6
    fake_proton.messages.clear()
    fake_proton.filters.clear()
    fake_proton.add_filter("P", REQUIRE + ACTING.format('addflag "\\\\Seen"; '))
    for n, (matches, unread, placed, draft) in enumerate(spec):
        labels = ["5", "F1" if placed else "0", *(["8"] if draft else [])]
        sender = f"m{n}@news.example" if matches else "x@else.example"
        mail(
            fake_proton, f"m{n}", from_address=sender, unread=int(unread), labels=labels
        )
    shown = preview(work_account, client, "P")
    row = audit_all(work_account, client).rows[0]
    matched = sum(m for m, *_ in spec)
    assert row.changes == len(shown.entries)
    assert (row.visible, row.expiry_only, row.already) == (
        shown.visible,
        shown.expiry_only,
        shown.already,
    )
    assert shown.visible + shown.expiry_only + shown.already == matched
    assert row.drafts == shown.drafts


# Unit 8 BR-39
@pytest.mark.parametrize(
    ("script", "spam_label", "approximate"),
    [
        (NEWS, True, True),  # unguarded: a Spam entry is listed
        (RETURNING_GUARD + NEWS_RULE, True, True),  # guarded: Spam is excluded
        (NEWS, False, False),  # no Spam message at all
        (RETURNING_GUARD + NEWS_RULE, False, False),
    ],
)
def test_a_preview_where_spam_decides_the_outcome_is_approximate(
    fake_proton: FakeProton,
    client: ProtonClient,
    work_account: AccountPaths,
    script: str,
    spam_label: bool,
    approximate: bool,
) -> None:
    fake_proton.add_filter("S", script)
    mail(fake_proton, "m1", labels=["5", "4" if spam_label else "0"])
    shown = preview(work_account, client, "S")
    assert shown.approximate is approximate
    assert ("spam handling" in shown.approximate_by) is approximate
    note = audit_all(work_account, client).rows[0].note
    assert (note == "approximate: spam handling") is approximate
    assert (
        any("classed as spam" in line for line in cli._preview_lines(shown))
        is approximate
    )


def test_an_unmatched_spam_message_does_not_make_a_preview_approximate(
    fake_proton: FakeProton, client: ProtonClient, work_account: AccountPaths
) -> None:
    fake_proton.add_filter("S", NEWS)
    mail(fake_proton, "other", labels=["5", "4"], from_address="a@else.example")
    assert not preview(work_account, client, "S").approximate
