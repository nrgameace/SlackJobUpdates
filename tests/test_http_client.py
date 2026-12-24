import io
import json
import urllib.error

import pytest

from job_bot import http_client


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()


@pytest.fixture
def captured_requests(monkeypatch):
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return FakeResponse(b'[{"id": "a"}]')

    monkeypatch.setattr(http_client.urllib.request, "urlopen", fake_urlopen)
    return requests


def test_get_json_parses_body_and_sends_user_agent(captured_requests):
    assert http_client.get_json("https://example.com/data.json") == [{"id": "a"}]
    request, timeout = captured_requests[0]
    assert request.full_url == "https://example.com/data.json"
    assert request.get_header("User-agent") == http_client.USER_AGENT
    assert timeout == http_client.TIMEOUT_SECONDS


def test_post_json_sends_json_body_with_post(captured_requests):
    http_client.post_json("https://hooks.example.com/x", {"text": "hi — <ok>"})
    request, _ = captured_requests[0]
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(request.data) == {"text": "hi — <ok>"}


def http_error(code):
    return urllib.error.HTTPError("https://example.com/data.json", code, "error", {}, None)


@pytest.fixture
def flaky_server(monkeypatch):
    """A fake urlopen that raises the queued errors first, then returns a JSON body."""
    server = {"errors": [], "calls": 0, "sleeps": []}

    def fake_urlopen(request, timeout):
        server["calls"] += 1
        if server["errors"]:
            raise server["errors"].pop(0)
        return FakeResponse(b'[{"id": "a"}]')

    monkeypatch.setattr(http_client.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr("time.sleep", server["sleeps"].append)
    return server


@pytest.mark.parametrize(
    "error",
    [http_error(503), http_error(500), http_error(429), urllib.error.URLError("no network"), TimeoutError("timed out"), ConnectionResetError("reset")],
)
def test_get_json_retries_temporary_errors(flaky_server, error):
    flaky_server["errors"] = [error]
    assert http_client.get_json("https://example.com/data.json") == [{"id": "a"}]
    assert flaky_server["calls"] == 2


def test_get_json_waits_longer_each_time_then_gives_up(flaky_server):
    flaky_server["errors"] = [http_error(503) for _ in range(10)]
    with pytest.raises(urllib.error.HTTPError):
        http_client.get_json("https://example.com/data.json")
    assert flaky_server["calls"] == 4
    assert flaky_server["sleeps"] == [5, 15, 30]


def test_get_json_does_not_retry_permanent_errors(flaky_server):
    flaky_server["errors"] = [http_error(404)]
    with pytest.raises(urllib.error.HTTPError):
        http_client.get_json("https://example.com/data.json")
    assert flaky_server["calls"] == 1


def test_post_json_is_never_retried_so_messages_are_not_duplicated(flaky_server):
    flaky_server["errors"] = [http_error(503)]
    with pytest.raises(urllib.error.HTTPError):
        http_client.post_json("https://hooks.example.com/x", {"text": "hi"})
    assert flaky_server["calls"] == 1
