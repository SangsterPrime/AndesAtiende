"""Sequential, bounded end-to-end chat measurement; not a provider load test."""
import argparse
import json
import math
import time

import httpx

QUERIES = [
    "No tengo internet",
    "Mi conexión a internet falla",
    "Mi router no funciona",
]


def percentile(values, p):
    if not values:
        return None
    return round(sorted(values)[math.ceil(len(values) * p) - 1], 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--samples", type=int, default=10, choices=range(1, 21))
    args = parser.parse_args()
    if not args.url.startswith("https://"):
        parser.error("HTTPS required")
    rows = []
    with httpx.Client(base_url=args.url.rstrip("/"), timeout=45) as client:
        for i in range(args.samples):
            start = time.monotonic()
            row = {"sample": i+1, "initial_s": None, "total_s": None, "state": "error"}
            try:
                response = client.post("/api/chat", json={"mensaje": QUERIES[i % len(QUERIES)]})
                row["initial_s"] = round(time.monotonic() - start, 3)
                response.raise_for_status()
                data = response.json()
                row["prediction_id"] = data["prediccion_id"]
                row["intent"] = data["intencion"]
                row["state"] = "timeout"
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    result = client.get("/api/chat/respuesta/" + data["prediccion_id"], timeout=5)
                    result.raise_for_status()
                    payload = result.json()
                    state = payload["estado_llm"]
                    if state != "pendiente":
                        row["state"] = state
                        if state == "lista" and not str(payload.get("respuesta_llm") or "").strip():
                            row["state"] = "invalid"
                        break
                    time.sleep(0.5)
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                row["state"] = "error"
                row["error"] = type(error).__name__
                if isinstance(error, httpx.HTTPStatusError):
                    row["http"] = error.response.status_code
            row["total_s"] = round(time.monotonic() - start, 3)
            rows.append(row)
            print(json.dumps(row), flush=True)
            if i+1 < args.samples:
                time.sleep(2)
    successes = [r["total_s"] for r in rows if r["state"] == "lista"]
    print(json.dumps({"samples": len(rows), "successes": len(successes),
                      "failures": len(rows)-len(successes),
                      "p50_success_s": percentile(successes, .5),
                      "p95_success_s": percentile(successes, .95),
                      "all_success_and_p95_below_3s": len(successes)==len(rows) and percentile(successes, .95)<3,
                      "method": "nearest rank; sequential; includes HTTPS and polling; no discarded attempts"}))


if __name__ == "__main__":
    main()
