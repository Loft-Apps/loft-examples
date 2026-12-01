"""Everything a Python tool needs to know about Loft. Copy this file.

Your tool has no accounts, no billing and no file storage of its own. Studios
sign in with Loft, each run is paid for in the studio's Loft tokens, and the
results go back into the studio's Loft project.

    1. Sign in with Loft     standard OAuth 2.1 + PKCE
    2. Around each run       pick the input in Loft, reserve tokens, deliver
                             the files, charge what it used

Settings (environment): LOFT_URL (the sandbox at http://localhost:9100 unless
set; https://app.loftapps.com for real), LOFT_CLIENT_ID (from Loft's Developers app), APP_URL
(where your tool runs). Needs `requests`.

`session` is any dict you keep on the server for this person; this file reads
and writes its "loft", "verifier" and "state" keys.
"""

import base64
import hashlib
import os
import secrets
import urllib.parse

import requests

# The sandbox unless told otherwise: a forgotten setting fails loudly on your
# machine instead of quietly signing people in to the real Loft.
LOFT = os.environ.get("LOFT_URL", "http://localhost:9100").rstrip("/")
CLIENT_ID = os.environ.get("LOFT_CLIENT_ID", "")     # from Loft's Developers app
APP_URL = os.environ.get("APP_URL", "http://localhost:9120").rstrip("/")
REDIRECT_URI = APP_URL + "/loft/callback"
PICKED_URI = APP_URL + "/loft/picked"       # where Loft sends the person back after picking


class LoftRefused(Exception):
    """Loft said no (out of tokens, over the monthly limit ...). The message
    is written for the person using the tool: show it as it is."""

    def __init__(self, message, error=""):
        super().__init__(message)
        self.error = error


# ── 1. Sign in with Loft ───────────────────────────────────────────────────

def sign_in_url(session):
    """Where the "Sign in with Loft" button goes."""
    session["verifier"] = secrets.token_urlsafe(48)
    session["state"] = secrets.token_urlsafe(16)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(session["verifier"].encode()).digest()).rstrip(b"=").decode()
    return LOFT + "/oauth/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": session["state"]})


def finish_sign_in(session, args):
    """Loft sent the person back: swap the code for their key. The answer
    also says where to call (api_base) and who the studio is."""
    if args.get("error") or args.get("state") != session.pop("state", None):
        raise LoftRefused("Sign-in was cancelled.")
    session["loft"] = _token({
        "grant_type": "authorization_code", "code": args["code"], "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI, "code_verifier": session.pop("verifier")})


def _token(form):
    r = requests.post(LOFT + "/oauth/token", data=form)
    body = _json(r)
    if r.status_code >= 400 or "access_token" not in body:
        raise LoftRefused(body.get("error_description") or "Sign-in with Loft failed.",
                          body.get("error", "sign_in_failed"))
    return body


def _json(r):
    try:
        return r.json()
    except ValueError:      # not JSON: a proxy's error page, a timeout ...
        return {"error": "unavailable", "message": "Loft is unavailable. Try again shortly."}


# ── 2. Around each run ─────────────────────────────────────────────────────

class Loft:
    def __init__(self, session):
        self.session = session
        self.me = session["loft"]       # access_token, refresh_token, api_base, organization

    def call(self, method, path, files=None, raw=False, **kwargs):
        for attempt in (1, 2):
            # a path, or (name, bytes); opened afresh for a retry
            opened = [("files", open(f, "rb") if isinstance(f, str) else tuple(f)) for f in files] if files else None
            try:
                r = requests.request(method, self.me["api_base"] + path, files=opened, headers={
                    "Authorization": "Bearer " + self.me["access_token"]}, **kwargs)
            finally:
                for _, f in opened or []:
                    if hasattr(f, "close"):
                        f.close()
            if r.status_code == 401 and attempt == 1:
                self._refresh()
                continue
            if raw and r.status_code < 400:
                return r.content
            body = _json(r)
            if r.status_code >= 400 or "error" in body:
                raise LoftRefused(body.get("message") or "Loft refused", body.get("error", ""))
            return body

    def _refresh(self):
        try:
            new = _token({"grant_type": "refresh_token", "refresh_token": self.me["refresh_token"],
                          "client_id": CLIENT_ID})
        except LoftRefused:
            raise LoftRefused("Your Loft sign-in has expired. Sign in again.", "signed_out")
        self.me.update(new)
        self.session["loft"] = self.me

    def tokens(self):
        """Tokens left this month, and the projects this person may charge."""
        return self.call("GET", "/tokens")

    def pick(self, project, kind, state, multiple=False):
        """Send the person to Loft to choose files from the project (several
        with multiple=True). You never browse their project: you get exactly
        what they pick, for a day. Returns the address to send their browser to."""
        return self.call("POST", "/tokens/picks", json={
            "project": project, "kind": kind, "state": state, "multiple": bool(multiple),
            "return_to": PICKED_URI})["url"]

    def picked(self, pick):
        """What they chose: [{code, name, asset, ...}] (empty if they cancelled)."""
        return self.call("GET", "/tokens/picks/%s" % pick)["files"]

    def download(self, code):
        """A picked file's bytes."""
        return self.call("GET", "/tokens/files/%s" % code, raw=True)

    def reserve(self, project, tokens, run_id, description):
        """Before the work: the most this run could cost. Raises LoftRefused if
        the studio can't or won't pay; then do no work."""
        return self.call("POST", "/tokens/holds", json={
            "project": project, "tokens": tokens, "reference": run_id,
            "description": description})["hold"]

    def deliver(self, hold, paths, note="", inputs=()):
        """The run's results, all in one call, into the studio's project.
        `paths`: file paths, or (name, bytes) pairs. `inputs`: the picked files
        they were made from, so Loft keeps the lineage."""
        return self.call("POST", "/tokens/holds/%s/files" % hold, files=paths,
                         data={"note": note, "inputs": list(inputs)})

    def charge(self, hold, tokens, description=""):
        """What the run actually cost, at most what was reserved."""
        return self.call("POST", "/tokens/holds/%s/charge" % hold,
                         json={"tokens": tokens, "description": description})

    def release(self, hold, description=""):
        """The run failed: give everything back. Never raises, so it can't hide
        the error that made the run fail."""
        try:
            return self.call("POST", "/tokens/holds/%s/release" % hold,
                             json={"description": description})
        except Exception:
            return None     # an unreleased hold is released by Loft after 24 hours

    def result_url(self, project, asset_code):
        """The page in Loft where a delivered result is: link the person there."""
        return "%s/%s/asset/%s" % (self.me["api_base"][:-len("/api/v1")], project, asset_code)

    def run(self, project, tokens, description, work, run_id=None):
        """The whole run in one call: reserve, work, deliver, charge, and
        release if anything fails. `work()` returns {"files": [...], "note":
        "...", "inputs": [picked codes], "tokens": what it actually cost, if
        less than reserved}. Returns {hold, charged, saved, link}; raises
        LoftRefused (show its message) if Loft said no before any work."""
        hold = self.reserve(project, tokens, run_id or "run-" + secrets.token_hex(6), description)
        try:
            result = work()
            saved = self.deliver(hold, result["files"], result.get("note", ""), result.get("inputs") or ())
            charged = self.charge(hold, result.get("tokens", tokens), description)
        except Exception:
            self.release(hold, "Run failed")
            raise
        return {"hold": hold, "charged": charged["charged"], "saved": saved,
                "link": self.result_url(project, saved["asset_code"])}
