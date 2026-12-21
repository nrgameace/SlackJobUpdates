import io
import json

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
