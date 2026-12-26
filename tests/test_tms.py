import httpx
import pytest

import tms


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """A fake clock, so the tests never really wait."""

    class Clock:
        now = 0.0
        sleeps = []

        def sleep(self, seconds):
            self.sleeps.append(seconds)
            self.now += seconds

        def monotonic(self):
            return self.now

    fake = Clock()
    fake.sleeps = []
    monkeypatch.setattr(tms, "time", fake)
    monkeypatch.setattr(tms, "_limiters", {})
    return fake


def client(answer, key="test-key"):
    return tms.TMSClient(key, transport=httpx.MockTransport(answer))


def in_order(*replies):
    """A fake TMS that gives these replies one after another."""
    waiting = list(replies)

    def answer(request):
        reply = waiting.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return answer


def test_list_ndrs_reads_every_page():
    def answer(request):
        page = int(request.url.params["page"])
        return httpx.Response(
            200, json={"data": [{"awb": f"A{page}"}], "next_page": page + 1 if page < 3 else None}
        )

    assert [n["awb"] for n in client(answer).list_ndrs()] == ["A1", "A2", "A3"]


def test_tries_again_after_errors_and_waits_longer_each_time(clock):
    fake = in_order(
        httpx.Response(500), httpx.ReadTimeout("no answer"), httpx.Response(200, json={"awb": "A1"})
    )
    assert client(fake).get_shipment("A1") == {"awb": "A1"}
    first, second = clock.sleeps
    assert 0.5 <= first <= 0.75 and 1 <= second <= 1.25


def test_429_waits_as_long_as_the_tms_asks(clock):
    fake = in_order(
        httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json={})
    )
    client(fake).get_shipment("A1")
    assert clock.sleeps == [7]


def test_a_clear_no_is_not_retried():
    error = {"error": {"code": "NOT_FOUND", "message": "No such shipment"}}
    with pytest.raises(tms.TMSError) as caught:
        client(in_order(httpx.Response(404, json=error))).get_shipment("NOPE")
    assert caught.value.code == "NOT_FOUND"


def test_gives_up_when_the_tms_stays_down():
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(503)

    with pytest.raises(tms.TMSUnavailable):
        client(answer).get_shipment("A1")
    assert len(calls) == tms.MAX_TRIES


def test_a_retried_write_sends_the_same_key_and_body():
    seen = []

    def answer(request):
        seen.append((request.headers["Idempotency-Key"], request.content))
        if len(seen) == 1:
            raise httpx.ReadTimeout("reply lost")
        return httpx.Response(200, json={})

    client(answer).write("/v1/shipments/A1/rto", {"reason": "refused"}, "key-1")
    assert len(seen) == 2 and seen[0] == seen[1]


def test_a_write_without_a_key_is_refused():
    with pytest.raises(ValueError):
        client(in_order()).write("/v1/shipments/A1/rto", {}, "")


def test_never_more_than_30_requests_in_any_minute(clock):
    sent_at = []

    def answer(request):
        sent_at.append(clock.now)
        return httpx.Response(200, json={})

    # Two clients with the same key must share one limit.
    a, b = client(answer), client(answer)
    for _ in range(50):
        a.get_shipment("A1")
        b.get_shipment("A1")
    for start in sent_at:
        assert sum(start <= t < start + 60 for t in sent_at) <= 30


def test_different_keys_do_not_slow_each_other(clock):
    def answer(request):
        return httpx.Response(200, json={})

    for key in ("one", "two"):
        for _ in range(30):
            client(answer, key).get_shipment("A1")
    assert clock.sleeps == []


def test_background_work_can_see_when_chats_are_busy(clock):
    tms_client = client(lambda request: httpx.Response(200, json={}))
    for _ in range(16):
        tms_client.get_shipment("A1")
    assert tms_client.is_busy()
    clock.now += 61
    assert not tms_client.is_busy()
