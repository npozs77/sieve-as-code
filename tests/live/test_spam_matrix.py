"""Issue #16: what a retroactive run does to a Spam message, per guard and action.

Each cell sends two throwaway messages to the account itself, moves one to Spam,
runs one throwaway filter with `filters apply`, and compares what happened to the
Spam message with what `preview` predicted. The Inbox message is the control that
tells us the run reached our messages. Messages Proton itself classed as spam
cannot be arranged here and stay untested.
"""

import json
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from sieve_as_code._retroactive import preview
from sieve_as_code._settings import proton_cli
from tests.live.conftest import Live, scratch

REQUIRE = (
    'require ["fileinto", "imap4flags", "vnd.proton.expire", "include", "environment", '
    '"variables", "relational", "comparator-i;ascii-numeric", "spamtest"];\n'
)
GUARD = (
    'if allof (environment :matches "vnd.proton.spam-threshold" "*", '
    'spamtest :value "ge" :comparator "i;ascii-numeric" "${1}") '
)
GUARDS = {"return": GUARD + "{ return; }\n", "empty": GUARD + "{ }\n", "none": ""}
ACTIONS = {
    "star": 'addflag "\\\\Flagged";',
    "move": 'fileinto "Archive";',
    "expire": 'expire "day" "30";',
}
WAIT_SECONDS = 240


def proton(live: Live, *args: str) -> Any:
    """One `proton` call against the account under test; the parsed JSON answer."""
    argv = [proton_cli(), "--profile", live.paths.account, "--no-input"]
    done = subprocess.run(
        [*argv, "--output", "json", *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    return json.loads(done.stdout) if done.stdout.strip() else {}


def message_state(live: Live, message_id: str) -> dict[str, Any]:
    answer = proton(live, "api", "GET", f"/mail/v4/messages/{message_id}")
    return dict(answer.get("Message", answer))


def changed(action: str, state: dict[str, Any]) -> bool:
    labels = set(state["LabelIDs"])
    if action == "star":
        return "10" in labels
    if action == "move":
        return "6" in labels and "4" not in labels
    return bool(state["ExpirationTime"])


def wait_for(condition: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(5)
    pytest.fail(f"timed out waiting for {what}", pytrace=False)


def delete_messages(live: Live, ids: list[str]) -> None:
    """Remove throwaway messages for good; a failure here must not hide a result."""
    if ids:
        argv = [proton_cli(), "--profile", live.paths.account, "--no-input"]
        subprocess.run(
            [*argv, "mail", "messages", "delete", *ids, "--yes"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )


@pytest.fixture
def seeds(live: Live) -> Iterator[Callable[[str], list[str]]]:
    """Send two throwaway messages with one subject; delete them afterwards."""
    sent: list[str] = []

    def send_two(subject: str) -> list[str]:
        target = proton(live, "account", "get")["email"]
        for number in (1, 2):
            body = f"throwaway message {number}"
            args = ["--to", target, "--subject", subject, "--body", body]
            proton(live, "mail", "messages", "send", *args)

        def ids() -> list[str]:
            return [
                r["id"] for r in live.client.list_messages() if r["subject"] == subject
            ]

        wait_for(lambda: len(ids()) >= 2, "the two seed messages")
        found = ids()
        sent.extend(found)
        return found

    yield send_two
    delete_messages(live, sent)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("guard", GUARDS)
def test_a_run_treats_spam_as_the_preview_predicts(
    live: Live, seeds: Callable[[str], list[str]], guard: str, action: str
) -> None:
    tag = uuid.uuid4().hex[:12]
    subject = scratch(f"spam-{tag}")
    control, spam = seeds(subject)
    proton(live, "mail", "messages", "move", spam, "--into", "spam")
    wait_for(lambda: "4" in message_state(live, spam)["LabelIDs"], "the move to Spam")
    script = (
        REQUIRE
        + GUARDS[guard]
        + f'if header :contains "subject" "{subject}" {{ {ACTIONS[action]} }}\n'
    )
    name = scratch(f"spam-{guard}-{action}-{tag}")
    live_id = live.client.create_filter(name, script, True)
    shown = preview(live.paths, live.client, name)
    predicted = spam in {entry.message_id for entry in shown.entries}
    live.client.apply_retroactively(live_id)
    wait_for(lambda: changed(action, message_state(live, control)), "the control")
    time.sleep(15)  # the control is done; give the Spam message time to follow
    actual = changed(action, message_state(live, spam))
    print(f"MATRIX guard={guard} action={action} predicted={predicted} actual={actual}")
    assert shown.approximate_by.count("spam handling") == 1
    assert actual == predicted, (guard, action)
