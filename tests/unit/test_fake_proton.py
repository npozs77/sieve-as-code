"""The fake is shared by later units: pin the behaviour they rely on."""

import pytest

from sieve_as_code._client import ProtonClient
from sieve_as_code._model import ClientError
from tests.fake_proton import INVALID_SIEVE, FakeProton


def test_reorder_puts_named_filters_first_and_keeps_the_rest_in_order(
    fake_proton: FakeProton,
) -> None:
    for name in "abcd":
        fake_proton.add_filter(name)
    ProtonClient("proton", "work").reorder_filters(["f3"])
    assert fake_proton.names() == ["c", "a", "b", "d"]


def test_reorder_to_the_current_order_is_rejected(fake_proton: FakeProton) -> None:
    for name in "abc":
        fake_proton.add_filter(name)
    with pytest.raises(ClientError, match="already in that order"):
        ProtonClient("proton", "work").reorder_filters(["f1", "f2"])
    assert fake_proton.names() == ["a", "b", "c"]


def test_reorder_naming_an_unknown_filter_is_exit_3(fake_proton: FakeProton) -> None:
    for name in "ab":
        fake_proton.add_filter(name)
    with pytest.raises(ClientError) as raised:
        ProtonClient("proton", "work").reorder_filters(["f2", "nope"])
    assert raised.value.exit_code == 3 and fake_proton.names() == ["a", "b"]


def test_an_invalid_script_changes_nothing(fake_proton: FakeProton) -> None:
    client = ProtonClient("proton", "work")
    live_id = client.create_filter("n", "keep;")
    for call in (
        lambda: client.create_filter("bad", INVALID_SIEVE),
        lambda: client.update_filter(live_id, INVALID_SIEVE),
    ):
        with pytest.raises(ClientError, match="Invalid filter representation"):
            call()
    assert fake_proton.names() == ["n"]
    assert client.get_filter(live_id).raw_sieve == "keep;"


def test_changes_are_visible_to_the_next_list(fake_proton: FakeProton) -> None:
    client = ProtonClient("proton", "work")
    live_id = client.create_filter("n", "keep;")
    client.disable_filter(live_id)
    assert [(r.name, r.enabled) for r in client.list_filters()] == [("n", False)]
    client.delete_filter(live_id)
    assert client.list_filters() == []


def test_unknown_filter_is_exit_3(fake_proton: FakeProton) -> None:
    with pytest.raises(ClientError) as raised:
        ProtonClient("proton", "work").get_filter("nope")
    assert raised.value.exit_code == 3


def test_filters_are_found_by_name_or_id(fake_proton: FakeProton) -> None:
    live_id = fake_proton.add_filter("Receipts", "stop;")
    client = ProtonClient("proton", "work")
    assert client.get_filter("Receipts") == client.get_filter(live_id)


@pytest.mark.parametrize(
    ("args", "code"),
    [(["update", "-f1", "--sieve", "-"], 1), (["delete", "-f1", "--yes"], 3)],
)
def test_flags_after_a_dash_leading_id_are_rejected(
    fake_proton: FakeProton, args: list[str], code: int
) -> None:
    fake_proton.id_prefix = "-f"
    fake_proton.add_filter("n")
    with pytest.raises(ClientError) as raised:
        ProtonClient("proton", "work")._run(
            ("mail", "settings", "filters", args[0]), *args[1:], stdin="stop;"
        )
    assert raised.value.exit_code == code
    assert fake_proton.names() == ["n"]
