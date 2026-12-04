#!/usr/bin/env python3
"""Loft sandbox: a pretend Loft on your own computer, for building a tool
that takes Loft tokens before you have a Loft account.

    python3 sandbox/loft_sandbox.py            # then open http://localhost:9100

It speaks the same Sign in with Loft, token API and website API as
app.loftapps.com, with
a pretend studio ("Sandbox Studio"), two projects, some published takes to
pick, and a wallet you can set to anything. Point your tool at it with

    LOFT_URL=http://localhost:9100
    LOFT_CLIENT_ID=anything-you-like

and every call your tool makes shows up on the sandbox's page: reservations,
charges, refusals, delivered files and what they were made from.

A WEBSITE (people sign in with Loft and generate with their own tokens,
clients/browser/loft.js) uses it the same way: Loft.init({ name, server:
"http://localhost:9100" }). Generations are pretend: they finish after a few
seconds with a sample image (a prompt with "fail" in it fails, to test your
error handling), and cost what a real one would, plus your fee if you set one. When it works
here, register the tool in Loft and swap the two settings; nothing else changes.

No packages needed: Python 3.9 or newer, standard library only. Nothing is
kept when it stops (delivered files stay in --delivered until Reset).

    --port 9100       where it listens
    --auto            approve sign-ins and picks without asking (for scripts
                      and coding agents that can't click)
    --delivered DIR   where files tools deliver are kept (default: a folder
                      in the system's temp directory)
"""

import argparse
import base64
import hashlib
import html
import json
import mimetypes
import os
import re
import secrets
import shutil
import threading
import time
import urllib.parse
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")
# Outside the repo by default, so testing never writes into loft-examples.
DELIVERED = os.path.join(__import__("tempfile").gettempdir(), "loft-sandbox-delivered")

ORG = {"code": "sandbox", "name": "Sandbox Studio",
       "contact": {"name": "Sam Sandbox", "email": "owner@sandbox.example"}}
PROJECTS = [{"code": "SANDBOX-1", "name": "The Keeper's Light"},
            {"code": "SANDBOX-2", "name": "Night Ferry"}]
APP = "/sandbox/loft"                  # the org's app, as on app.loftapps.com/<org>/<app>
API = APP + "/api/v1"
KINDS = {
    "image": {"png", "jpg", "jpeg", "exr", "tif", "tiff", "webp", "bmp", "dpx", "tga", "gif"},
    "video": {"mp4", "mov", "webm", "m4v", "mkv", "avi", "mxf"},
    "audio": {"wav", "mp3", "m4a", "aac", "ogg", "flac"},
    "": None,
}
MAX_RESERVE = 100000
REFERENCE_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,80}$")
AUTO = False
LOCK = threading.RLock()


def fresh_state():
    return {
        "wallet": 5000,             # the studio's tokens
        "month_limit": 500,         # what it lets your tool charge a month
        "run_limit": 0,             # most one run may reserve (0: no cap)
        "paused": False,            # the studio paused your tool for this person
        "projects": [p["code"] for p in PROJECTS],   # projects your tool may charge
        "fee_percent": 0,           # a website's fee (sites using a registered id)
        "codes": {}, "keys": {}, "refresh": {}, "clients": {}, "queue": {},
        "holds": {}, "references": {}, "picks": {}, "deliveries": [], "log": [],
        "made_projects": [],        # projects a website started (POST /jobs)
        "uploads": [],              # files a website added (POST /jobs/<job>/files)
    }


STATE = fresh_state()


def log(kind, text, ok=True):
    STATE["log"].insert(0, {"at": time.strftime("%H:%M:%S"), "kind": kind, "text": text, "ok": ok})
    del STATE["log"][200:]


class Refused(Exception):
    def __init__(self, status, error, message, **extra):
        super().__init__(message)
        self.status, self.error, self.extra = status, error, extra

    def body(self):
        return dict({"error": self.error, "message": str(self)}, **self.extra)


# ── takes the studio has published (what a pick can choose from) ──────────

def published():
    """Every file in sandbox/samples, as a published take in each project.
    Drop your own files in there to pick them."""
    out = []
    if not os.path.isdir(SAMPLES):
        return out
    for name in sorted(os.listdir(SAMPLES)):
        path = os.path.join(SAMPLES, name)
        if name.startswith(".") or not os.path.isfile(path):
            continue
        for p in PROJECTS:
            code = "ITEM-" + hashlib.sha1(("%s/%s" % (p["code"], name)).encode()).hexdigest()[:8].upper()
            out.append({"code": code, "name": name, "path": path, "project": p["code"],
                        "asset": os.path.splitext(name)[0].replace("-", " ").title(),
                        "library": "Renders", "version": 1, "status": "Published"})
    for d in STATE["deliveries"]:       # what tools delivered, once "published" here
        for f in d["files"]:
            if f.get("published"):
                out.append(f)
    return out


def take(code):
    return next((t for t in published() if t["code"] == code), None)


def kind_ok(kind, name):
    allowed = KINDS.get(kind)
    return allowed is None or name.rsplit(".", 1)[-1].lower() in allowed


# ── the rules, as Loft applies them ────────────────────────────────────────

def month_used(client):
    return sum(h["captured"] if h["status"] == "captured" else h["amount"]
               for h in STATE["holds"].values()
               if h["client"] == client and h["status"] in ("open", "captured") and not h.get("generation"))


def available():
    held = sum(h["amount"] for h in STATE["holds"].values() if h["status"] == "open")
    return STATE["wallet"] - held


def whole_tokens(value):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        raise Refused(400, "bad_request", "tokens must be a number")
    if amount != amount or amount <= 0:
        raise Refused(400, "bad_request", "tokens must be more than 0")
    if amount != int(amount):
        raise Refused(400, "bad_request", "tokens must be a whole number of tokens")
    return int(amount)


def tool(key):
    return key["client"]


def check_project(key, project, what="charge"):
    if project not in STATE["projects"]:
        raise Refused(403, "project_not_allowed",
                      "%s can't %s that project: it isn't enabled for it, or you can't see it."
                      % (tool(key), what))


def check_paused(key):
    if STATE["paused"]:
        raise Refused(403, "paused", "Your organization has paused %s for you. Ask its owner or an admin."
                      % tool(key))


def status(key):
    used = month_used(key["client"])
    return {"vendor": key["client"], "organization": ORG["code"],
            "artist": "art_" + hashlib.sha256(("%s:sandbox-artist" % key["client"]).encode()).hexdigest()[:20],
            "wallet": int(STATE["wallet"]), "month_limit": STATE["month_limit"],
            "month_used": int(used), "month_left": max(0, int(STATE["month_limit"] - used)),
            "projects": [p for p in all_projects() if p["code"] in STATE["projects"]]}


def reserve(key, body):
    tokens = whole_tokens(body.get("tokens"))
    if tokens > MAX_RESERVE:
        raise Refused(400, "bad_request", "A run can reserve at most %s tokens" % format(MAX_RESERVE, ","))
    reference = body.get("reference") or ""
    if not REFERENCE_RE.match(reference):
        raise Refused(400, "bad_request",
                      "reference is required: your own id for this run (letters, digits, . _ : -)")
    project = body.get("project") or ""
    check_project(key, project)
    check_paused(key)
    name = tool(key)
    again = STATE["references"].get((key["client"], reference))
    if again:
        h = STATE["holds"][again]
        return {"hold": h["hold"], "tokens": h["amount"], "project": h["project"]}
    if STATE["run_limit"] and tokens > STATE["run_limit"]:
        raise Refused(402, "run_limit",
                      "This organization lets %s charge at most %s tokens a run; this run needs %s. "
                      "An owner or admin can change it in Outside Tools."
                      % (name, format(STATE["run_limit"], ","), format(tokens, ",")),
                      run_limit=STATE["run_limit"], required=tokens)
    left = STATE["month_limit"] - month_used(key["client"])
    if tokens > left:
        raise Refused(402, "monthly_limit",
                      "%s has %s tokens left of this organization's monthly limit of %s; this run needs %s. "
                      "An owner or admin can raise the limit."
                      % (name, format(max(0, int(left)), ","), format(STATE["month_limit"], ","),
                         format(tokens, ",")), month_left=max(0, int(left)), required=tokens)
    if tokens > available():
        raise Refused(402, "insufficient_tokens",
                      "The organization has %s tokens; this run needs %s. An owner can add tokens."
                      % (format(max(0, int(available())), ","), format(tokens, ",")),
                      available=max(0, int(available())), required=tokens)
    code = "HOLD-" + secrets.token_hex(4).upper()
    STATE["holds"][code] = {"hold": code, "client": key["client"], "project": project, "amount": tokens,
                            "captured": 0, "status": "open", "reference": reference,
                            "description": (body.get("description") or "%s run" % name)[:200],
                            "at": time.strftime("%H:%M:%S")}
    STATE["references"][(key["client"], reference)] = code
    return {"hold": code, "tokens": tokens, "project": project}


def own_hold(key, code):
    h = STATE["holds"].get(code or "")
    if not h or h["client"] != key["client"]:
        raise Refused(404, "no_such_hold", "No reservation [%s] for you." % code)
    return h


def charge(key, code, body):
    try:
        tokens = 0 if float(body.get("tokens")) == 0 else whole_tokens(body.get("tokens"))
    except (TypeError, ValueError):
        raise Refused(400, "bad_request", "tokens must be a number")
    if tokens == 0:
        return release(key, code, {"description": body.get("description") or "Nothing used"})
    h = own_hold(key, code)
    if h["status"] == "open":
        check_paused(key)
    if h["status"] == "captured":
        return {"hold": code, "charged": h["captured"], "returned": h["amount"] - h["captured"],
                "replayed": True}
    if h["status"] != "open":
        raise Refused(409, "hold_closed", "That reservation was already released, so there is nothing to charge.")
    if tokens > h["amount"]:
        raise Refused(400, "more_than_reserved",
                      "Can't charge %s tokens against a reservation of %s. Reserve again for the rest."
                      % (format(tokens, ","), format(h["amount"], ",")))
    h["status"], h["captured"] = "captured", tokens
    STATE["wallet"] -= tokens
    return {"hold": code, "charged": tokens, "returned": h["amount"] - tokens, "replayed": False}


def release(key, code, body):
    h = own_hold(key, code)
    if h["status"] == "captured":
        raise Refused(409, "hold_closed", "That reservation was already charged.")
    replayed = h["status"] != "open"
    h["status"] = "released"
    return {"hold": code, "charged": 0, "returned": h["amount"], "replayed": replayed}


def picked_codes(key):
    """{item code: project} picked for this tool in the last day."""
    out = {}
    for p in STATE["picks"].values():
        if p["client"] == key["client"] and p["status"] == "picked" and time.time() - p["picked_at"] < 86400:
            for c in p["items"]:
                out[c] = p["project"]
    return out


def same_origin(a, b):
    a, b = urllib.parse.urlparse(a), urllib.parse.urlparse(b)
    return (a.scheme, a.netloc) == (b.scheme, b.netloc)


def start_pick(key, body):
    project = body.get("project") or ""
    check_project(key, project, "use")
    check_paused(key)
    kind = (body.get("kind") or "").strip().lower()
    if kind not in KINDS:
        raise Refused(400, "bad_request", "kind must be one of: image, video, audio (or leave it out)")
    return_to = body.get("return_to") or ""
    if not same_origin(return_to, key["redirect_uri"]):
        raise Refused(400, "bad_request",
                      "return_to must be on the same site as one of the tool's return addresses "
                      "(here: %s, the address you signed in with)" % key["redirect_uri"])
    state = body.get("state") or ""
    if len(state) > 256:
        raise Refused(400, "bad_request", "state is at most 256 characters")
    code = "PICK-" + secrets.token_hex(4).upper()
    expires = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
    STATE["picks"][code] = {"pick": code, "client": key["client"], "project": project, "kind": kind,
                            "multiple": body.get("multiple", True) is not False, "return_to": return_to,
                            "state": state, "status": "open", "items": [], "created": time.time(),
                            "picked_at": 0}
    return {"pick": code, "project": project, "kind": kind, "expires": expires}


def pick_files(key, code):
    p = STATE["picks"].get(code or "")
    if not p or p["client"] != key["client"]:
        raise Refused(404, "no_such_pick", "No pick [%s] for you." % code)
    out = {"pick": code, "status": p["status"], "project": p["project"], "files": []}
    if p["status"] == "open" and time.time() - p["created"] > 3600:
        out["status"] = "expired"
    if out["status"] != "picked":
        return out
    for c in p["items"]:
        t = take(c)
        if t:
            out["files"].append({k: t[k] for k in ("code", "name", "asset", "library", "version", "status")})
    return out


def readable(key, code):
    check_paused(key)
    project = picked_codes(key).get(code or "")
    t = take(code)
    if not project or not t or project not in STATE["projects"]:
        raise Refused(404, "not_picked", "That file wasn't picked for %s, or the pick has expired." % tool(key))
    return t


def deliver(key, code, form, files):
    h = own_hold(key, code)
    if h["status"] == "released":
        raise Refused(409, "hold_closed", "That reservation was released, so there is nothing to deliver.")
    raw = form.get("inputs", [])
    if len(raw) == 1 and "," in raw[0]:
        raw = raw[0].split(",")
    inputs = [c.strip() for c in raw if c.strip()]
    picked = picked_codes(key)
    bad = [c for c in inputs if picked.get(c) != h["project"]]
    if bad:
        raise Refused(400, "not_picked", "inputs must be files picked for %s in this run's project: %s"
                      % (tool(key), ", ".join(bad[:5])))
    if not files:
        raise Refused(400, "bad_request", "Send one or more files in the multipart field \"files\".")
    asset = "TOOL-" + hashlib.sha1(("%s/%s" % (h["project"], site_name(key["client"]))).encode()).hexdigest()[:8].upper()
    note = ((form.get("note") or [""])[0]).strip()[:500] or "%s run %s" % (tool(key), h["reference"])
    folder = os.path.join(DELIVERED, h["project"], re.sub(r"[^A-Za-z0-9._-]+", "_", site_name(key["client"])))
    os.makedirs(folder, exist_ok=True)
    items = []
    for name, data in files:
        name = os.path.basename(name) or "file"
        version = 1 + sum(1 for d in STATE["deliveries"] for f in d["files"]
                          if f["project"] == h["project"] and f.get("asset_code") == asset and f["name"] == name)
        base, ext = os.path.splitext(name)
        path = os.path.join(folder, "%s_v%03d%s" % (base, version, ext))
        with open(path, "wb") as out:
            out.write(data)
        item = "ITEM-" + secrets.token_hex(4).upper()
        items.append({"code": item, "name": name, "version": version, "path": path, "project": h["project"],
                      "asset": site_name(key["client"]), "asset_code": asset, "library": "Tools", "status": "Checked in",
                      "size": len(data)})
    STATE["deliveries"].insert(0, {"hold": code, "project": h["project"], "client": key["client"],
                                   "asset_code": asset, "note": note, "inputs": list(dict.fromkeys(inputs)),
                                   "files": items, "at": time.strftime("%H:%M:%S")})
    return {"asset_code": asset, "project": h["project"],
            "items": [{"code": i["code"], "name": i["name"], "version": i["version"]} for i in items],
            "action_code": "ACTION-" + secrets.token_hex(4).upper()}


# ── a website: generate with the person's tokens ────────────────────────────
#
# What clients/browser/loft.js calls. Models and prices are pretend; the rules
# (projects, the wallet, the fee, refunds on failure) are Loft's.

# price: what Loft's listing says (ai.generate.price_list): tokens per unit,
# and typical, one run at the default settings.
MODELS = [
    {"model": "sandbox-image", "name": "Sandbox Image", "types": ["text_to_image"], "tokens": 4,
     "family": "Sandbox", "price": {"per": "image", "tokens": 4, "typical": 5},
     "description": "A pretend image model: returns a sample still.",
     "params": {"aspect_ratio": {"title": "Aspect Ratio", "type": "select", "values": ["16:9", "1:1", "9:16"], "default": "16:9"}}},
    {"model": "sandbox-edit", "name": "Sandbox Edit", "types": ["image_to_image"], "tokens": 6,
     "family": "Sandbox", "price": {"per": "image", "tokens": 6, "typical": 10},
     "inputs": "images to change (required)", "edits": True,
     "slots": [{"role": "reference", "param": "input_item_codes", "required": True, "max": None}],
     "description": "A pretend image-editing model: changes the images in input_item_codes.",
     "params": {"aspect_ratio": {"title": "Aspect Ratio", "type": "select", "values": ["16:9", "1:1", "9:16"], "default": "16:9"}}},
    {"model": "sandbox-video", "name": "Sandbox Video", "types": ["text_to_video"], "tokens": 20,
     "family": "Sandbox",
     "price": {"per": "second", "tokens": 4, "typical": 20, "by_resolution": {"720p": 4, "1080p": 8}},
     "description": "A pretend video model: returns a short sample clip.",
     "params": {"duration": {"title": "Duration", "type": "select", "values": [5, 10], "default": 5},
                "resolution": {"title": "Resolution", "type": "select", "values": ["720p", "1080p"], "default": "720p"},
                "aspect_ratio": {"title": "Aspect Ratio", "type": "select", "values": ["16:9", "9:16"], "default": "16:9"}}},
    {"model": "sandbox-animate", "name": "Sandbox Animate", "types": ["image_to_video"], "tokens": 20,
     "family": "Sandbox", "price": {"per": "second", "tokens": 4, "typical": 20},
     "inputs": "start frame (required), end frame", "starts_from": True,
     "slots": [{"role": "start_frame", "param": "start_image_code", "required": True, "max": 1},
               {"role": "end_frame", "param": "end_image_code", "required": False, "max": 1}],
     "description": "A pretend image-to-video model: animates from a start frame (start_image_code), "
                    "optionally to an end frame (end_image_code).",
     "params": {"duration": {"title": "Duration", "type": "select", "values": [5, 10], "default": 5}}},
]
RESULTS = {"image": "lamp-room.jpg", "video": "lamp-room-push-in.mp4"}   # what pretend generations make


def is_website_client(client, asked=False):
    """A website: it registered itself as one, or its sign-in asked for
    scope=website (loft.js does). Never by its id: tools' ids look the same."""
    return asked or bool((STATE["clients"].get(client) or {}).get("website"))


def site_name(client):
    """The name a site or tool registered with, else its id. Loft keeps what it
    makes or adds in an asset named after it, so a site that registers itself
    again (another browser) still finds its files."""
    return (STATE["clients"].get(client) or {}).get("name") or client


def fee_percent(client):
    """A website's fee applies only to a site using its registered id (in the
    sandbox: any client_id it didn't register itself), as on Loft."""
    return 0 if client in STATE["clients"] else STATE["fee_percent"]


def all_projects():
    return PROJECTS + STATE["made_projects"]


def jobs():
    out = [p for p in all_projects() if p["code"] in STATE["projects"]]
    return {"jobs": out, "count": len(out)}


def create_project(body):
    """POST /jobs. A name with "fail" in it is refused, as Loft refuses someone
    who may not make projects (or whose plan has as many as it allows)."""
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        raise Refused(400, "Bad Request", "name is required")
    if "fail" in name.lower():
        raise Refused(403, "Forbidden", "You can't start projects in %s. Ask its owner." % ORG["name"])
    code = "SANDBOX-%d" % (len(all_projects()) + 1)
    job = {"code": code, "name": name.strip()}
    if body.get("description"):
        job["description"] = str(body["description"])
    STATE["made_projects"].append(job)
    STATE["projects"].append(code)
    return job


CATALOGUE = os.path.join(HERE, "catalogue.json")


# Loft's token packs, as on GET /api/v1/packs (prices are Loft's: they may change).
PACKS = [
    {"code": "tokens_2k", "name": "2,000 tokens", "tokens": 2000, "price": {"amount_cents": 2500, "currency": "usd"}},
    {"code": "tokens_5k", "name": "5,000 tokens", "tokens": 5000, "price": {"amount_cents": 5500, "currency": "usd"}},
    {"code": "tokens_15k", "name": "15,000 tokens", "tokens": 15000, "price": {"amount_cents": 14900, "currency": "usd"}},
]


def buy_return(client, url):
    """The page to send the person back to after buying, or None: only a page
    on the website that sent them (same origin as one of its addresses), as on
    Loft. A client id the sandbox didn't register (a "vendor-..." id) may come
    back to localhost."""
    if not url:
        return None
    want = urllib.parse.urlparse(url)
    known = STATE["clients"].get(client)
    if known:
        ok = any(urllib.parse.urlparse(u)[:2] == want[:2] for u in known.get("redirect_uris") or [])
    else:
        ok = bool(client) and want.hostname in ("localhost", "127.0.0.1")
    return url if ok else None


def buy_page(q, bought=None):
    e = html.escape
    back = buy_return(q.get("client_id"), q.get("return"))
    site = (STATE["clients"].get(q.get("client_id")) or {}).get("name") or "the website"
    if bought:
        go = "<script>setTimeout(function(){location.href=%s}, 1500)</script>" % json.dumps(back) if back else ""
        return page("<div class='center card'><h2 style='margin-top:0;color:#e6e7ea;font-size:20px'>Thank you</h2>"
                    "<p>%s added (pretend: no money). Wallet: <b>%s</b> tokens.</p>%s%s</div>" % (
                        e(bought["name"]), format(STATE["wallet"], ","),
                        "<p><a href='%s'>Back to %s</a></p>" % (e(back), e(site)) if back else "", go), "Tokens bought")
    chosen = q.get("pack") if q.get("pack") in [p["code"] for p in PACKS] else PACKS[0]["code"]
    packs = "".join("<label style='display:block;margin:6px 0'><input type='radio' name='pack' value='%s'%s> %s · $%s %s</label>"
                    % (p["code"], " checked" if p["code"] == chosen else "", e(p["name"]),
                       ("%.2f" % (p["price"]["amount_cents"] / 100.0)).replace(".00", ""), p["price"]["currency"].upper())
                    for p in PACKS)
    keep = "".join("<input type='hidden' name='%s' value='%s'>" % (k, e(q[k])) for k in ("client_id", "return") if q.get(k))
    return page("<div class='center card'><h2 style='margin-top:0;color:#e6e7ea;font-size:20px'>Buy tokens</h2>"
                "<p>On Loft this page takes the payment for the person's organization; then it sends them back to "
                "%s. Here it's pretend: no money.</p><form method='post'>%s%s<p><button>Pay (pretend)</button></p></form>"
                "%s<p class='dim'>Wallet: %s tokens</p></div>" % (
                    e(site), packs, keep,
                    "<p><a href='%s'>Back to %s without buying</a></p>" % (e(back), e(site)) if back else "",
                    format(STATE["wallet"], ",")), "Buy tokens")


def public_models(kind):
    """GET /api/v1/models: no sign-in, as a pricing page needs. Loft's real
    catalogue as of catalogue.json's date (names, families and prices, to
    build and test a pricing page against), then the sandbox's own pretend
    models, the ones it can run. On Loft this list is live."""
    real = []
    if os.path.exists(CATALOGUE):
        with open(CATALOGUE) as f:
            real = json.load(f).get("models") or []
    pretend = [{k: m.get(k) for k in ("model", "name", "family", "description", "types", "price")}
               for m in MODELS]
    out = [m for m in real + pretend if not kind or kind in m["types"]]
    return {"models": out, "count": len(out), "unit": "tokens", "round_to": 5,
            "rounding": "Each run is charged what it used, rounded up to 5 tokens."}


def file_kind(name):
    ext = name.rsplit(".", 1)[-1].lower()
    return next((k for k, exts in KINDS.items() if exts and ext in exts), "file")


def own_files(key):
    """Everything this site made or added, newest first."""
    made = [dict(i, prompt=q["prompt"], model=q["model"], client=q["client"])
            for q in STATE["queue"].values() for i in q["items"]]
    return sorted(made + STATE["uploads"], key=lambda i: i["created_on"], reverse=True)


def add_files(key, job, form, files):
    """POST /jobs/<job>/files: into this site's asset in the Tools library."""
    check_project(key, job, "add files to")
    if not files:
        raise Refused(400, "Bad Request", "No files in the request")
    raw = form.get("inputs", [])
    inputs = [c.strip() for v in raw for c in v.split(",") if c.strip()]
    for c in inputs:
        item_file(key, c)
    folder = os.path.join(DELIVERED, job, re.sub(r"[^A-Za-z0-9._-]+", "_", site_name(key["client"])))
    os.makedirs(folder, exist_ok=True)
    asset = "ASSET-" + hashlib.sha1(site_name(key["client"]).encode()).hexdigest()[:6].upper()
    items = []
    for name, data in files:
        name = os.path.basename(name) or "file"
        path = os.path.join(folder, "%s_%s" % (secrets.token_hex(3), name))
        with open(path, "wb") as out:
            out.write(data)
        item = {"code": "AIT-" + secrets.token_hex(4).upper(), "name": name, "path": path,
                "project": job, "asset": site_name(key["client"]), "asset_code": asset, "library": "Tools",
                "status": "New", "client": key["client"], "inputs": inputs,
                "note": ((form.get("note") or [""])[0]).strip()[:500],
                "created_on": time.strftime("%Y-%m-%d %H:%M:%S")}
        STATE["uploads"].insert(0, item)
        items.append({"code": item["code"], "name": name, "kind": file_kind(name)})
    return {"asset_code": asset, "items": items, "warnings": []}


def list_items(key, job, q):
    """GET /jobs/<job>/items: newest first. app=1: only this site's."""
    check_project(key, job, "see")
    kind = q.get("kind")
    if kind and kind not in ("image", "video", "audio"):
        raise Refused(400, "Bad Request", "kind must be one of: image, video, audio")
    rows = [i for i in own_files(key) if i["project"] == job]
    if q.get("app") in ("1", "true"):
        rows = [i for i in rows if site_name(i["client"]) == site_name(key["client"])]
    if kind:
        rows = [i for i in rows if file_kind(i["name"]) == kind]
    limit = max(1, min(int(q.get("limit") or 50), 200))
    offset = max(0, int(q.get("offset") or 0))
    out = [{"code": i["code"], "name": i["name"], "kind": file_kind(i["name"]), "status": i["status"],
            "asset_code": i.get("asset_code") or "ASSET-" + hashlib.sha1(site_name(i["client"]).encode()).hexdigest()[:6].upper(),
            "created_on": i["created_on"], "created_by": "sandbox-artist",
            "prompt": i.get("prompt"), "model": i.get("model")}
           for i in rows[offset:offset + limit]]
    return {"job_code": job, "items": out, "count": len(out), "offset": offset, "limit": limit}


def models(job, kind):
    if job not in {p["code"] for p in all_projects()}:
        raise Refused(404, "not_found", "Job [%s] not found" % job)
    out = [dict((k, v) for k, v in m.items() if k not in ("tokens", "starts_from", "edits"))
           for m in MODELS if not kind or kind in m["types"]]
    for m in out:
        m["default"] = list(m["types"])
        m.setdefault("inputs", "")
        m.setdefault("slots", [])
    return {"job_code": job, "models": out, "count": len(out)}


def generate(key, job, body):
    check_project(key, job, "generate in")
    model = next((m for m in MODELS if m["model"] == (body.get("model") or "")), None)
    if not body.get("model"):
        raise Refused(400, "Bad Request", "model is required")
    if not model:
        raise Refused(400, "Bad Request", "Unknown model [%s]: see GET /jobs/%s/models" % (body.get("model"), job))
    prompt = (body.get("prompt") or "").strip()
    if model.get("starts_from"):
        start = body.get("start_image_code") or ""
        if not start:
            raise Refused(400, "Bad Request", "%s needs a start frame: set start_image_code to an item code "
                          "(the model's slots: see GET /jobs/%s/models)." % (model["model"], job))
        try:
            item_file(key, start)
        except Refused:
            raise Refused(403, "Forbidden", "Item [%s] isn't one you can use here" % start)
    elif not prompt:
        raise Refused(400, "Bad Request", "prompt is required")
    # As Loft: settings and required inputs are checked against the listing
    # before anything is held, and refused in its terms.
    params = body.get("params") or {}
    if not isinstance(params, dict):
        raise Refused(400, "Bad Request", "params must be an object of the model's settings")
    for k, v in params.items():
        spec = (model.get("params") or {}).get(k)
        if v is None:
            continue
        if not spec:
            raise Refused(400, "Bad Request", "%s has no setting [%s]. Its settings: %s (see GET /jobs/%s/models). "
                          "Files go in the keys its slots name, not in params."
                          % (model["model"], k, ", ".join(sorted(model.get("params") or {})) or "none", job))
        if spec.get("values") and not any(v == x or str(v) == str(x) for x in spec["values"]):
            raise Refused(400, "Bad Request", "%s: %s must be one of: %s (see GET /jobs/%s/models)"
                          % (model["model"], k, ", ".join(json.dumps(x) for x in spec["values"]), job))
    has = {sl["param"] for sl in model.get("slots") or []}
    for k in ("start_image_code", "end_image_code", "reference_image_codes", "input_item_codes"):
        if has and body.get(k) and k not in has:
            raise Refused(400, "Bad Request", "%s takes no %s (its slots: %s; see GET /jobs/%s/models)."
                          % (model["model"], k, ", ".join(sorted(has)) or "none", job))
    inputs = list(body.get("input_item_codes") or [])
    if model.get("edits") and not inputs:
        raise Refused(400, "Bad Request", "%s needs at least one reference image: set input_item_codes to a "
                      "list of item codes (the model's slots: see GET /jobs/%s/models)." % (model["model"], job))
    for c in inputs:
        try:
            item_file(key, c)
        except Refused:
            raise Refused(403, "Forbidden", "Item [%s] isn't one you can use here" % c)
    if body.get("end_image_code"):
        try:
            item_file(key, body["end_image_code"])
        except Refused:
            raise Refused(403, "Forbidden", "Item [%s] isn't one you can use here" % body["end_image_code"])
    made_from = inputs + [c for c in (body.get("start_image_code"), body.get("end_image_code")) if c]
    p = body.get("params") or {}
    tokens = model["tokens"] * (2 if str(p.get("duration")) == "10" else 1) * (2 if p.get("resolution") == "1080p" else 1)
    tokens = -(-tokens // 5) * 5            # as Loft: a run is rounded up to 5 tokens
    fee = -(-tokens * fee_percent(key["client"]) // 100)
    if tokens + fee > available():
        raise Refused(400, "Bad Request", "Not enough tokens (this needs %d, you have %d). Add tokens to continue."
                      % (tokens + fee, max(0, int(available()))))
    code = "AIQE-" + secrets.token_hex(4).upper()
    hold = "HOLD-" + secrets.token_hex(4).upper()
    STATE["holds"][hold] = {"hold": hold, "client": key["client"], "project": job, "amount": tokens + fee,
                            "captured": 0, "status": "open", "at": time.strftime("%H:%M:%S"), "generation": True,
                            "description": "%s · %s%s" % (model["name"], prompt[:60],
                                                          " (+%d fee)" % fee if fee else ""), "reference": code}
    kind = "video" if any(t.endswith("_to_video") for t in model["types"]) else "image"
    STATE["queue"][code] = {"code": code, "client": key["client"], "project": job, "model": model["model"],
                            "prompt": prompt, "hold": hold, "status": "pending", "items": [], "kind": kind,
                            "inputs": made_from,
                            "ready_at": time.time() + (6 if kind == "video" else 3)}
    return {"asset_code": "ASSET-" + hashlib.sha1(site_name(key["client"]).encode()).hexdigest()[:6].upper(),
            "queue_code": code, "status": "pending", "model": model["model"]}


def queue_status(key, code):
    q = STATE["queue"].get(code)
    if not q or q["client"] != key["client"]:
        raise Refused(404, "not_found", "Queue [%s] not found" % code)
    hold = STATE["holds"][q["hold"]]
    if q["status"] == "pending" and time.time() > q["ready_at"] - 2:
        q["status"] = "running"
    if q["status"] in ("pending", "running") and time.time() >= q["ready_at"]:
        if "fail" in q["prompt"].lower():
            q["status"], q["error"] = "error", "The model couldn't make this. Its tokens were returned."
            hold["status"] = "released"
            log("generate", "%s: generation failed on purpose (%s), tokens returned" % (q["client"], code), ok=False)
        else:
            result = RESULTS[q["kind"]]
            item = {"code": "AIT-" + secrets.token_hex(4).upper(), "name": "%s_%s" % (code.lower(), result),
                    "path": os.path.join(SAMPLES, result), "project": q["project"], "version": 1,
                    "asset": q["client"], "library": "Tools", "status": "New",
                    "asset_code": "ASSET-" + hashlib.sha1(q["client"].encode()).hexdigest()[:6].upper(),
                    "created_on": time.strftime("%Y-%m-%d %H:%M:%S")}
            q["status"], q["items"] = "complete", [item]
            hold["status"], hold["captured"] = "captured", hold["amount"]
            STATE["wallet"] -= hold["amount"]
            STATE["deliveries"].insert(0, {"at": time.strftime("%H:%M:%S"), "client": q["client"],
                                           "project": q["project"], "files": [item], "inputs": q.get("inputs", []),
                                           "note": "Generated: %s" % q["prompt"][:80],
                                           "asset_code": "ASSET-" + hashlib.sha1(q["client"].encode()).hexdigest()[:6].upper()})
            log("generate", "%s: %s finished, charged %d" % (q["client"], code, hold["amount"]))
    return {"queue_code": code, "status": q["status"], "error": q.get("error"), "model": q["model"],
            "items": [{"code": i["code"], "name": i["name"]} for i in q["items"]]}


def item_file(key, code):
    for q in STATE["queue"].values():
        for i in q["items"]:
            if i["code"] == code and site_name(q["client"]) == site_name(key["client"]):
                return i
    for i in STATE["uploads"]:
        if i["code"] == code and site_name(i["client"]) == site_name(key["client"]):
            return i
    raise Refused(404, "not_found", "Item [%s] not found" % code)


# ── Sign in with Loft ───────────────────────────────────────────────────────

def new_key(client, redirect_uri, website=False):
    access, refresh = "loft_sk_sandbox_" + secrets.token_urlsafe(24), secrets.token_urlsafe(32)
    key = {"client": client, "redirect_uri": redirect_uri, "expires": time.time() + 2592000, "website": website}
    STATE["keys"][access] = key
    STATE["refresh"][refresh] = {"client": client, "redirect_uri": redirect_uri, "access": access,
                                 "website": website}
    return access, refresh


def token_response(handler, access, refresh):
    key = STATE["keys"][access]
    client = key["client"]
    out = {"access_token": access, "refresh_token": refresh, "token_type": "Bearer",
           "expires_in": 2592000, "scope": "loft", "api_base": handler.base() + API,
           "organization": ORG}
    if key.get("website"):
        out.update({"fee_percent": fee_percent(client), "buy_tokens_url": handler.base() + "/buy",
                    "can_charge": client not in STATE["clients"]})
    return out


def oauth_token(handler, form):
    grant = form.get("grant_type")
    client = form.get("client_id") or ""
    if grant == "authorization_code":
        c = STATE["codes"].pop(form.get("code") or "", None)
        if not c or c["client"] != client or c["redirect_uri"] != form.get("redirect_uri"):
            return 400, {"error": "invalid_grant", "error_description": "That sign-in code isn't valid (or was used)."}
        if time.time() - c["at"] > 600:
            return 400, {"error": "invalid_grant", "error_description": "That sign-in code has expired."}
        verifier = form.get("code_verifier") or ""
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        if challenge != c["challenge"]:
            return 400, {"error": "invalid_grant", "error_description": "code_verifier doesn't match the code_challenge."}
        access, refresh = new_key(client, c["redirect_uri"], c.get("website", False))
        log("sign-in", "%s signed in (Sandbox Artist)" % client)
        return 200, token_response(handler, access, refresh)
    if grant == "refresh_token":
        r = STATE["refresh"].pop(form.get("refresh_token") or "", None)
        if not r or r["client"] != client:
            return 400, {"error": "invalid_grant", "error_description": "That sign-in has ended. Sign in again."}
        STATE["keys"].pop(r["access"], None)
        access, refresh = new_key(client, r["redirect_uri"], r.get("website", False))
        log("refresh", "%s refreshed its key" % client)
        return 200, token_response(handler, access, refresh)
    return 400, {"error": "unsupported_grant_type", "error_description": "grant_type must be authorization_code or refresh_token"}


# ── pages ───────────────────────────────────────────────────────────────────

STYLE = """
*{box-sizing:border-box} body{margin:0;font:14px/1.5 Inter,system-ui,sans-serif;background:#0e1013;color:#e6e7ea}
a{color:#7fdcf0} header{display:flex;gap:14px;align-items:center;padding:12px 24px;border-bottom:1px solid #22252b}
.logo{font-weight:800;letter-spacing:.18em} .tag{background:#2a2410;color:#f4c95d;border-radius:6px;padding:2px 8px;font-size:12px}
main{padding:22px 24px;max-width:1300px;margin:0 auto} h2{font-size:15px;margin:22px 0 8px;color:#a9adb6;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.card{background:#15181d;border:1px solid #22252b;border-radius:12px;padding:14px}
.big{font-size:26px;font-weight:700} .dim{color:#8b909a} table{width:100%;border-collapse:collapse}
td,th{text-align:left;padding:6px 8px;border-bottom:1px solid #1e2126;vertical-align:top} th{color:#8b909a;font-weight:500}
.no{color:#ff8a80} .ok{color:#7fe0b0} input[type=number]{width:100px} input,select,button{font:inherit}
input,select{background:#0e1013;color:#e6e7ea;border:1px solid #2b2f37;border-radius:7px;padding:5px 8px}
button,.btn{background:#7fdcf0;color:#071014;border:0;border-radius:8px;padding:8px 14px;font-weight:600;cursor:pointer;text-decoration:none;display:inline-block}
button.quiet{background:#23272e;color:#e6e7ea} .center{max-width:520px;margin:70px auto}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.thumbs label{display:block;background:#15181d;border:1px solid #22252b;border-radius:10px;padding:8px;cursor:pointer}
.thumbs img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:6px;background:#0b0c0f}
code{background:#1b1e24;padding:1px 5px;border-radius:5px}
.note{color:#8b909a;margin:-4px 0 8px;max-width:900px} .note b{color:#c9ccd2}
.intro{border-color:#3a3214;background:#17150d;margin-bottom:14px} .intro p{margin:6px 0;max-width:980px}
.intro h1{font-size:18px;margin:0 0 4px} .next{margin:0 0 14px;padding:10px 14px;border-radius:10px;background:#0f1d21;border:1px solid #1d3a41}
"""


def page(body, title="Loft sandbox"):
    return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body>"
            "<header><span class='logo'>LOFT</span><span class='tag'>SANDBOX</span>"
            "<span class='dim'>%s · a pretend Loft for building your tool. Nothing here is real money.</span>"
            "<a style='margin-left:auto' href='/'>Sandbox page</a></header><main>%s</main></body></html>"
            % (html.escape(title), STYLE, html.escape(ORG["name"]), body))


def thumb(t):
    if kind_ok("image", t["name"]) or t["name"].lower().endswith(".svg"):
        return "<img src='/file/%s'>" % urllib.parse.quote(t["code"])
    return "<div style='aspect-ratio:16/9;display:flex;align-items:center;justify-content:center' class='dim'>%s</div>" \
        % html.escape(t["name"].rsplit(".", 1)[-1].upper())


def dashboard(handler):
    e = html.escape
    clients = sorted({k["client"] for k in STATE["keys"].values()})
    used = {c: month_used(c) for c in clients}
    intro = ("<div class='card intro'><h1>This is a pretend Loft, running on your computer</h1>"
             "<p>Build and test your tool or website against it before it is registered. <b>It is not your "
             "Loft account.</b> The studio (<b>%s</b>), its wallet, projects and files are made up, the tokens "
             "are pretend, and everything resets when you restart the sandbox.</p>"
             "<p>You play both sides here: the <b>artist</b> using your tool (its Sign in with Loft and "
             "Pick from Loft screens open on this sandbox), and the <b>studio owner</b> who pays for it "
             "(the settings below). This page shows what Loft sees: every call, reservation, charge "
             "and delivered file.</p>"
             "<p class='dim'>When it works here, set <code>LOFT_URL=https://app.loftapps.com</code> and the "
             "client ID from Loft › Developers. The same things then live in real Loft: runs in "
             "<b>Developers</b>, results in the project's <b>Tools</b> library, the limits under "
             "<b>Outside Tools</b>, paid from your organization's own tokens.</p></div>") % e(ORG["name"])
    if not clients and not STATE["log"]:
        step = ("<b>Next:</b> start your tool with <code>LOFT_URL=%s</code> (any <code>LOFT_CLIENT_ID</code>) "
                "and click its <b>Sign in with Loft</b>. Its calls appear below as they happen.") % e(handler.base())
    elif not STATE["holds"]:
        step = ("<b>Signed in:</b> %s. <b>Next:</b> run a paid action in your tool; it shows under "
                "<b>Runs</b>.") % e(", ".join(clients) or "a website")
    else:
        step = ("<b>Working.</b> Now try the studio owner's side: lower the monthly limit or the wallet, "
                "pause the tool, or expire its keys, and check your tool handles each.")
    intro += "<div class='next'>%s</div>" % step
    tiles = ("<div class='grid'>"
             "<div class='card'><div class='dim'>%s's wallet (pretend tokens)</div><div class='big'>%s</div>"
             "<div class='dim'>%s available; the rest is reserved by runs in progress. Your tool's runs "
             "are paid from it.</div></div>"
             "<div class='card'><div class='dim'>Monthly limit for each tool</div><div class='big'>%s</div>"
             "<div class='dim'>The most one tool may charge the studio a month. %s</div></div>"
             "<div class='card'><div class='dim'>Point your tool here</div><div><code>LOFT_URL=%s</code></div>"
             "<div><code>LOFT_CLIENT_ID=</code> anything (it names your tool here)</div><div class='dim'>%s</div></div></div>") % (
        e(ORG["name"]),
        format(STATE["wallet"], ","), format(available(), ","), format(STATE["month_limit"], ","),
        e(", ".join("%s used %s" % (c, format(u, ",")) for c, u in used.items()) or "No tool signed in yet"),
        e(handler.base()), "Auto-approving sign-ins and picks (--auto)" if AUTO else
        "Sign-ins and picks ask you, like Loft does")

    def checked(on):
        return " checked" if on else ""
    settings = ("<h2>Play the studio owner</h2>"
                "<p class='note'>What a studio's owner decides about your tool, in Loft › Outside Tools. "
                "Change them to see how your tool handles Loft saying no: an empty <b>wallet</b>, a low "
                "<b>monthly limit</b> or <b>most per run</b>, <b>paused</b>, or a project unticked. "
                "<b>Expire keys</b> checks your tool refreshes; <b>Sign everyone out</b> checks it asks "
                "the person to sign in again.</p>"
                "<form class='card' method='post' action='/settings' style='display:flex;gap:16px;flex-wrap:wrap;align-items:end'>"
                "<input type='hidden' name='whole' value='1'>"
                "<label>Wallet<br><input type='number' name='wallet' value='%d'></label>"
                "<label>Monthly limit<br><input type='number' name='month_limit' value='%d'></label>"
                "<label>Most per run (0 = no cap)<br><input type='number' name='run_limit' value='%d'></label>"
                "<label>Website fee %%<br><input type='number' name='fee_percent' value='%d'></label>"
                "<label><input type='checkbox' name='paused'%s> Paused for this person</label>"
                "%s<button>Save</button>"
                "<button class='quiet' formaction='/expire'>Expire keys now (test refresh)</button>"
                "<button class='quiet' formaction='/sign-out-all'>Sign everyone out (as signing out of Loft does)</button>"
                "<button class='quiet' formaction='/reset'>Reset everything</button></form>") % (
        STATE["wallet"], STATE["month_limit"], STATE["run_limit"], STATE["fee_percent"], checked(STATE["paused"]),
        "".join("<label><input type='checkbox' name='project' value='%s'%s> %s</label>"
                % (e(p["code"]), checked(p["code"] in STATE["projects"]), e(p["name"])) for p in all_projects()))

    holds = sorted(STATE["holds"].values(), key=lambda h: h["at"], reverse=True)
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>" % (
        e(h["at"]), e(h["hold"]), e(h["client"]), e(h["description"]), h["amount"],
        {"open": "reserved", "captured": "<span class='ok'>charged %d</span>" % h["captured"],
         "released": "<span class='dim'>released</span>"}[h["status"]], e(h["project"])) for h in holds[:50])
    runs = "<h2>Runs</h2><p class='note'>Each paid action: what your tool reserved before working, " \
           "then <b>charged</b> (it finished) or <b>released</b> (it failed, so it cost nothing). " \
           "In Loft: Developers, and the studio's bill.</p><div class='card'><table><tr><th>At</th><th>Hold</th><th>Tool</th><th>Description</th>" \
           "<th>Reserved</th><th>Result</th><th>Project</th></tr>%s</table></div>" % (
               rows or "<tr><td colspan=7 class='dim'>No runs yet.</td></tr>")

    names = {p["code"]: p["name"] for p in all_projects()}
    deliveries = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            e(d["at"]), e(d["client"]), e(names.get(d["project"], d["project"])),
            ", ".join("<a href='/file/%s'>%s</a> v%d" % (e(f["code"]), e(f["name"]), f["version"]) for f in d["files"]),
            e(", ".join((take(c) or {}).get("name", c) for c in d["inputs"])) or "<span class='dim'>nothing picked</span>",
            e(d["note"])) for d in STATE["deliveries"][:50])
    delivered = ("<h2>Delivered into the projects</h2><p class='note'>The result files your tool sent back. "
                 "<b>Made from</b> lists the files picked from Loft, which is how Loft keeps the lineage. "
                 "In Loft: the project's Tools library.</p><div class='card'><table><tr><th>At</th><th>Tool</th>"
                 "<th>Project</th><th>Files</th><th>Made from</th><th>Note</th></tr>%s</table></div>") % (
        deliveries or "<tr><td colspan=6 class='dim'>Nothing delivered yet.</td></tr>")

    events = "".join("<tr><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>" % (
        e(x["at"]), e(x["kind"]), "" if x["ok"] else "no", e(x["text"])) for x in STATE["log"][:60])
    calls = "<h2>Every call, newest first</h2><p class='note'>Everything your tool or website asked " \
            "Loft, and the answer. Refusals are in red.</p><div class='card'><table>%s</table></div>" % (
        events or "<tr><td class='dim'>No calls yet. Point your tool here and sign in.</td></tr>")

    takes = "".join("<label>%s<div>%s</div><div class='dim'>%s</div></label>" % (
        thumb(t), e(t["name"]), e(t["code"])) for t in published() if t["project"] == PROJECTS[0]["code"])
    samples = ("<h2>Files in the studio's projects</h2><p class='note'>What <b>Pick from Loft</b> offers "
               "the artist. Add your own files to <code>sandbox/samples</code>.</p>"
               "<div class='thumbs'>%s</div>") % takes
    return page(intro + tiles + settings + runs + delivered + calls + samples)


def authorize_page(q):
    e = html.escape
    client = q.get("client_id", "")
    if is_website_client(client, q.get("scope") == "website"):
        name = (STATE["clients"].get(client) or {}).get("name") or client
        fee = fee_percent(client)
        fee_line = ("<p><b>%s adds a %s%% fee</b> to each generation: something that costs 10 tokens costs %d.</p>"
                    % (e(name), fee, 10 + -(-10 * fee // 100))) if fee else ""
        return page("""<div class='center card'>
<h2 style='margin-top:0;color:#e6e7ea;font-size:20px'>Connect %s to Loft</h2>
<p>%s will be able to work in Loft as <b>Sandbox Artist</b> at <b>%s</b>:</p>
<ul class='dim'><li>see your projects and their files</li>
<li>generate images and video with your organization's tokens</li></ul>%s
<form method='post' action='/oauth/authorize'>%s
<button name='decision' value='allow'>Allow</button> <button class='quiet' name='decision' value='deny'>Cancel</button>
</form></div>""" % (e(name), e(name), e(ORG["name"]), fee_line,
                    "".join("<input type='hidden' name='%s' value='%s'>" % (e(k), e(v)) for k, v in q.items())),
                    "Sign in with Loft")
    return page("""<div class='center card'>
<h2 style='margin-top:0;color:#e6e7ea;font-size:20px'>Sign in with Loft</h2>
<p><b>%s</b> wants to sign you in as <b>Sandbox Artist</b> at <b>%s</b>.</p>
<p class='dim'>It may reserve and charge tokens (up to the studio's monthly limit of %s), read files you pick for it,
and deliver files into your projects. Nothing else.</p>
<form method='post' action='/oauth/authorize'>%s
<button name='decision' value='allow'>Allow</button> <button class='quiet' name='decision' value='deny'>Cancel</button>
</form></div>""" % (e(q.get("client_id", "")), e(ORG["name"]), format(STATE["month_limit"], ","),
                    "".join("<input type='hidden' name='%s' value='%s'>" % (e(k), e(v)) for k, v in q.items())),
                "Sign in with Loft")


def pick_page(p):
    e = html.escape
    takes = [t for t in published() if t["project"] == p["project"] and kind_ok(p["kind"], t["name"])]
    kind = "radio" if not p["multiple"] else "checkbox"
    cards = "".join("<label><input type='%s' name='item' value='%s'%s> %s<div>%s</div><div class='dim'>%s › v%s</div></label>" % (
        kind, e(t["code"]), " checked" if i == 0 and kind == "radio" else "", thumb(t), e(t["name"]),
        e(t["library"]), t["version"]) for i, t in enumerate(takes)) or "<p class='dim'>Nothing published of that kind.</p>"
    name = next(x["name"] for x in all_projects() if x["code"] == p["project"])
    return page("""<h2 style='font-size:20px;color:#e6e7ea'>Pick for %s</h2>
<p class='dim'>From <b>%s</b>'s published takes. %s gets only what you send, for a day.</p>
<form method='post'><div class='thumbs'>%s</div><p><button name='decision' value='send'>Send to %s</button>
<button class='quiet' name='decision' value='cancel'>Cancel</button></p></form>""" % (
        e(p["client"]), e(name), e(p["client"]), cards, e(p["client"])), "Pick from Loft")


def with_query(url, params):
    parts = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qsl(parts.query) + list(params.items())
    return urllib.parse.urlunparse(parts._replace(query=urllib.parse.urlencode(query)))


# ── HTTP ────────────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    server_version = "LoftSandbox/1"

    def log_message(self, fmt, *args):
        pass

    def base(self):
        return "http://%s" % (self.headers.get("Host") or "localhost:%d" % self.server.server_port)

    def send(self, status, body, ctype="application/json"):
        data = json.dumps(body).encode() if ctype == "application/json" else (
            body.encode() if isinstance(body, str) else body)
        self.send_response(status)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if ctype == "text/html":       # as Loft: its pages are never shown inside another site
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.cors()
        self.end_headers()
        self.wfile.write(data)

    def cors(self):
        """As Loft: any web page may call the API and the token endpoints with
        a key it holds; never with cookies."""
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS")

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def html(self, body, status=200):
        self.send(status, body, "text/html")

    def redirect(self, url):
        self.send_response(302)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def form(self, raw):
        return {k: v[-1] for k, v in urllib.parse.parse_qs(raw.decode(), keep_blank_values=True).items()}

    def json_body(self, raw):
        try:
            body = json.loads(raw or b"{}")
            return body if isinstance(body, dict) else {}
        except ValueError:
            return {}

    def multipart(self, raw):
        """({field: [values]}, [(filename, bytes)]) from a multipart body."""
        ctype = self.headers.get("Content-Type") or ""
        if "multipart/form-data" not in ctype:
            return {}, []
        msg = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + ctype.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + raw)
        fields, files = {}, []
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            if filename is not None and name == "files":
                files.append((filename, part.get_payload(decode=True) or b""))
            elif name:
                # As UTF-8 whatever the part says: browsers and HTTP libraries
                # send form text in UTF-8, often without a charset.
                fields.setdefault(name, []).append((part.get_payload(decode=True) or b"").decode("utf-8", "replace"))
        return fields, files

    def key(self):
        auth = self.headers.get("Authorization") or ""
        k = STATE["keys"].get(auth[7:] if auth.startswith("Bearer ") else "")
        if not k or k["expires"] < time.time():
            raise Refused(401, "unauthorized", "Sign in with Loft again.")
        return k

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def route(self, method):
        url = urllib.parse.urlparse(self.path)
        path = url.path
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(url.query).items()}
        raw = self.read_body() if method == "POST" else b""
        with LOCK:
            try:
                if path.startswith(API + "/"):
                    return self.api(method, path[len(API):] + ("?" + url.query if url.query else ""), raw)
                return self.web(method, path, q, raw)
            except Refused as e:
                log("refused", "%s %s → %s %s" % (method, path, e.status, e.error), ok=False)
                return self.send(e.status, e.body())
            except Exception as e:      # a sandbox bug: say so plainly
                log("error", "%s %s → %s" % (method, path, e), ok=False)
                return self.send(500, {"error": "sandbox_error", "message": "The sandbox hit a bug: %s" % e})

    def api(self, method, sub, raw):
        key = self.key()
        name = key["client"]
        url = urllib.parse.urlparse(sub)
        sub, q = url.path, {k: v[-1] for k, v in urllib.parse.parse_qs(url.query).items()}
        if method == "GET" and sub == "/context":
            return self.send(200, {"user": {"login": "sandbox-artist", "display_name": "Sandbox Artist",
                                            "email": "artist@sandbox.example"}, "site": ORG["code"], "project": "loft"})
        if method == "GET" and sub == "/wallet":
            spent = sum(h["captured"] for h in STATE["holds"].values() if h["status"] == "captured")
            return self.send(200, {"balance_tokens": int(available()), "spent_tokens": int(spent),
                                   "billing_mode": "credits"})
        if method == "GET" and sub in ("/jobs", "/projects"):
            return self.send(200, jobs())
        if method == "POST" and sub in ("/jobs", "/projects"):
            out = create_project(self.json_body(raw))
            log("project", "%s started project %s (%s)" % (name, out["name"], out["code"]))
            return self.send(201, out)
        m = re.match(r"^/(?:jobs|projects)/([^/]+)/items$", sub)
        if method == "GET" and m:
            return self.send(200, list_items(key, m.group(1), q))
        m = re.match(r"^/(?:jobs|projects)/([^/]+)/files$", sub)
        if method == "POST" and m:
            fields, files = self.multipart(raw)
            out = add_files(key, m.group(1), fields, files)
            log("files", "%s added %s to %s" % (name, ", ".join(i["name"] for i in out["items"]), m.group(1)))
            return self.send(201, out)
        m = re.match(r"^/(?:jobs|projects)/([^/]+)/models$", sub)
        if method == "GET" and m:
            return self.send(200, models(m.group(1), q.get("type")))
        m = re.match(r"^/(?:jobs|projects)/([^/]+)/generate$", sub)
        if method == "POST" and m:
            out = generate(key, m.group(1), self.json_body(raw))
            log("generate", "%s started %s on %s (%s)" % (name, out["model"], m.group(1), out["queue_code"]))
            return self.send(200, out)
        m = re.match(r"^/queue/([^/]+)$", sub)
        if method == "GET" and m:
            return self.send(200, queue_status(key, m.group(1)))
        m = re.match(r"^/items/([^/]+)/file$", sub)
        if method == "GET" and m:
            i = item_file(key, m.group(1))
            with open(i["path"], "rb") as f:
                return self.send(200, f.read(), mimetypes.guess_type(i["name"])[0] or "application/octet-stream")
        if sub.startswith("/tokens") and key.get("website") and key["client"] in STATE["clients"]:
            # As on Loft: a site that registered itself can generate, not charge.
            raise Refused(403, "not_registered",
                          "To charge tokens, this site must be registered in Loft: Developers, "
                          "Register an app, A website where people generate. Then pass its "
                          "client ID to Loft.init and sign in again.")
        m = re.match(r"^/tokens/holds/([^/]+)/(charge|release|files)$", sub)
        if method == "GET" and sub == "/tokens":
            return self.send(200, status(key))
        if method == "POST" and sub == "/tokens/holds":
            out = reserve(key, self.json_body(raw))
            log("reserve", "%s reserved %d on %s (%s)" % (name, out["tokens"], out["project"], out["hold"]))
            return self.send(200, out)
        if method == "POST" and m and m.group(2) == "charge":
            out = charge(key, m.group(1), self.json_body(raw))
            log("charge", "%s charged %d, returned %d (%s)" % (name, out["charged"], out["returned"], m.group(1)))
            return self.send(200, out)
        if method == "POST" and m and m.group(2) == "release":
            out = release(key, m.group(1), self.json_body(raw))
            log("release", "%s released %d (%s)" % (name, out["returned"], m.group(1)))
            return self.send(200, out)
        if method == "POST" and m and m.group(2) == "files":
            fields, files = self.multipart(raw)
            out = deliver(key, m.group(1), fields, files)
            log("deliver", "%s delivered %s" % (name, ", ".join(i["name"] for i in out["items"])))
            return self.send(200, out)
        if method == "POST" and sub == "/tokens/picks":
            out = start_pick(key, self.json_body(raw))
            out["url"] = self.base() + APP + "/tools/pick/" + out["pick"]
            log("pick", "%s asked for a pick (%s)" % (name, out["kind"] or "any file"))
            return self.send(200, out)
        m = re.match(r"^/tokens/picks/([^/]+)$", sub)
        if method == "GET" and m:
            return self.send(200, pick_files(key, m.group(1)))
        m = re.match(r"^/tokens/files/([^/]+)$", sub)
        if method == "GET" and m:
            t = readable(key, m.group(1))
            log("download", "%s downloaded %s" % (name, t["name"]))
            with open(t["path"], "rb") as f:
                return self.send(200, f.read(), mimetypes.guess_type(t["name"])[0] or "application/octet-stream")
        raise Refused(404, "not_found", "No such endpoint in the sandbox: %s %s" % (method, sub))

    def web(self, method, path, q, raw):
        if path == "/" and method == "GET":
            return self.html(dashboard(self))
        if path == "/api/v1/models" and method == "GET":
            return self.send(200, public_models(q.get("type")))
        if path == "/.well-known/oauth-authorization-server":
            b = self.base()
            return self.send(200, {"issuer": b, "authorization_endpoint": b + "/oauth/authorize",
                                   "token_endpoint": b + "/oauth/token", "response_types_supported": ["code"],
                                   "grant_types_supported": ["authorization_code", "refresh_token"],
                                   "code_challenge_methods_supported": ["S256"],
                                   "token_endpoint_auth_methods_supported": ["none"]})
        if path == "/oauth/authorize":
            if method == "POST":
                q = self.form(raw)
            problem = self.check_authorize(q)
            if problem:
                return self.html(page("<div class='center card'><b>Can't sign in.</b> %s</div>" % html.escape(problem)), 400)
            if method == "GET" and not AUTO:
                return self.html(authorize_page(q))
            if method == "POST" and q.get("decision") != "allow":
                log("sign-in", "%s: sign-in cancelled" % q["client_id"], ok=False)
                return self.redirect(with_query(q["redirect_uri"], {"error": "access_denied", "state": q.get("state", "")}))
            code = secrets.token_urlsafe(24)
            STATE["codes"][code] = {"client": q["client_id"], "redirect_uri": q["redirect_uri"],
                                    "challenge": q["code_challenge"], "at": time.time(),
                                    "website": is_website_client(q["client_id"], q.get("scope") == "website")}
            return self.redirect(with_query(q["redirect_uri"], {"code": code, "state": q.get("state", "")}))
        if path == "/api/v1/packs" and method == "GET":
            return self.send(200, {"packs": PACKS, "count": len(PACKS), "unit": "tokens"})
        if path == "/buy":           # loft.buy(pack): Loft's page to buy tokens, then back to the site
            if method == "POST":
                q = self.form(raw)
                pack = next((p for p in PACKS if p["code"] == q.get("pack")), None)
                if pack:
                    STATE["wallet"] += pack["tokens"]
                    log("settings", "%s bought (pretend purchase)" % pack["name"])
                    return self.html(buy_page(q, bought=pack))
            return self.html(buy_page(q))
        if path == "/oauth/register" and method == "POST":
            body = self.json_body(raw)
            uris = body.get("redirect_uris") or []
            if not isinstance(uris, list) or not uris or not all(
                    isinstance(u, str) and u.startswith(("http://", "https://")) for u in uris):
                return self.send(400, {"error": "invalid_redirect_uri", "error_description": "redirect_uris must list 1-10 URIs"})
            website = "website" in str(body.get("scope") or "").split()
            if website and not body.get("client_name"):
                return self.send(400, {"error": "invalid_client_metadata",
                                       "error_description": "A website must give its name (client_name): people see it when they allow it"})
            name = str(body.get("client_name") or "AI assistant")[:80]
            client_id = "site-%s-%s" % (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30], secrets.token_hex(3))
            STATE["clients"][client_id] = {"name": name, "redirect_uris": uris, "website": website}
            log("register", "%s registered itself (%s)" % (name, "website" if website else "assistant"))
            return self.send(201, {"client_id": client_id, "client_name": name, "redirect_uris": uris,
                                   "token_endpoint_auth_method": "none", "scope": "website" if website else "loft"})
        if path == "/oauth/revoke" and method == "POST":
            token = self.form(raw).get("token") or ""
            r = STATE["refresh"].pop(token, None)
            if r:
                STATE["keys"].pop(r["access"], None)
                log("sign-out", "%s signed out" % r["client"])
            STATE["keys"].pop(token, None)
            return self.send(200, {})
        if path == "/oauth/token" and method == "POST":
            status_code, body = oauth_token(self, self.form(raw))
            if status_code != 200:
                log("sign-in", "token: %s" % body["error_description"], ok=False)
            return self.send(status_code, body)
        m = re.match(r"^%s/tools/pick/([^/]+)$" % re.escape(APP), path)
        if m:
            p = STATE["picks"].get(m.group(1))
            if not p or p["status"] != "open":
                return self.html(page("<div class='center card'>That pick is closed or doesn't exist.</div>"), 404)
            if method == "GET" and not AUTO:
                return self.html(pick_page(p))
            if method == "POST" and self.form(raw).get("decision") != "send":
                p["status"] = "cancelled"
                log("pick", "%s: pick cancelled" % p["client"], ok=False)
                return self.redirect(with_query(p["return_to"], {"pick": p["pick"], "state": p["state"], "error": "cancelled"}))
            if method == "POST":
                chosen = urllib.parse.parse_qs(raw.decode()).get("item", [])
            else:               # --auto: the first take of the kind asked for
                chosen = [t["code"] for t in published() if t["project"] == p["project"]
                          and kind_ok(p["kind"], t["name"])][:2 if p["multiple"] else 1]
            valid = {t["code"] for t in published() if t["project"] == p["project"] and kind_ok(p["kind"], t["name"])}
            p["items"] = [c for c in chosen if c in valid][:None if p["multiple"] else 1]
            p["status"], p["picked_at"] = "picked", time.time()
            log("pick", "%s was sent %s" % (p["client"], ", ".join(take(c)["name"] for c in p["items"]) or "nothing"))
            return self.redirect(with_query(p["return_to"], {"pick": p["pick"], "state": p["state"]}))
        m = re.match(r"^%s/([^/]+)/asset/([^/]+)$" % re.escape(APP), path)
        if m:       # where a tool links the person to its result
            ds = [d for d in STATE["deliveries"] if d["project"] == m.group(1) and d["asset_code"] == m.group(2)]
            rows = "".join("<div class='card' style='margin-bottom:10px'><div class='dim'>%s · %s</div>%s"
                           "<div>Made from: %s</div><div class='thumbs' style='margin-top:8px'>%s</div></div>" % (
                               html.escape(d["at"]), html.escape(d["note"]), "",
                               html.escape(", ".join((take(c) or {}).get("name", c) for c in d["inputs"]) or "nothing picked"),
                               "".join("<label>%s<div>%s v%d</div></label>" % (thumb(f), html.escape(f["name"]), f["version"])
                                       for f in d["files"])) for d in ds)
            return self.html(page("<h2 style='font-size:20px;color:#e6e7ea'>Tools › %s</h2>%s" % (
                html.escape(ds[0]["client"] if ds else m.group(2)), rows or "<p class='dim'>Nothing delivered here yet.</p>")))
        m = re.match(r"^/file/([^/]+)$", path)
        if m:
            f = take(m.group(1)) or next((f for d in STATE["deliveries"] for f in d["files"] if f["code"] == m.group(1)), None)
            if not f or not os.path.isfile(f["path"]):
                return self.html(page("No such file."), 404)
            with open(f["path"], "rb") as fh:
                return self.send(200, fh.read(), mimetypes.guess_type(f["name"])[0] or "application/octet-stream")
        if method == "POST" and path == "/settings":
            # The page's form sends everything; a script may send only what it
            # changes (wallet=1), and the rest stays as it is.
            form = urllib.parse.parse_qs(raw.decode())
            whole = "whole" in form
            num = lambda k: max(0, int(float((form.get(k) or ["0"])[0] or 0)))
            for k in ("wallet", "month_limit", "run_limit", "fee_percent"):
                if whole or k in form:
                    STATE[k] = num(k)
            STATE["fee_percent"] = min(100, STATE["fee_percent"])
            if whole or "paused" in form:
                STATE["paused"] = "paused" in form and (form["paused"][0] or "on") not in ("0", "false", "off")
            if whole or "project" in form:
                STATE["projects"] = [p for p in form.get("project", []) if p in {x["code"] for x in all_projects()}]
            log("settings", "wallet %d, monthly limit %d, run cap %d%s" % (
                STATE["wallet"], STATE["month_limit"], STATE["run_limit"], ", paused" if STATE["paused"] else ""))
            return self.redirect("/")
        if method == "POST" and path == "/expire":
            for k in STATE["keys"].values():
                k["expires"] = 0
            log("settings", "every key expired: the next call gets a 401 and should refresh")
            return self.redirect("/")
        if method == "POST" and path == "/sign-out-all":
            STATE["keys"].clear()
            STATE["refresh"].clear()
            log("settings", "everyone signed out")
            return self.redirect("/")
        if method == "POST" and path == "/reset":
            STATE.clear()
            STATE.update(fresh_state())
            shutil.rmtree(DELIVERED, ignore_errors=True)
            return self.redirect("/")
        return self.html(page("Nothing here."), 404)

    def check_authorize(self, q):
        if q.get("response_type") != "code":
            return "response_type must be code."
        if not q.get("client_id"):
            return "client_id is missing. Set LOFT_CLIENT_ID (in the sandbox, anything works)."
        uri = q.get("redirect_uri") or ""
        if not uri.startswith(("http://", "https://")):
            return "redirect_uri must be your tool's callback address, e.g. http://localhost:9120/loft/callback."
        if q.get("code_challenge_method") != "S256" or not q.get("code_challenge"):
            return "Loft needs PKCE: code_challenge with code_challenge_method=S256."
        return ""


def main():
    global AUTO, DELIVERED
    parser = argparse.ArgumentParser(description="A pretend Loft for building tools that take Loft tokens.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 9100)))
    parser.add_argument("--auto", action="store_true", help="approve sign-ins and picks without asking")
    parser.add_argument("--delivered", help="where delivered files are kept (default: %s)" % DELIVERED)
    args = parser.parse_args()
    AUTO = args.auto
    if args.delivered:
        DELIVERED = os.path.abspath(args.delivered)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("Loft sandbox on http://localhost:%d" % args.port)
    print("Point your tool at it:  LOFT_URL=http://localhost:%d  LOFT_CLIENT_ID=my-tool" % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
