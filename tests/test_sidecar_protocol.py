import json
from clarity_triage.__main__ import handle_command


def test_get_quota_returns_int():
    result = handle_command({"cmd": "get_quota"})
    assert "quota_remaining" in result
    assert isinstance(result["quota_remaining"], int)
    assert 0 <= result["quota_remaining"] <= 10


def test_unknown_command_returns_error():
    result = handle_command({"cmd": "doesnotexist"})
    assert "error" in result
    assert result["error_code"] == "UNKNOWN_COMMAND"
