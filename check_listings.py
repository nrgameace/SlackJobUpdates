"""Post new SimplifyJobs internship listings to a Slack channel.

GitHub Actions runs this every 15 minutes (.github/workflows/check_listings.yml).
Each run downloads Simplify's listings.json, finds open listings that aren't in
seen_ids.json yet, posts them to Slack, and saves their ids to seen_ids.json.

The first run (no seen_ids.json yet) only records the existing listings, so the
channel isn't flooded with the backlog.

Run locally with:  SLACK_WEBHOOK_URL=https://hooks.slack.com/... python check_listings.py
"""

import os
import sys
from pathlib import Path

from job_bot.listings import ListingFilter, ListingsFetchError, fetch_listings, find_new_listings, listing_ids
from job_bot.slack import post_listings
from job_bot.state import load_seen_ids, save_seen_ids

# ---------------------------------------------------------------------------
# Settings you can edit
# ---------------------------------------------------------------------------

# Only listings in these categories are posted. Use the names exactly as they
# appear in the "category" field of listings.json (the README's section names,
# like "Quantitative Finance", are different). An empty list posts every category.
CATEGORIES = [
    "Software",
    "Software Engineering",  # older name, still on a few community-submitted listings
    "AI/ML/Data",
    "Data Science, AI & Machine Learning",  # older name
    "Quant",
    "Hardware",
    "Product",
    "Product Management",  # older name
]

# Only listings whose "terms" include one of these are posted. An empty list
# posts every term (Fall 2026, Winter 2027, "N/A", ...).
TERMS = ["Summer 2027"]

# True: only post listings with at least one US location (a listing in both
# Toronto and New York still counts). False: post listings anywhere.
US_ONLY = True

# Slack takes about one message per second, so each run posts at most this many.
# Anything left over is posted on the next run.
MAX_POSTS_PER_RUN = 25

LISTINGS_URL = "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json"
STATE_FILE = Path(__file__).resolve().parent / "seen_ids.json"

# ---------------------------------------------------------------------------


def main() -> int:
    """Fetch the listings and process them. Returns the process exit code."""
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("SLACK_WEBHOOK_URL is not set. Add it as a repository secret.", file=sys.stderr)
        return 1
    try:
        listings = fetch_listings(LISTINGS_URL)
    except ListingsFetchError as error:
        print(error, file=sys.stderr)
        return 1
    listing_filter = ListingFilter(tuple(CATEGORIES), tuple(TERMS), US_ONLY)
    return process_listings(listings, STATE_FILE, webhook_url, listing_filter, MAX_POSTS_PER_RUN)


def process_listings(listings: list[dict], state_path: Path, webhook_url: str, listing_filter: ListingFilter, max_posts: int) -> int:
    """Post unseen listings and update the state file. Returns 1 if any post failed."""
    seen_ids = load_seen_ids(state_path)
    if seen_ids is None:
        return record_baseline(listings, state_path)

    new_listings = find_new_listings(listings, seen_ids, listing_filter)
    batch = new_listings[:max_posts]
    posted_ids = post_listings(batch, webhook_url)

    # Every listing in the feed counts as seen except new ones still waiting to be
    # posted, so editing CATEGORIES or TERMS later never posts the old backlog.
    waiting_ids = listing_ids(new_listings) - posted_ids
    save_seen_ids(state_path, seen_ids | (listing_ids(listings) - waiting_ids))

    print(f"Found {len(new_listings)} new listing(s), posted {len(posted_ids)}, {len(waiting_ids)} waiting for the next run.")
    return 0 if len(posted_ids) == len(batch) else 1


def record_baseline(listings: list[dict], state_path: Path) -> int:
    """First run: mark every current listing as seen without posting anything."""
    save_seen_ids(state_path, listing_ids(listings))
    print(f"First run: baselined {len(listings)} existing listings without posting them to Slack.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
