"""Wait for EC2 to acknowledge the exact approval, then test public contracts."""
import json
import os
import sys
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from smoke import comprobar


def main():
    base = sys.argv[1].rstrip("/")
    if urlparse(base).scheme != "https":
        raise ValueError("Public HTTPS URL required")
    expected = {"commit": os.environ["GITHUB_SHA"], "run_id": os.environ["GITHUB_RUN_ID"],
                "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"]}

    def acknowledged():
        try:
            request = Request(f"{base}/deploy-status.json?run={expected['run_id']}&attempt={expected['run_attempt']}",
                              headers={"Cache-Control": "no-cache"})
            with urlopen(request, timeout=10) as response:
                actual = json.loads(response.read(8192))
            return all(actual.get(k) == v for k, v in expected.items())
        except (OSError, ValueError, AttributeError):
            return False

    deadline = time.monotonic() + 600
    while not acknowledged():
        if time.monotonic() >= deadline:
            raise SystemExit("EC2 did not acknowledge this exact release within 10 minutes")
        time.sleep(15)
    print("EC2 confirmed exact commit and workflow attempt")
    comprobar(base)
    if not acknowledged():
        raise SystemExit("Deployment changed during smoke test")


if __name__ == "__main__":
    main()
