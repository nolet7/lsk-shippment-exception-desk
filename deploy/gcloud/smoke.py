"""Smoke-test an actual legacy HTTP server. Every run owns a fresh synthetic case."""
import argparse
import base64
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4


class LegacyClient:
    def __init__(self, url, password):
        self.url = url.rstrip("/")
        self.token = base64.b64encode(f"operator:{password}".encode()).decode()
        self.http = build_opener(ProxyHandler({}))

    def request(self, path, payload=None, expected=200, authenticate=True):
        headers = {"Content-Type": "application/json"}
        if authenticate:
            headers["Authorization"] = f"Basic {self.token}"
        req = Request(self.url + path, headers=headers,
                      data=None if payload is None else json.dumps(payload).encode(),
                      method="GET" if payload is None else "PUT")
        try:
            response = self.http.open(req, timeout=5)
        except HTTPError as err:
            response = err
        with response:
            if response.status != expected:
                raise RuntimeError(f"{path}: expected {expected}, got {response.status}")
            return response.read()

    def wait(self):
        for _ in range(40):
            try:
                self.request("/")
                return
            except URLError:
                time.sleep(.5)
        raise RuntimeError("Operations portal did not start")


def check(client, case, verify_only=False):
    client.wait()
    client.request("/", expected=401, authenticate=False)
    departments = ("sales", "dispatch", "scales", "freight", "accounting")
    for department in departments:
        client.request(f"/apps/{department}")
        index = json.loads(client.request(f"/api/registers/{department}"))
        assert {"S-1042", "S-1043", "S-1044"}.issubset(index["shipments"]), department
    def seeded(register, shipment):
        rows = json.loads(client.request(f"/api/registers/{register}/{shipment}"))
        return rows[-1]["record"]

    scale = seeded("scales", "S-1042")
    assert scale["gross_kg"] - scale["tare_kg"] == 19760
    assert seeded("dispatch", "S-1042")["bol_kg"] == 20000
    assert seeded("freight", "S-1042")["freight_usd"] == "880.00"
    assert seeded("freight", "S-1043")["rate_usd"] == seeded("freight", "S-1043")["freight_usd"]
    assert seeded("scales", "S-1044")["ticket"] is None
    assert seeded("sales", "S-1044")["po_usd_per_t"] != seeded("sales", "S-1044")["contract_usd_per_t"]
    for department in departments:
        path = f"/api/registers/{department}/{case}"
        fixture = json.loads(client.request(f"/api/registers/{department}/S-1042"))[-1]["record"]
        if not verify_only:
            client.request(path, {"expected_revision": 0, "record": fixture})
            if department == "scales":
                corrected = {**fixture, "gross_kg": 35000}
                edit = {"expected_revision": 1, "record": corrected}
                client.request(path, edit)
                client.request(path, edit, expected=409)
        rows = json.loads(client.request(path))
        assert rows[-1]["record"] == fixture, department
        if department == "scales":
            assert [row["revision"] for row in rows] == [2, 1]
            assert rows[0]["record"]["gross_kg"] - rows[0]["record"]["tare_kg"] == 20000
        else:
            assert [row["revision"] for row in rows] == [1]
    return case


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8100")
    parser.add_argument("--verify-case", help="Verify the same case again after a restart")
    args = parser.parse_args()
    case_id = args.verify_case or f"GCLOUD-TEST-{uuid4().hex[:12]}"
    print(check(LegacyClient(args.url, os.environ["OPERATIONS_PASSWORD"]), case_id,
                verify_only=bool(args.verify_case)))
