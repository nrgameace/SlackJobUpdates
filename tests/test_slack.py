import urllib.error

import pytest

from job_bot import slack
from job_bot.slack import SlackPostError, escape_slack_text, format_category, format_job_link, format_listing_message, format_locations, post_listings, post_message
from tests.factories import make_listing


def test_escape_replaces_markup_characters():
    assert escape_slack_text("AT&T <R&D>") == "AT&amp;T &lt;R&amp;D&gt;"


def test_escape_does_not_double_escape():
    assert escape_slack_text("<") == "&lt;"


def test_escape_leaves_plain_text_alone():
    assert escape_slack_text("Jane Street — Quant Intern") == "Jane Street — Quant Intern"


def test_format_listing_message_uses_company_role_category_location_link_lines():
    listing = make_listing(company_name="Acme", title="SWE Intern", category="Software", locations=["New York, NY"], url="https://example.com/apply")
    expected = "*Acme*\nSWE Intern\n💻 Software Engineering\nNew York, NY\n<https://example.com/apply|Apply here>"
    assert format_listing_message(listing) == expected


def test_format_listing_message_escapes_fields():
    listing = make_listing(company_name="AT&T", title="Intern <Remote>", category="R&D", locations=["R&D Park, CA"], url="https://x.com/?a=1&b=2")
    expected = "*AT&amp;T*\nIntern &lt;Remote&gt;\nR&amp;D\nR&amp;D Park, CA\n<https://x.com/?a=1&amp;b=2|Apply here>"
    assert format_listing_message(listing) == expected


def test_format_listing_message_handles_missing_or_null_fields():
    expected = "*Unknown company*\nUntitled role\nCategory not listed\nLocation not listed\nNo application link"
    assert format_listing_message({"id": "x", "title": None, "category": None, "locations": None}) == expected


@pytest.mark.parametrize(
    ("category", "label"),
    [
        ("Software", "💻 Software Engineering"),
        ("Software Engineering", "💻 Software Engineering"),
        ("AI/ML/Data", "🤖 Data Science, AI &amp; Machine Learning"),
        ("Data Science, AI & Machine Learning", "🤖 Data Science, AI &amp; Machine Learning"),
        ("Quant", "📈 Quantitative Finance"),
        ("Hardware", "🔧 Hardware Engineering"),
        ("Product", "📱 Product Management"),
        ("Product Management", "📱 Product Management"),
    ],
)
def test_format_category_uses_simplify_readme_names(category, label):
    assert format_category(category) == label


def test_format_category_shows_unknown_category_as_is():
    assert format_category("Other") == "Other"


@pytest.mark.parametrize("category", [None, "", "   "])
def test_format_category_without_value(category):
    assert format_category(category) == "Category not listed"


def test_format_locations_joins_several():
    assert format_locations(["Boston, MA", "Pittsburgh, PA"]) == "Boston, MA · Pittsburgh, PA"


def test_format_locations_shows_up_to_limit_then_counts_rest():
    locations = ["Austin, TX", "Boston, MA", "Chicago, IL", "Denver, CO", "Miami, FL"]
    assert format_locations(locations) == "Austin, TX · Boston, MA · Chicago, IL + 2 more"


def test_format_locations_exactly_at_limit_has_no_more_suffix():
    assert format_locations(["Austin, TX", "Boston, MA", "Chicago, IL"]) == "Austin, TX · Boston, MA · Chicago, IL"


@pytest.mark.parametrize("locations", [[], ["", "  "], [None, 42]])
def test_format_locations_without_usable_values(locations):
    assert format_locations(locations) == "Location not listed"


def test_format_job_link_makes_clickable_link():
    assert format_job_link("https://example.com/apply") == "<https://example.com/apply|Apply here>"


def test_format_job_link_encodes_characters_that_break_slack_links():
    assert format_job_link("https://x.com/a|b>c") == "<https://x.com/a%7Cb&gt;c|Apply here>"


@pytest.mark.parametrize("url", [None, "", "   "])
def test_format_job_link_without_url(url):
    assert format_job_link(url) == "No application link"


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
