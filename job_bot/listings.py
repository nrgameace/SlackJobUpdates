"""Download Simplify's listings and decide which ones are new and worth posting."""

from dataclasses import dataclass

from job_bot.http_client import get_json


class ListingsFetchError(Exception):
    """The listings feed could not be downloaded or did not contain any listings."""


@dataclass(frozen=True)
class ListingFilter:
    """Which open listings to post. An empty tuple means "allow everything"."""

    categories: tuple[str, ...]
    terms: tuple[str, ...]

    def matches(self, listing: dict) -> bool:
        """True if the listing is open and in an allowed category and term."""
        in_category = allows_any(self.categories, [listing.get("category")])
        in_term = allows_any(self.terms, listing.get("terms", []))
        return is_open(listing) and in_category and in_term


def allows_any(allowed: tuple[str, ...], values: list) -> bool:
    """True if no restriction is set, or if any value is in the allowed list."""
    return not allowed or any(value in allowed for value in values)


def is_open(listing: dict) -> bool:
    """A listing is open when Simplify marks it both active and visible."""
    return listing.get("active") is True and listing.get("is_visible") is True


def fetch_listings(url: str) -> list[dict]:
    """Download the feed and keep only entries that have an id."""
    try:
        data = get_json(url)
    except (OSError, ValueError) as error:
        raise ListingsFetchError(f"Could not download listings from {url}: {error}") from error
    if not isinstance(data, list):
        raise ListingsFetchError("Listings feed was not a JSON list")
    listings = [entry for entry in data if isinstance(entry, dict) and entry.get("id")]
    if not listings:
        raise ListingsFetchError("Listings feed contained no listings")
    return listings


def listing_ids(listings: list[dict]) -> set[str]:
    """The set of ids in a list of listings."""
    return {listing["id"] for listing in listings}


def find_new_listings(listings: list[dict], seen_ids: set[str], listing_filter: ListingFilter) -> list[dict]:
    """Unseen listings that pass the filter, oldest first."""
    new_listings = [listing for listing in listings if listing["id"] not in seen_ids and listing_filter.matches(listing)]
    return sorted(new_listings, key=lambda listing: listing.get("date_posted", 0))
