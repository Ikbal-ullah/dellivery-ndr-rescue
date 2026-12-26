"""The messenger: the only file that talks to the courier's system (the TMS)."""

import random
import threading
import time
from collections import deque

import httpx

BASE_URL = "https://d2fx6o52qv8n2b.cloudfront.net"
REQUESTS_PER_WINDOW = 30
WINDOW_SECONDS = 61  # one second more than a minute, to stay safely inside the limit
MAX_TRIES = 6


class TMSError(Exception):
    """The TMS understood us and said no. Asking again would not help."""

    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code


class TMSUnavailable(Exception):
    """The TMS kept failing. For a write, we do NOT know if it was saved."""


class RateLimiter:
    """Makes us wait, so we never ask more than 30 questions a minute."""

    def __init__(self):
        self._sent_at = deque()
        self._lock = threading.Lock()

    def wait_for_turn(self):
        with self._lock:
            if len(self._sent_at) == REQUESTS_PER_WINDOW:
                oldest = self._sent_at.popleft()
                time.sleep(max(0, oldest + WINDOW_SECONDS - time.monotonic()))
            self._sent_at.append(time.monotonic())


    def is_busy(self):
        """More than half of this minute's questions are used. Background work should wait."""
        with self._lock:
            recent = [at for at in self._sent_at if at > time.monotonic() - WINDOW_SECONDS]
            return len(recent) > REQUESTS_PER_WINDOW / 2


# One limiter per key, shared by every client in this program that uses the key.
_limiters = {}
_limiters_lock = threading.Lock()


def _limiter_for(api_key):
    with _limiters_lock:
        return _limiters.setdefault(api_key, RateLimiter())


class TMSClient:
    def __init__(self, api_key, transport=None):
        self._limiter = _limiter_for(api_key)
        self._http = httpx.Client(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=10,
            transport=transport,  # tests pass a fake TMS here
        )

    def is_busy(self):
        return self._limiter.is_busy()

    def list_ndrs(self, status="open"):
        """Give back every failed delivery, one by one, fetching pages as needed."""
        page = 1
        while page is not None:
            reply = self._request("GET", "/v1/ndr", params={"status": status, "page": page})
            yield from reply["data"]
            page = reply["next_page"]

    def get_shipment(self, awb):
        return self._request("GET", f"/v1/shipments/{awb}")

    def find_ndr(self, awb):
        """The failed delivery for one parcel, or None."""
        found = self._request("GET", "/v1/ndr", params={"awb": awb})["data"]
        return found[0] if found else None

    def delivers_to(self, pincode):
        """Do we deliver to this pincode? A wrong one, such as 5 digits, is also a no."""
        return self._request("GET", f"/v1/pincodes/{pincode}")["serviceable"]

    def write(self, path, body, idempotency_key):
        """Change something in the TMS. The key makes it safe to send again."""
        if not idempotency_key:
            raise ValueError("A write without an idempotency key could book twice")
        headers = {"Idempotency-Key": idempotency_key}
        return self._request("POST", path, json=body, headers=headers)

    def _request(self, method, path, **kwargs):
        for attempt in range(MAX_TRIES):
            self._limiter.wait_for_turn()
            try:
                reply = self._http.request(method, path, **kwargs)
            except httpx.TransportError:  # no answer: timeout or broken connection
                wait = _backoff(attempt)
            else:
                if reply.is_success:
                    return reply.json()
                if reply.status_code == 429:
                    wait = float(reply.headers.get("Retry-After", _backoff(attempt)))
                elif reply.status_code >= 500:
                    wait = _backoff(attempt)
                else:
                    raise _error_from(reply)
            if attempt < MAX_TRIES - 1:
                time.sleep(wait)
        raise TMSUnavailable(f"No good answer after {MAX_TRIES} tries: {method} {path}")


def _backoff(attempt):
    """Wait longer each time: about 0.5, 1, 2, 4, 8 seconds, plus a little randomness."""
    return 0.5 * 2**attempt + random.uniform(0, 0.25)


def _error_from(reply):
    try:
        error = reply.json()["error"]
        return TMSError(reply.status_code, error["code"], error["message"])
    except (ValueError, KeyError, TypeError):
        return TMSError(reply.status_code, "UNKNOWN", "The TMS sent an unexpected error")
