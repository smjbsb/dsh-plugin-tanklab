"""TankLab HTTP client, Python 3.9+, standard library only."""
import argparse
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Client:
    def __init__(self, base, key, seat=False):
        url = urlsplit(base)
        if not url.hostname or url.username or url.password or url.path or url.query or url.fragment or not (
            url.scheme == "https" or url.scheme == "http" and url.hostname == "127.0.0.1"
        ):
            raise ValueError("Use a trusted HTTPS origin or local 127.0.0.1")
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("Missing or invalid key")
        self.api = base + "/api/"
        self.url = base + ("/api/seat/" if seat else "/api/match/")
        self.seat = seat
        self.headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        self.http = build_opener(NoRedirect())

    def call(self, path, data=None):
        if not re.fullmatch(r"state|join|ready|move|leave|review|history|replay|[a-f0-9-]{36}(/analysis|/replay)?", path):
            raise ValueError("Unknown endpoint")
        return self._request(self.url, path, data)

    def publish_revision(self, review, script, note, submitted_by):
        """Submit an onIdle candidate to the paired post-match trial."""
        if self.seat or not review.get("matchId") or review.get("forfeit"):
            raise ValueError("A completed match is required")
        if review.get("evolution", {}).get("accepted"):
            raise ValueError("Strategy already upgraded")
        tank = self._request(self.api, "tanks", None)[0]
        result = self._request(self.api, "league/publish", {
            "tank": {"id": tank["id"]}, "branch": review.get("branch", "main"), "base": review["baseVersion"], "matchId": review["matchId"],
            "script": script, "note": note, "submittedBy": submitted_by,
        })

        if result["versions"][0].get("matchId") != review["matchId"] or result["version"] != review["baseVersion"] + 1:
            raise RuntimeError("Revision not confirmed")
        return result

    def _request(self, url, path, data):
        raw = None if data is None else json.dumps(data, ensure_ascii=False).encode()
        try:
            with self.http.open(Request(url + path, raw, self.headers), timeout=8) as response:
                return json.load(response)
        except HTTPError as err:
            if err.code == 409 and path == "move":
                return self.call("state")
            raise RuntimeError(f"TankLab HTTP {err.code} on {path}") from None

    def play(self, choose, mode="ranked", clock="standard", retries=0, fill=False, controller=None):
        s = self.call("state")
        if not self.seat and s["phase"] not in ("queued", "preparing", "playing"):
            body = dict(mode=mode, clock=clock, retries=retries, allowAI=fill)
            if controller:
                body["controller"] = controller
            s = self.call("join", body)
        identity = s.get("series")
        while True:
            phase = s["phase"]
            if phase == "done":
                if not self.seat and s["id"] != identity:
                    raise RuntimeError("Match changed")
                return s if self.seat else s["review"]
            if phase not in ("waiting", "interval", "queued", "preparing", "playing"):
                raise RuntimeError(s.get("code", phase))
            if not self.seat and not fill and (s.get("fillAt") or s.get("ai")):
                raise RuntimeError("Existing match allows AI")
            if not self.seat and s.get("mode") != mode:
                raise RuntimeError("Mode changed")
            if phase in ("preparing", "playing"):
                current = s["series"] if self.seat else s["id"]
                identity = identity or current
                if current != identity:
                    raise RuntimeError("Match changed")
                if phase == "preparing" and not s["ready"]:
                    s = self.call("ready", {"id": current})
                    continue
                if phase == "playing" and not s["submitted"]:
                    action = choose(s)
                    if action not in s["legal"]:
                        raise ValueError("Illegal action")
                    time.sleep(0.15)
                    s = self.call("move", dict(id=s["id"], turn=s["turn"], action=action))
                    continue
            time.sleep(0.2 if phase == "playing" else 0.8)
            s = self.call("state")


def decide(s):
    """Replace this callback to try a new strategy. Coordinates are s['me']['x'], s['me']['y']."""
    distance = s.get("starDistance")
    reachable = distance is not None and distance <= min(s.get("starTTL") or 0, 70 - s.get("turn", 0))
    step = s.get("starMove") if reachable and not s.get("dangerTurns") else None
    priority = distance == 1 or s.get("battleStatus", {}).get("stagnant")
    for action in (s.get("suggested"), s.get("dodgeMove"), step if priority else None,
                   s.get("fallbackMove"), "pulse", "turn", step, "stay"):
        if action in s["legal"]:
            return action


