#!/usr/bin/env python3
"""Upscaler: a Gradio app that takes Loft tokens. Runs as a Hugging Face Space.

The tool upscales an image. Everything else is Loft's: sign-in, the studio
and its projects, paying for each run, and keeping the result in the studio's
project. All of that is in loft.py; this file adds four small routes for
sign-in and picking, and the Gradio page.

    pip install -r requirements.txt
    python ../sandbox/loft_sandbox.py      # a pretend Loft, in another terminal
    python app.py                          # then open http://localhost:7860
"""

import hashlib
import math
import os
import secrets

import gradio as gr
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from PIL import Image

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    pass

os.environ.setdefault("LOFT_URL", "http://localhost:9100")     # the sandbox; https://app.loftapps.com for real
os.environ.setdefault("LOFT_CLIENT_ID", "upscaler")             # anything in the sandbox
if os.environ.get("SPACE_HOST"):                                # on Hugging Face Spaces
    os.environ.setdefault("APP_URL", "https://" + os.environ["SPACE_HOST"])
os.environ.setdefault("APP_URL", "http://localhost:7860")

import loft  # noqa: E402  (reads the settings above)
from loft import Loft, LoftRefused  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
SECURE = loft.APP_URL.startswith("https://")

# ── the tool ────────────────────────────────────────────────────────────────

def price(path, scale):
    """1 token per megapixel of the result, at least 1."""
    with Image.open(path) as im:
        return max(1, math.ceil(im.width * scale * im.height * scale / 1e6))


def digest(path):
    """Gradio hands functions a copy of each image, so a picked image is
    recognised by its content, not its path."""
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def picked_code(s, image):
    """The Loft code of the image, if it is the one picked from Loft."""
    source = s.get("source") or {}
    return source.get("code") if image and source.get("digest") == digest(image) else None


def upscale(src, dst, scale):
    with Image.open(src) as im:
        im.convert("RGB").resize((im.width * scale, im.height * scale), Image.LANCZOS).save(dst)


# ── who is this: a cookie, and their Loft key kept here on the server ───────
# In memory to keep the example short; a real tool keeps sessions in its
# database or Redis (and everyone is signed out when this restarts).

SESSIONS = {}


def session_of(cookies):
    return SESSIONS.get((cookies or {}).get("sid") or "")


def with_session(request, response):
    sid = request.cookies.get("sid")
    if sid not in SESSIONS:
        sid = secrets.token_urlsafe(24)
        SESSIONS[sid] = {}
    response.set_cookie("sid", sid, httponly=True, secure=SECURE, samesite="none" if SECURE else "lax")
    return SESSIONS[sid], response


app = FastAPI()


@app.get("/loft/sign-in")
def sign_in(request: Request):
    s, out = with_session(request, RedirectResponse("/"))
    out.headers["location"] = loft.sign_in_url(s)
    return out


@app.get("/loft/callback")
def callback(request: Request):
    s, out = with_session(request, RedirectResponse("/"))
    try:
        loft.finish_sign_in(s, dict(request.query_params))
    except LoftRefused:
        pass
    return out


@app.get("/loft/pick")
def pick(request: Request):
    """Off to Loft to choose an image from the project. The tool never sees
    the rest of it."""
    s = session_of(request.cookies)
    if not s or not s.get("loft") or not s.get("project"):
        return RedirectResponse("/")
    s["pick_state"] = secrets.token_urlsafe(16)
    try:
        return RedirectResponse(Loft(s).pick(s["project"], "image", s["pick_state"]))
    except LoftRefused as e:
        s["message"] = str(e)
        return RedirectResponse("/")


@app.get("/loft/picked")
def picked(request: Request):
    """Back from Loft: download what they chose, to work on."""
    s = session_of(request.cookies)
    q = request.query_params
    if not s or not s.get("loft") or q.get("state") != s.pop("pick_state", None) or q.get("error"):
        return RedirectResponse("/")
    client = Loft(s)
    files = client.picked(q.get("pick") or "")
    if files:
        f = files[0]
        path = os.path.join(WORK, "inputs", f["code"], os.path.basename(f["name"]))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as out:
            out.write(client.download(f["code"]))
        s["source"] = {"path": path, "code": f["code"], "name": f["name"], "digest": digest(path)}
    return RedirectResponse("/")


@app.get("/loft/sign-out")
def sign_out(request: Request):
    s = session_of(request.cookies)
    if s:
        s.clear()
    return RedirectResponse("/")


# ── the page ────────────────────────────────────────────────────────────────

def load(request: gr.Request):
    """On page load: signed in or not, tokens left, projects, a picked image."""
    s = session_of(request.cookies)
    if not s or not s.get("loft"):
        return (gr.update(visible=True), gr.update(visible=False), "", gr.update(), None, "")
    try:
        me = Loft(s).tokens()
    except LoftRefused as e:
        return (gr.update(visible=True), gr.update(visible=False), "", gr.update(), None, str(e))
    choices = [(p["name"], p["code"]) for p in me["projects"]]
    s["project"] = s.get("project") if s.get("project") in [c for _, c in choices] else (choices[0][1] if choices else "")
    who = "**%s** · %s of %s tokens left this month · [Sign out](/loft/sign-out)" % (
        s["loft"]["organization"]["name"], format(me["month_left"], ","), format(me["month_limit"], ","))
    source = (s.get("source") or {}).get("path")
    return (gr.update(visible=False), gr.update(visible=True), who,
            gr.update(choices=choices, value=s["project"]), source, s.pop("message", ""))


def choose_project(project, request: gr.Request):
    s = session_of(request.cookies)
    if s is not None:
        s["project"] = project


def uploaded(image, request: gr.Request):
    """Their own upload replaces a picked image (and has no lineage in Loft)."""
    s = session_of(request.cookies)
    if s is not None and image and not picked_code(s, image):
        s.pop("source", None)


def cost(image, scale):
    if not image:
        return "Add an image, or pick one from Loft."
    return "This upscale: **%d tokens**" % price(image, int(scale[0]))


def run(image, project, scale, request: gr.Request):
    s = session_of(request.cookies)
    if not s or not s.get("loft"):
        return None, "Sign in with Loft first."
    if not image:
        return None, "Add an image, or pick one from Loft."
    factor = int(scale[0])
    tokens = price(image, factor)
    code = picked_code(s, image)
    out = os.path.join(WORK, "run-%s" % secrets.token_hex(6),
                       "%s_x%d.png" % (os.path.splitext(os.path.basename(image))[0], factor))

    def work():
        os.makedirs(os.path.dirname(out), exist_ok=True)
        upscale(image, out, factor)
        return {"files": [out], "note": "Upscaled %dx" % factor, "inputs": [code] if code else []}

    try:
        done = Loft(s).run(project, tokens, "Upscale %dx" % factor, work)
    except LoftRefused as e:
        return None, "**Loft said no.** %s" % e         # show Loft's message as it is
    except Exception as e:
        return None, "The run failed, nothing was charged: %s" % e
    return out, "Done: charged %d tokens. [See it in your Loft project](%s)" % (done["charged"], done["link"])


with gr.Blocks(title="Upscaler") as demo:
    gr.Markdown("# Upscaler\nSharper, bigger frames. Pay per image with your studio's Loft tokens; "
                "results go straight into your Loft project.")
    with gr.Column(visible=True) as signed_out:
        gr.Button("Sign in with Loft", link="/loft/sign-in", variant="primary")
        gr.Markdown("We accept Loft Tokens")
    with gr.Column(visible=False) as signed_in:
        who = gr.Markdown()
        with gr.Row():
            with gr.Column():
                project = gr.Dropdown(label="Charge and save to project", choices=[], interactive=True)
                image = gr.Image(label="Image", type="filepath", sources=["upload", "clipboard"])
                gr.Button("Pick an image from Loft", link="/loft/pick", size="sm")
                scale = gr.Radio(["2x", "4x"], value="2x", label="Scale")
                price_note = gr.Markdown()
                go = gr.Button("Upscale", variant="primary")
            with gr.Column():
                result = gr.Image(label="Result", interactive=False)
                message = gr.Markdown()

    demo.load(load, None, [signed_out, signed_in, who, project, image, message])
    project.change(choose_project, project, None)
    image.change(uploaded, image, None).then(cost, [image, scale], price_note)
    scale.change(cost, [image, scale], price_note)
    go.click(run, [image, project, scale], [result, message])

app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0" if os.environ.get("SPACE_HOST") else "127.0.0.1",
                port=int(os.environ.get("PORT", 7860)))
