import pytest

import check_listings
from job_bot.listings import ListingFilter, ListingsFetchError
from job_bot.state import load_seen_ids, save_seen_ids
from tests.factories import make_listing

WEBHOOK = "https://hooks.example.com/x"
SOFTWARE_ONLY = ListingFilter(categories=("Software",), terms=("Summer 2027",))


@pytest.fixture
def state_path(tmp_path):
    return tmp_path / "seen_ids.json"


@pytest.fixture
def posted(monkeypatch):
    """Replace Slack posting with a fake that records listing ids and can be told to fail."""
    record = {"ids": [], "fail_after": None}

    def fake_post_listings(listings, webhook_url):
        batch = listings if record["fail_after"] is None else listings[: record["fail_after"]]
        record["ids"].extend(listing["id"] for listing in batch)
        return {listing["id"] for listing in batch}

    monkeypatch.setattr(check_listings, "post_listings", fake_post_listings)
    return record


def test_first_run_baselines_everything_without_posting(state_path, posted, capsys):
    feed = [make_listing(id="a"), make_listing(id="b", active=False)]
    assert check_listings.process_listings(feed, state_path, WEBHOOK, SOFTWARE_ONLY, 25) == 0
    assert load_seen_ids(state_path) == {"a", "b"}
    assert posted["ids"] == []
    assert "baselined 2" in capsys.readouterr().out


def test_posts_new_matching_listings_and_marks_feed_seen(state_path, posted):
    save_seen_ids(state_path, {"old"})
    feed = [make_listing(id="old"), make_listing(id="new"), make_listing(id="quant", category="Quant"), make_listing(id="fall", terms=["Fall 2026"])]
    assert check_listings.process_listings(feed, state_path, WEBHOOK, SOFTWARE_ONLY, 25) == 0
    assert posted["ids"] == ["new"]
    assert load_seen_ids(state_path) == {"old", "new", "quant", "fall"}


def test_us_only_skips_foreign_listing_but_marks_it_seen(state_path, posted):
    save_seen_ids(state_path, set())
    us_only = ListingFilter(categories=("Software",), terms=("Summer 2027",), us_only=True)
    feed = [make_listing(id="bath", locations=["Bath, UK"]), make_listing(id="atlanta", locations=["Atlanta, GA"])]
    assert check_listings.process_listings(feed, state_path, WEBHOOK, us_only, 25) == 0
    assert posted["ids"] == ["atlanta"]
    assert load_seen_ids(state_path) == {"bath", "atlanta"}


def test_no_new_listings_posts_nothing(state_path, posted):
    save_seen_ids(state_path, {"a"})
    assert check_listings.process_listings([make_listing(id="a")], state_path, WEBHOOK, SOFTWARE_ONLY, 25) == 0
    assert posted["ids"] == []
    assert load_seen_ids(state_path) == {"a"}


def test_keeps_ids_that_left_the_feed(state_path, posted):
    save_seen_ids(state_path, {"removed"})
    check_listings.process_listings([make_listing(id="a")], state_path, WEBHOOK, SOFTWARE_ONLY, 25)
    assert load_seen_ids(state_path) == {"removed", "a"}


def test_caps_posts_per_run_and_leaves_rest_for_next_run(state_path, posted):
    save_seen_ids(state_path, set())
    feed = [make_listing(id=f"n{index}", date_posted=index) for index in range(5)]
    assert check_listings.process_listings(feed, state_path, WEBHOOK, SOFTWARE_ONLY, 2) == 0
    assert posted["ids"] == ["n0", "n1"]
    assert load_seen_ids(state_path) == {"n0", "n1"}

    assert check_listings.process_listings(feed, state_path, WEBHOOK, SOFTWARE_ONLY, 2) == 0
    assert posted["ids"] == ["n0", "n1", "n2", "n3"]


def test_failed_post_saves_progress_and_returns_error(state_path, posted):
    save_seen_ids(state_path, set())
    posted["fail_after"] = 1
    feed = [make_listing(id="first", date_posted=1), make_listing(id="second", date_posted=2), make_listing(id="other", category="Quant")]
    assert check_listings.process_listings(feed, state_path, WEBHOOK, SOFTWARE_ONLY, 25) == 1
    assert load_seen_ids(state_path) == {"first", "other"}


def test_main_requires_webhook(monkeypatch, capsys):
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(check_listings, "fetch_listings", lambda url: pytest.fail("should not fetch"))
    assert check_listings.main() == 1
    assert "SLACK_WEBHOOK_URL" in capsys.readouterr().err


def test_main_treats_blank_webhook_as_missing(monkeypatch):
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "   ")
    monkeypatch.setattr(check_listings, "fetch_listings", lambda url: pytest.fail("should not fetch"))
    assert check_listings.main() == 1


def test_main_fetch_failure_exits_nonzero_and_keeps_state(monkeypatch, state_path, capsys):
    save_seen_ids(state_path, {"a"})
    monkeypatch.setenv("SLACK_WEBHOOK_URL", WEBHOOK)
    monkeypatch.setattr(check_listings, "STATE_FILE", state_path)

    def failing_fetch(url):
        raise ListingsFetchError("Could not download listings")

    monkeypatch.setattr(check_listings, "fetch_listings", failing_fetch)
    assert check_listings.main() == 1
    assert load_seen_ids(state_path) == {"a"}
    assert "Could not download" in capsys.readouterr().err


def test_main_processes_feed_with_configured_settings(monkeypatch, state_path, posted):
    monkeypatch.setenv("SLACK_WEBHOOK_URL", WEBHOOK)
    monkeypatch.setattr(check_listings, "STATE_FILE", state_path)
    monkeypatch.setattr(check_listings, "fetch_listings", lambda url: [make_listing(id="a")])
    assert check_listings.main() == 0
    assert load_seen_ids(state_path) == {"a"}


def test_configured_categories_cover_every_current_feed_category():
    current_feed_categories = {"Software", "AI/ML/Data", "Quant", "Hardware", "Product"}
    assert current_feed_categories <= set(check_listings.CATEGORIES)
