"""Live smoke tests (NFR-TEST.2); run with `make live`."""

import pytest
import yaml

from sieve_as_code import cli
from sieve_as_code._model import ClientError
from tests.live.conftest import Live, scratch

KEEP = "keep;"
STOP = "stop;"


def live_names(live: Live) -> list[str]:
    return [ref.name for ref in live.client.list_filters()]


# Filters are created disabled unless a test needs one enabled: a free plan allows
# one active filter, and refuses any create while one is active.


def create(live: Live, suffix: str) -> str:
    return live.client.create_filter(scratch(suffix), KEEP, enabled=False)


def declare(live: Live, **scripts: str) -> None:
    live.paths.filters_dir.mkdir(parents=True, exist_ok=True)
    for name, script in scripts.items():
        entry = {"name": name, "enabled": False, "raw_sieve": script}
        (live.paths.filters_dir / f"{name}.yaml").write_text(yaml.safe_dump(entry))
    live.paths.order_file.write_text(yaml.safe_dump({"sequence": list(scripts)}))


def test_create_update_enable_disable_delete(live: Live) -> None:
    name = scratch("crud")
    live_id = live.client.create_filter(name, KEEP, enabled=False)
    assert [r.enabled for r in live.client.list_filters() if r.name == name] == [False]
    live.client.enable_filter(live_id)
    live.client.update_filter(live_id, STOP)
    assert live.client.get_filter(live_id).raw_sieve.strip() == STOP
    live.client.disable_filter(live_id)
    assert [r.enabled for r in live.client.list_filters() if r.name == name] == [False]
    live.client.delete_filter(live_id)
    assert name not in live_names(live)


def test_reorder(clean_account: Live) -> None:
    first, second = create(clean_account, "a"), create(clean_account, "b")
    clean_account.client.reorder_filters([second, first])
    assert live_names(clean_account) == [scratch("b"), scratch("a")]


def test_reorder_to_the_current_order_is_refused(clean_account: Live) -> None:
    first, second = create(clean_account, "a"), create(clean_account, "b")
    with pytest.raises(ClientError, match="already in that order"):
        clean_account.client.reorder_filters([first, second])
    assert live_names(clean_account) == [scratch("a"), scratch("b")]


def test_message_listing_parses(live: Live) -> None:
    """Read-only. No assert on the rows: a failure would print private mail."""
    live.client.list_messages()  # raises ClientError on any unexpected listing


def test_backup_snapshot_holds_the_live_filter(live: Live) -> None:
    create(live, "snap")
    assert cli.main(["backup"]) == 0
    snapshots = list(live.paths.backups_dir.glob("*.json"))
    assert len(snapshots) == 1 and scratch("snap") in snapshots[0].read_text()


def test_import_live_filter_and_sieve_file(live: Live) -> None:
    name = scratch("imp")
    create(live, "imp")
    assert cli.main(["import", name, "--force"]) == 0
    written = yaml.safe_load((live.paths.filters_dir / f"{name}.yaml").read_text())
    assert written["raw_sieve"].strip() == KEEP
    source = live.paths.filters_dir.parent / f"{scratch('file')}.sieve"
    source.write_text(STOP + "\n")
    assert cli.main(["import", "--sieve", str(source)]) == 0
    assert (live.paths.filters_dir / f"{scratch('file')}.yaml").exists()


def test_apply_then_restore_round_trip(clean_account: Live) -> None:
    declare(clean_account, **{scratch("rt"): KEEP})
    assert cli.main(["apply", "--yes"]) == 0
    assert live_names(clean_account) == [scratch("rt")]
    assert cli.main(["restore", "--yes"]) == 0
    assert live_names(clean_account) == []


def test_apply_adds_at_the_end_then_in_the_middle(clean_account: Live) -> None:
    first, second, third, middle = (scratch(s) for s in ("m", "z", "b", "q"))
    clean_account.client.create_filter(first, KEEP, enabled=False)
    for names in ((first, second, third), (first, middle, second, third)):
        declare(clean_account, **dict.fromkeys(names, KEEP))
        assert cli.main(["apply", "--yes"]) == 0
        assert live_names(clean_account) == list(names)
        assert cli.main(["plan"]) == 0


def test_invalid_script_is_rejected_and_leaves_no_filter(clean_account: Live) -> None:
    declare(clean_account, **{scratch("bad"): "frobnicate;"})
    assert cli.main(["apply", "--yes"]) == 1
    assert live_names(clean_account) == []
    with pytest.raises(ClientError, match=": Error: "):  # Unit 2 BR-10
        clean_account.client.create_filter(scratch("bad"), "frobnicate;")
    assert scratch("bad") not in live_names(clean_account)
