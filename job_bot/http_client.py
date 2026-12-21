"""Small HTTP helpers built on the standard library, so the workflow needs no pip install."""

import json
import urllib.request

USER_AGENT = "SlackJobUpdates-bot"
TIMEOUT_SECONDS = 60


def get_json(url: str):
    """Download a URL and parse its body as JSON."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def post_json(url: str, payload: dict) -> None:
    """POST a JSON payload. Raises urllib.error.HTTPError on a non-2xx response."""
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
        pass
