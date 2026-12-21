"""Format listings as Slack messages and send them through an Incoming Webhook."""

import sys
import time

from job_bot.http_client import post_json

# Slack treats these characters as markup, so they must be escaped in plain text.
# "&" comes first so the other replacements aren't escaped twice.
SLACK_ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}

# Incoming webhooks accept about one message per second.
SECONDS_BETWEEN_POSTS = 1.0


class SlackPostError(Exception):
    """Slack rejected a message or could not be reached."""


def escape_slack_text(text: str) -> str:
    """Escape &, < and > so Slack shows them literally."""
    for character, replacement in SLACK_ESCAPES.items():
        text = text.replace(character, replacement)
    return text


def format_listing_message(listing: dict) -> str:
    """The Slack message text for one listing."""
    company = escape_slack_text(listing.get("company_name") or "Unknown company")
    title = escape_slack_text(listing.get("title") or "Untitled role")
    url = escape_slack_text(listing.get("url") or "")
    return f"*New posting:* {company} — {title}\n{url}"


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
