"""Format listings as Slack messages and send them through an Incoming Webhook."""

import sys
import time

from job_bot.http_client import post_json

# Slack treats these characters as markup, so they must be escaped in plain text.
# "&" comes first so the other replacements aren't escaped twice.
SLACK_ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}

# Incoming webhooks accept about one message per second.
SECONDS_BETWEEN_POSTS = 1.0

# Some listings have dozens of locations; show this many, then "+ N more".
MAX_LOCATIONS_SHOWN = 3

# How each listings.json category is shown, using the section names and emoji
# from Simplify's README. Categories not listed here are shown as they are.
CATEGORY_LABELS = {
    "Software": "💻 Software Engineering",
    "Software Engineering": "💻 Software Engineering",
    "AI/ML/Data": "🤖 Data Science, AI & Machine Learning",
    "Data Science, AI & Machine Learning": "🤖 Data Science, AI & Machine Learning",
    "Quant": "📈 Quantitative Finance",
    "Hardware": "🔧 Hardware Engineering",
    "Product": "📱 Product Management",
    "Product Management": "📱 Product Management",
}


class SlackPostError(Exception):
    """Slack rejected a message or could not be reached."""


def escape_slack_text(text: str) -> str:
    """Escape &, < and > so Slack shows them literally."""
    for character, replacement in SLACK_ESCAPES.items():
        text = text.replace(character, replacement)
    return text


def format_listing_message(listing: dict) -> str:
    """The Slack message for one listing: company (bold), role, category, location and job link, one per line."""
    company = escape_slack_text(listing.get("company_name") or "Unknown company")
    title = escape_slack_text(listing.get("title") or "Untitled role")
    category = format_category(listing.get("category"))
    location = format_locations(listing.get("locations") or [])
    return f"*{company}*\n{title}\n{category}\n{location}\n{format_job_link(listing.get('url'))}"


def format_category(category: str | None) -> str:
    """The README-style name for a category, such as "💻 Software Engineering"."""
    if not category or not category.strip():
        return "Category not listed"
    category = category.strip()
    return escape_slack_text(CATEGORY_LABELS.get(category, category))


def format_locations(locations: list) -> str:
    """The first few locations separated by dots, plus how many more there are."""
    names = [escape_slack_text(location.strip()) for location in locations if isinstance(location, str) and location.strip()]
    if not names:
        return "Location not listed"
    shown = " · ".join(names[:MAX_LOCATIONS_SHOWN])
    hidden_count = len(names) - MAX_LOCATIONS_SHOWN
    return f"{shown} + {hidden_count} more" if hidden_count > 0 else shown


def format_job_link(url: str | None) -> str:
    """A clickable "Apply here" link. A "|" in the URL would end Slack's link early, so it's percent-encoded."""
    if not url or not url.strip():
        return "No application link"
    safe_url = escape_slack_text(url.strip()).replace("|", "%7C")
    return f"<{safe_url}|Apply here>"


def post_message(webhook_url: str, text: str) -> None:
    """Send one message using Slack's simple {"text": ...} payload."""
    try:
        post_json(webhook_url, {"text": text})
    except (OSError, ValueError) as error:
        raise SlackPostError(str(error)) from error


def post_listings(listings: list[dict], webhook_url: str, pause_seconds: float = SECONDS_BETWEEN_POSTS) -> set[str]:
    """Post listings in order, stopping at the first failure. Returns the ids that were posted."""
    posted_ids = set()
    for index, listing in enumerate(listings):
        if index > 0:
            time.sleep(pause_seconds)
        try:
            post_message(webhook_url, format_listing_message(listing))
        except SlackPostError as error:
            print(f"Slack post failed for listing {listing['id']}: {error}", file=sys.stderr)
            break
        posted_ids.add(listing["id"])
    return posted_ids
