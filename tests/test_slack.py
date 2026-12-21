import urllib.error

import pytest

from job_bot import slack
from job_bot.slack import SlackPostError, escape_slack_text, format_listing_message, post_listings, post_message
from tests.factories import make_listing


def test_escape_replaces_markup_characters():
    assert escape_slack_text("AT&T <R&D>") == "AT&amp;T &lt;R&amp;D&gt;"


def test_escape_does_not_double_escape():
    assert escape_slack_text("<") == "&lt;"


def test_escape_leaves_plain_text_alone():
    assert escape_slack_text("Jane Street — Quant Intern") == "Jane Street — Quant Intern"


def test_format_listing_message_matches_requested_layout():
    listing = make_listing(company_name="Acme", title="SWE Intern", url="https://example.com/apply")
    assert format_listing_message(listing) == "*New posting:* Acme — SWE Intern\nhttps://example.com/apply"


def test_format_listing_message_escapes_fields():
    listing = make_listing(company_name="AT&T", title="Intern <Remote>", url="https://x.com/?a=1&b=2")
    assert format_listing_message(listing) == "*New posting:* AT&amp;T — Intern &lt;Remote&gt;\nhttps://x.com/?a=1&amp;b=2"


def test_format_listing_message_handles_missing_or_null_fields():
    assert format_listing_message({"id": "x", "title": None}) == "*New posting:* Unknown company — Untitled role\n"


@pytest.fixture
def sent_payloads(monkeypatch):
    payloads = []
    monkeypatch.setattr(slack, "post_json", lambda url, payload: payloads.append((url, payload)))
    return payloads


def test_post_message_sends_text_payload(sent_payloads):
    post_message("https://hooks.example.com/x", "hello")
    assert sent_payloads == [("https://hooks.example.com/x", {"text": "hello"})]


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.HTTPError("https://hooks.example.com/x", 429, "Too Many Requests", {}, None),
        urllib.error.HTTPError("https://hooks.example.com/x", 404, "no_service", {}, None),
        urllib.error.URLError("no network"),
        TimeoutError("timed out"),
        ValueError("unknown url type: 'not-a-url'"),
    ],
)
def test_post_message_wraps_errors(monkeypatch, error):
    def failing_post_json(url, payload):
        raise error

    monkeypatch.setattr(slack, "post_json", failing_post_json)
    with pytest.raises(SlackPostError):
        post_message("https://hooks.example.com/x", "hello")


@pytest.fixture
def sleeps(monkeypatch):
    durations = []
    monkeypatch.setattr(slack.time, "sleep", durations.append)
    return durations


def test_post_listings_posts_each_listing_and_pauses_between(sent_payloads, sleeps):
    posted = post_listings([make_listing(id="a"), make_listing(id="b"), make_listing(id="c")], "https://hooks.example.com/x", pause_seconds=1.5)
    assert posted == {"a", "b", "c"}
    assert len(sent_payloads) == 3
    assert sleeps == [1.5, 1.5]


def test_post_listings_with_nothing_to_post(sent_payloads, sleeps):
    assert post_listings([], "https://hooks.example.com/x") == set()
    assert sent_payloads == []
    assert sleeps == []


def test_post_listings_stops_at_first_failure(monkeypatch, sleeps, capsys):
    attempted = []

    def fake_post_message(url, text):
        attempted.append(text)
        if len(attempted) == 2:
            raise SlackPostError("HTTP Error 429")

    monkeypatch.setattr(slack, "post_message", fake_post_message)
    posted = post_listings([make_listing(id="a"), make_listing(id="b"), make_listing(id="c")], "https://hooks.example.com/x")
    assert posted == {"a"}
    assert len(attempted) == 2
    assert "listing b" in capsys.readouterr().err
