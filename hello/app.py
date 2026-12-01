#!/usr/bin/env python3
"""Hello Loft: the smallest tool that takes Loft tokens.

One page, one paid action: "Make a title card" (2 tokens). Sign in with Loft,
pay with the studio's tokens, and the card lands in the studio's Loft project.

    pip install -r requirements.txt
    python ../sandbox/loft_sandbox.py      # a pretend Loft, in another terminal
    python app.py                          # then open http://localhost:9140
"""

import html
import os
import secrets

from flask import Flask, redirect, request

os.environ.setdefault("LOFT_URL", "http://localhost:9100")      # the sandbox; https://app.loftapps.com for real
os.environ.setdefault("LOFT_CLIENT_ID", "hello-loft")            # anything in the sandbox
os.environ.setdefault("APP_URL", "http://localhost:9140")

import loft  # noqa: E402  (reads the settings above)
from loft import Loft, LoftRefused  # noqa: E402

app = Flask(__name__)
SESSIONS = {}           # browser cookie -> this person's Loft key. Use a real session store in a real tool.
PRICE = 2               # tokens a card


def session():
    sid = request.cookies.get("sid") or secrets.token_urlsafe(16)
    return SESSIONS.setdefault(sid, {"sid": sid})


def show(s, body):
    out = app.response_class("<!doctype html><meta charset=utf-8><title>Hello Loft</title>"
                             "<body style='font:16px system-ui;max-width:640px;margin:60px auto'>"
                             "<h1>Title cards</h1>%s" % body)
    out.set_cookie("sid", s["sid"], httponly=True, samesite="Lax")
    return out


def title_card(text):
    """The tool's actual work: an SVG title card."""
    return ("<svg xmlns='http://www.w3.org/2000/svg' width='1920' height='1080'>"
            "<rect width='100%%' height='100%%' fill='#0b0d10'/>"
            "<text x='50%%' y='50%%' fill='#f2f2f2' font-family='Georgia' font-size='120' "
            "text-anchor='middle' dominant-baseline='middle'>%s</text></svg>" % html.escape(text)).encode()


@app.route("/")
def home():
    s = session()
    if not s.get("loft"):
        return show(s, "<a href='/sign-in'>Sign in with Loft</a>")
    try:
        me = Loft(s).tokens()
    except LoftRefused as e:
        return show(s, "<p>%s</p><a href='/sign-in'>Sign in with Loft</a>" % html.escape(str(e)))
    projects = "".join("<option value='%s'>%s</option>" % (html.escape(p["code"]), html.escape(p["name"]))
                       for p in me["projects"])
    return show(s, """<p>%s · %d tokens left this month · <a href='/sign-out'>Sign out</a></p>
<form method='post' action='/make'>
  <input name='text' value='The Keeper&#39;s Light' size='30'> <select name='project'>%s</select>
  <button>Make a title card (%d tokens)</button>
</form>%s""" % (html.escape(s["loft"]["organization"]["name"]), me["month_left"], projects, PRICE,
                s.pop("message", "")))


@app.route("/make", methods=["POST"])
def make():
    s = session()
    text = request.form.get("text") or "Untitled"
    try:
        done = Loft(s).run(request.form["project"], PRICE, "Title card", lambda: {
            "files": [("title-card.svg", title_card(text))], "note": "Title card: " + text})
        s["message"] = "<p>Done: charged %d tokens. <a href='%s'>See it in Loft</a></p>" % (
            done["charged"], html.escape(done["link"]))
    except LoftRefused as e:                    # Loft said no: show its message as it is
        s["message"] = "<p style='color:#b00'>%s</p>" % html.escape(str(e))
    return redirect("/")


@app.route("/sign-in")
def sign_in():
    s = session()
    out = redirect(loft.sign_in_url(s))
    out.set_cookie("sid", s["sid"], httponly=True, samesite="Lax")
    return out


@app.route("/loft/callback")
def callback():
    try:
        loft.finish_sign_in(session(), request.args)
    except LoftRefused:
        pass
    return redirect("/")


@app.route("/sign-out")
def sign_out():
    session().pop("loft", None)
    return redirect("/")


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 9140)))
