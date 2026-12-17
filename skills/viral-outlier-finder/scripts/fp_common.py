#!/usr/bin/env python3
"""Shared helpers for the Fetchproof social research skills.

Standard library only (Python 3.8+). Reads FETCHPROOF_API_KEY from the environment.
"""
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_BASE = os.environ.get("FETCHPROOF_API_BASE", "https://api.fetchproof.com").rstrip("/")
USER_AGENT = "fetchproof-social-research-skills/0.1"


class ApiError(Exception):
    def __init__(self, status, body):
        self.status = status
        self.body = body if isinstance(body, dict) else {}
        super().__init__(f"HTTP {status}: {self.body.get('error') or self.body.get('message') or 'request failed'}")


def api_key():
    key = os.environ.get("FETCHPROOF_API_KEY", "").strip()
    if not key:
        sys.stderr.write(
            "FETCHPROOF_API_KEY is not set. Get a key with 100 free credits (no card) at "
            "https://app.fetchproof.com, then run: export FETCHPROOF_API_KEY=...\n")
        sys.exit(2)
    return key


class Client:
    """Counts calls and credits. Stops before a call that would pass max_credits."""

    def __init__(self, max_credits=20, timeout=90):
        self.key = api_key()
        self.max_credits = max_credits
        self.timeout = timeout
        self.calls = 0
        self.charged = 0
        self.notes = []

    def budget_left(self):
        return self.max_credits - self.charged

    def get(self, path, params=None, retries=1):
        if self.budget_left() <= 0:
            self.notes.append(f"credit cap of {self.max_credits} reached before {path}")
            raise ApiError(0, {"error": "credit_cap_reached"})
        params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        url = f"{API_BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={
            "x-api-key": self.key, "accept": "application/json", "user-agent": USER_AGENT})
        attempt = 0
        while True:
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    status, body = resp.status, json.loads(resp.read() or b"{}")
                break
            except urllib.error.HTTPError as e:
                try:
                    body = json.loads(e.read() or b"{}")
                except ValueError:
                    body = {}
                status = e.code
                if status in (429, 500, 502, 503, 504) and attempt < retries:
                    attempt += 1
                    time.sleep(2 * attempt)
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if attempt < retries:
                    attempt += 1
                    time.sleep(2 * attempt)
                    continue
                status, body = 0, {"error": "network_error", "message": str(e)}
                break
        self.calls += 1
        if isinstance(body, dict):
            self.charged += body.get("credits_charged") or 0
        if status >= 400 or status == 0:
            raise ApiError(status, body)
        return body

    def try_get(self, path, params=None, label=None):
        """Like get(), but records the failure in notes and returns None."""
        try:
            return self.get(path, params)
        except ApiError as e:
            err = e.body.get("error") or ""
            msg = e.body.get("message") or ""
            if err == "credit_cap_reached":
                pass
            elif err == "requires_paid_pack":
                self.notes.append(f"{label or path}: requires a purchased credit pack on this account (not charged)")
            else:
                self.notes.append(f"{label or path}: HTTP {e.status} {err} {msg}".strip())
            return None

    def credits_line(self):
        return f"Calls: {self.calls}. Credits charged: {self.charged}."


def median(values):
    vals = [v for v in values if isinstance(v, (int, float))]
    return statistics.median(vals) if vals else None


def fmt_n(n):
    if n is None:
        return "?"
    n = float(n)
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= div:
            return f"{n / div:.1f}".rstrip("0").rstrip(".") + suf
    return str(int(n))


def clean(text, limit=None):
    t = re.sub(r"\s+", " ", text or "").strip()
    if limit and len(t) > limit:
        t = t[: limit - 1].rstrip() + "…"
    return t


def md_escape(text):
    return (text or "").replace("|", "\\|")


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def detect_platform(url):
    u = url.lower()
    if "youtube.com" in u or "youtu.be" in u:
        return "youtube"
    if "tiktok.com" in u:
        return "tiktok"
    if "instagram.com" in u:
        return "instagram"
    if "facebook.com" in u or "fb.watch" in u or "fb.com" in u:
        return "facebook"
    if "reddit.com" in u or "redd.it" in u:
        return "reddit"
    return None
