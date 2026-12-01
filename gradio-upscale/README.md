---
title: Upscaler
emoji: 🔍
sdk: gradio
app_file: app.py
pinned: false
---

# Upscaler (Gradio, runs as a Hugging Face Space)

A Gradio app that upscales images and takes Loft tokens for it: 1 token per
megapixel of the result. Sign in with Loft, pick an image from your Loft
project (or upload one), and the result goes back into the project with the
picked image recorded as what it was made from.

If you have a Space or a Gradio demo and no way to charge for it, this is the
pattern: four small FastAPI routes for sign-in and picking, and
`Loft(s).run(...)` around the work.

## Run it locally, no account

```sh
python3 ../sandbox/loft_sandbox.py      # a pretend Loft, in its own terminal
pip install -r requirements.txt
python3 app.py
```

Open http://localhost:7860.

## Run it on Hugging Face Spaces

1. Register the tool in Loft (`https://app.loftapps.com/user/developer` →
   **Register a tool**) with the return address
   `https://<your-space>.hf.space/loft/callback`.
2. Create a Gradio Space and add `app.py`, `loft.py` and `requirements.txt`
   (this README's header is the Space's settings).
3. In the Space's **Settings › Variables and secrets** set
   `LOFT_URL=https://app.loftapps.com` and `LOFT_CLIENT_ID=<client ID>`.
   `APP_URL` is taken from the Space's own address.

Open the Space at its own address (`…hf.space`), not inside the
huggingface.co page: browsers block sign-in cookies in the embedded frame.

## Where to look

- `run()`: the paid action. `Loft(s).run(project, tokens, description, work)`
  reserves first, delivers what `work()` returns, charges, and releases if
  anything fails.
- `/loft/sign-in`, `/loft/callback`: Sign in with Loft.
- `/loft/pick`, `/loft/picked`: the person chooses an image in Loft; the app
  downloads only that file.
- `digest()`: Gradio hands functions a copy of each image, so the picked image
  is recognised by its content.

Sessions are kept in memory to keep it short: on a Space, everyone is signed
out when it restarts. A real tool keeps them in a database or Redis.
