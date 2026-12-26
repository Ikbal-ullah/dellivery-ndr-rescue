"""A pretend TMS that behaves like the real one, including its bad habits."""

import json
import random

import httpx


class FakeTMS:
    def __init__(self):
        self.parcels = {}
        self.seen_keys = {}
        self.lost_replies = 0  # chance that a write is saved but its reply never arrives
        self.errors = 0  # chance of a 500 before anything is saved
        self.down = False
        self.random = random.Random(1)

    def add(self, awb="A1", reason="CUSTOMER_NOT_REACHABLE", language="en"):
        self.parcels[awb] = {
            "awb": awb, "brand": "Plum", "status": "NDR", "payment_mode": "COD",
            "address": {"line1": "108, Civil Lines", "city": "Mumbai", "pincode": "400013"},
            "next_attempt": None, "opted_out": False, "timeline": [],
            "ndr": {"reason_code": reason, "language": language},
        }
        return self.parcels[awb]

    def bookings(self, awb="A1"):
        return [e for e in self.parcels[awb]["timeline"] if e.startswith("reattempt")]

    def answer(self, request):
        if self.down or self.random.random() < self.errors:
            return httpx.Response(500)
        path = request.url.path
        if path == "/v1/ndr":
            return self._ndr(request.url.params["awb"])
        if path.startswith("/v1/pincodes/"):
            pin = path.rsplit("/", 1)[1]
            return httpx.Response(200, json={"serviceable": len(pin) == 6 and pin != "999999"})
        parcel = self.parcels.get(path.split("/")[3])
        if parcel is None:
            return self._no(404, "NOT_FOUND")
        if request.method == "GET":
            return httpx.Response(200, json=parcel)
        reply = self._write(parcel, path.rsplit("/", 1)[1], request)
        if self.random.random() < self.lost_replies:
            raise httpx.ReadTimeout("the reply got lost")
        return reply

    def _write(self, parcel, action, request):
        key = request.headers.get("Idempotency-Key")
        if key in self.seen_keys:  # like the real one: old answer, nothing new saved
            return self.seen_keys[key]
        body = json.loads(request.content)
        if action == "reattempt":
            parcel.update(status="REATTEMPT_SCHEDULED")
            parcel["next_attempt"] = {"date": body["date"], "slot": body["slot"]}
        elif action == "address":
            parcel["address"] = body
        elif action == "payment-mode":
            parcel["payment_mode"] = "PREPAID_PENDING"
        elif action == "rto":
            parcel["status"] = "RTO_CONFIRMED"
        elif action == "opt-out":
            parcel["opted_out"] = True
        parcel["timeline"].append(f"{action} {body.get('date', '')} {body.get('slot', '')}".strip())
        self.seen_keys[key] = httpx.Response(200, json=parcel)
        return self.seen_keys[key]

    def _ndr(self, awb):
        parcel = self.parcels.get(awb)
        data = []
        if parcel:
            data = [{
                "ndr_id": "N" + awb, "awb": awb, "brand": parcel["brand"],
                "reason_code": parcel["ndr"]["reason_code"],
                "attempted_at": "2026-12-24T05:00:00Z",
                "customer": {
                    "name": "Meena Kumari", "phone": "9000012345",
                    "preferred_language": parcel["ndr"]["language"],
                },
                "address": parcel["address"], "cod_amount": 399, "status": "open",
            }]
        return httpx.Response(200, json={"data": data, "next_page": None})

    @staticmethod
    def _no(status, code):
        return httpx.Response(status, json={"error": {"code": code, "message": code}})
