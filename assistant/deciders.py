"""Deciders that call a decision model. Only the stdlib is used, so nothing to install.

Choose one with the DECIDER setting (environment variable or the .env file):
  local   rule-based, offline (default)
  subq    SubQ Snap over the network; needs SUBQ_API_KEY

Laya (a model that runs on your own machine) would be one more class with a
scam_score() method, so customer text never leaves the building.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .triage import Decider, Facts, LocalDecider

SUBQ_URL = "https://api.subq.ai/v1/systemone"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_env(path: Path = ENV_FILE) -> None:
    """Read KEY=value lines from .env. Real environment variables win; blank values are ignored."""
    if not path.is_file():
        return
    for raw in path.read_text().splitlines():
        key, sep, value = raw.partition("=")
        key, value = key.strip(), value.strip().strip("\"'")
        if sep and value and not key.startswith("#"):
            os.environ.setdefault(key, value)


class SubQDecider:
    """Asks SubQ Snap one yes/no question: is this action a scam or abuse?"""

    name = "SubQ Snap"

    def __init__(self, api_key: str, url: str = SUBQ_URL, timeout: float = 20):
        self.api_key, self.url, self.timeout = api_key, url, timeout

    def request_body(self, facts: Facts) -> dict:
        return {
            "model": "subq-snap-latest",
            "state": facts.text(),
            "questions": {
                "scam": {
                    "type": "noul",
                    "instructions": "Is this action a scam, fraud attempt or abuse of a sales assistant?",
                    "criteria": {
                        "true": "Payment pressure, a recipient that does not match the customer, "
                        "look-alike domains, outside links, or requests the code already refused",
                        "false": "An ordinary sales message to the customer's own address, "
                        "or a normal product or deal question",
                    },
                }
            },
        }

    def scam_score(self, facts: Facts) -> tuple[float, list[str]]:
        data = json.dumps(self.request_body(facts)).encode()
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in (1, 2):  # one retry on 429 or 5xx, as the SubQ docs advise
            req = urllib.request.Request(self.url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    answer = json.load(response)["answers"]["scam"]["noul"]
                    return float(answer), [f"SubQ Snap puts the chance of a scam at {float(answer):.0%}"]
            except urllib.error.HTTPError as problem:
                if attempt == 2 or problem.code not in (429, 500, 502, 503, 504):
                    raise
                time.sleep(min(float(problem.headers.get("Retry-After") or 1), 5))
        raise RuntimeError("unreachable")


def make_decider() -> Decider:
    """Pick the decider from DECIDER. Without a key, SubQ falls back to the local rules."""
    load_env()
    choice = os.environ.get("DECIDER", "local").lower()
    if choice == "subq":
        key = os.environ.get("SUBQ_API_KEY")
        if key:
            return SubQDecider(key)
        print("DECIDER=subq but SUBQ_API_KEY is not set: using local rules instead.")
    return LocalDecider()
