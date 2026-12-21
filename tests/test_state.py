import json

import pytest

from job_bot.state import load_seen_ids, save_seen_ids


def test_load_returns_none_when_file_missing(tmp_path):
    assert load_seen_ids(tmp_path / "seen_ids.json") is None


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "seen_ids.json"
    save_seen_ids(path, {"b", "a", "c"})
    assert load_seen_ids(path) == {"a", "b", "c"}


def test_save_writes_sorted_ids_one_per_line(tmp_path):
    path = tmp_path / "seen_ids.json"
    save_seen_ids(path, {"b", "a"})
    assert path.read_text() == '[\n "a",\n "b"\n]\n'


def test_save_empty_set_loads_as_empty_not_none(tmp_path):
    path = tmp_path / "seen_ids.json"
    save_seen_ids(path, set())
    assert load_seen_ids(path) == set()


def test_save_overwrites_and_leaves_no_temp_file(tmp_path):
    path = tmp_path / "seen_ids.json"
    save_seen_ids(path, {"old"})
    save_seen_ids(path, {"new"})
    assert load_seen_ids(path) == {"new"}
    assert [file.name for file in tmp_path.iterdir()] == ["seen_ids.json"]


def test_load_raises_on_corrupt_file(tmp_path):
    path = tmp_path / "seen_ids.json"
    path.write_text("{not json")
    with pytest.raises(json.JSONDecodeError):
        load_seen_ids(path)
