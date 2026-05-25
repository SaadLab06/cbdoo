# tests/test_clarity_api.py
import pytest
from unittest.mock import MagicMock
from clarity_triage.clarity_api import (
    fetch_insights, RateLimitError, AuthError, ClarityAPIError,
)


def _resp(status, json_data=None):
    m = MagicMock()
    m.status_code = status
    m.json.return_value = json_data or []
    return m


def test_fetch_insights_success():
    session = MagicMock()
    session.get.return_value = _resp(200, [{"metricName": "Traffic", "information": []}])
    data = fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)
    assert data == [{"metricName": "Traffic", "information": []}]
    # Verify params + auth header were sent correctly
    _, kwargs = session.get.call_args
    assert kwargs["params"]["numOfDays"] == 1
    assert kwargs["params"]["dimension1"] == "URL"
    assert kwargs["headers"]["Authorization"] == "Bearer tok"


def test_fetch_insights_401_raises_auth():
    session = MagicMock()
    session.get.return_value = _resp(401)
    with pytest.raises(AuthError):
        fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)


def test_fetch_insights_429_raises_ratelimit():
    session = MagicMock()
    session.get.return_value = _resp(429)
    with pytest.raises(RateLimitError):
        fetch_insights("tok", 1, ["URL"], session=session, max_retries=1)
