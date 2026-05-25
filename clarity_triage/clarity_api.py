# clarity_triage/clarity_api.py
import time
import requests

API_URL = "https://www.clarity.ms/export-data/api/v1/project-live-insights"


class ClarityAPIError(Exception):
    pass


class AuthError(ClarityAPIError):
    pass


class RateLimitError(ClarityAPIError):
    pass


def fetch_insights(token, num_days, dimensions, *, session=None, max_retries=3, timeout=30):
    """Fetch one insights request. `dimensions` is a list of up to 3 dimension names."""
    session = session or requests.Session()
    params = {"numOfDays": num_days}
    for i, dim in enumerate(dimensions[:3], start=1):
        params[f"dimension{i}"] = dim
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    last_exc = None
    for attempt in range(max_retries):
        try:
            resp = session.get(API_URL, params=params, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            last_exc = e
            time.sleep(2 ** attempt)
            continue

        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (401, 403):
            raise AuthError(f"Auth failed ({resp.status_code}): token missing/invalid/expired")
        if resp.status_code == 429:
            raise RateLimitError("Exceeded Clarity daily request limit (10/day)")
        if resp.status_code == 400:
            dims = [params[k] for k in params if k.startswith("dimension")]
            raise ClarityAPIError(
                f"Bad request (400): check dimension names and numOfDays "
                f"(numOfDays={params.get('numOfDays')}, dimensions={dims})"
            )
        last_exc = ClarityAPIError(f"Unexpected status {resp.status_code}")
        time.sleep(2 ** attempt)

    raise last_exc or ClarityAPIError("Request failed")
