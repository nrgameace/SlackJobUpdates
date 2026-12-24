"""Small HTTP helpers built on the standard library, so the workflow needs no pip install."""

import json
import sys
import time
import urllib.error
import urllib.request

USER_AGENT = "SlackJobUpdates-bot"
TIMEOUT_SECONDS = 60

# Waits before each retry of a failed download. Only downloads are retried:
# repeating a POST could send the same Slack message twice.
RETRY_DELAYS_SECONDS = (5, 15, 30)


def get_json(url: str):
    """Download a URL and parse its body as JSON, retrying temporary errors."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for delay in RETRY_DELAYS_SECONDS:
        try:
            return _load_json(request)
        except OSError as error:
            if not _is_temporary(error):
                raise
            print(f"Download failed ({error}); retrying in {delay} seconds.", file=sys.stderr)
            time.sleep(delay)
    return _load_json(request)


def _load_json(request: urllib.request.Request):
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def _is_temporary(error: OSError) -> bool:
    """True for errors that may clear up: server errors, rate limits and network trouble."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code == 429 or error.code >= 500
    return True


def post_json(url: str, payload: dict) -> None:
    """POST a JSON payload. Raises urllib.error.HTTPError on a non-2xx response."""
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
        pass
