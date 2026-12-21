import json
import urllib.error

import pytest

from job_bot import listings
from job_bot.listings import ListingFilter, ListingsFetchError, allows_any, fetch_listings, find_new_listings, is_open, listing_ids
from tests.factories import make_listing

ALLOW_ALL = ListingFilter(categories=(), terms=())


@pytest.mark.parametrize(
    ("active", "is_visible", "expected"),
    [(True, True, True), (False, True, False), (True, False, False), (False, False, False)],
)
def test_is_open_requires_active_and_visible(active, is_visible, expected):
    assert is_open(make_listing(active=active, is_visible=is_visible)) is expected


def test_is_open_is_false_when_flags_missing():
    assert is_open({"id": "x"}) is False


def test_is_open_rejects_truthy_non_boolean_values():
    assert is_open(make_listing(active="true")) is False


def test_allows_any_with_no_restriction_allows_everything():
    assert allows_any((), ["anything"]) is True
    assert allows_any((), []) is True


def test_allows_any_matches_any_value():
    assert allows_any(("Summer 2027",), ["Fall 2026", "Summer 2027"]) is True
    assert allows_any(("Summer 2027",), ["Fall 2026"]) is False
    assert allows_any(("Summer 2027",), []) is False


def test_filter_allows_listing_in_allowed_category_and_term():
    listing_filter = ListingFilter(categories=("Software",), terms=("Summer 2027",))
    assert listing_filter.matches(make_listing()) is True


def test_filter_rejects_other_category():
    listing_filter = ListingFilter(categories=("Quant",), terms=())
    assert listing_filter.matches(make_listing(category="Software")) is False


def test_filter_category_match_is_exact():
    listing_filter = ListingFilter(categories=("Software",), terms=())
    assert listing_filter.matches(make_listing(category="Software Engineering")) is False


def test_filter_rejects_other_term():
    listing_filter = ListingFilter(categories=(), terms=("Summer 2027",))
    assert listing_filter.matches(make_listing(terms=["Fall 2026", "N/A"])) is False


def test_filter_rejects_listing_without_terms_when_terms_required():
    listing = make_listing()
    del listing["terms"]
    assert ListingFilter(categories=(), terms=("Summer 2027",)).matches(listing) is False


def test_filter_us_only_rejects_foreign_listing():
    listing_filter = ListingFilter(categories=(), terms=(), us_only=True)
    assert listing_filter.matches(make_listing(locations=["Bath, UK"])) is False


def test_filter_us_only_allows_us_listing():
    listing_filter = ListingFilter(categories=(), terms=(), us_only=True)
    assert listing_filter.matches(make_listing(locations=["Atlanta, GA"])) is True


def test_filter_without_us_only_allows_foreign_listing():
    assert ALLOW_ALL.matches(make_listing(locations=["Bath, UK"])) is True


def test_filter_rejects_closed_listing_even_when_unrestricted():
    assert ALLOW_ALL.matches(make_listing(active=False)) is False


def test_listing_ids_collects_ids():
    assert listing_ids([make_listing(id="a"), make_listing(id="b")]) == {"a", "b"}


def test_find_new_listings_skips_seen_ids():
    feed = [make_listing(id="old"), make_listing(id="new")]
    assert [listing["id"] for listing in find_new_listings(feed, {"old"}, ALLOW_ALL)] == ["new"]


def test_find_new_listings_skips_filtered_out_listings():
    feed = [make_listing(id="swe"), make_listing(id="quant", category="Quant"), make_listing(id="closed", active=False)]
    listing_filter = ListingFilter(categories=("Software",), terms=())
    assert [listing["id"] for listing in find_new_listings(feed, set(), listing_filter)] == ["swe"]


def test_find_new_listings_orders_oldest_first():
    feed = [make_listing(id="late", date_posted=300), make_listing(id="early", date_posted=100), make_listing(id="mid", date_posted=200)]
    assert [listing["id"] for listing in find_new_listings(feed, set(), ALLOW_ALL)] == ["early", "mid", "late"]


def test_find_new_listings_handles_missing_date_posted():
    undated = make_listing(id="undated")
    del undated["date_posted"]
    feed = [make_listing(id="dated", date_posted=5), undated]
    assert [listing["id"] for listing in find_new_listings(feed, set(), ALLOW_ALL)] == ["undated", "dated"]


def stub_get_json(monkeypatch, result=None, error=None):
    def fake_get_json(url):
        if error:
            raise error
        return result

    monkeypatch.setattr(listings, "get_json", fake_get_json)


def test_fetch_listings_returns_listings(monkeypatch):
    stub_get_json(monkeypatch, result=[make_listing(id="a")])
    assert fetch_listings("https://example.com") == [make_listing(id="a")]


def test_fetch_listings_drops_entries_without_id(monkeypatch):
    stub_get_json(monkeypatch, result=[make_listing(id="a"), {"title": "no id"}, make_listing(id=""), "junk"])
    assert listing_ids(fetch_listings("https://example.com")) == {"a"}


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.URLError("no network"),
        urllib.error.HTTPError("https://example.com", 503, "Service Unavailable", {}, None),
        TimeoutError("timed out"),
        ConnectionResetError("reset"),
        json.JSONDecodeError("bad json", "", 0),
    ],
)
def test_fetch_listings_wraps_download_errors(monkeypatch, error):
    stub_get_json(monkeypatch, error=error)
    with pytest.raises(ListingsFetchError):
        fetch_listings("https://example.com")


@pytest.mark.parametrize("result", [{"listings": []}, "text", None])
def test_fetch_listings_rejects_non_list(monkeypatch, result):
    stub_get_json(monkeypatch, result=result)
    with pytest.raises(ListingsFetchError, match="not a JSON list"):
        fetch_listings("https://example.com")


@pytest.mark.parametrize("result", [[], [{"title": "no id"}]])
def test_fetch_listings_rejects_empty_feed(monkeypatch, result):
    stub_get_json(monkeypatch, result=result)
    with pytest.raises(ListingsFetchError, match="no listings"):
        fetch_listings("https://example.com")
