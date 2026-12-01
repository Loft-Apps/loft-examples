# Hello Loft

The smallest tool that takes Loft tokens: one page, one paid button. **Make a
title card** costs 2 tokens, and the card goes into the studio's Loft project.
About 120 lines of Flask, plus [`loft.py`](loft.py).

## Run it in two minutes, no account

```sh
python3 ../sandbox/loft_sandbox.py      # a pretend Loft, in its own terminal
pip install -r requirements.txt
python3 app.py
```

Open http://localhost:9140, click **Sign in with Loft**, **Allow**, then make a
card. Watch the reservation, the charge and the delivered card appear on the
sandbox page at http://localhost:9100.

## Where to look

- `make()`: the whole paid action, in one call to `Loft(s).run(project,
  tokens, description, work)`. It reserves first (Loft says yes or no before
  any work), delivers what `work()` returns, charges, and gives the tokens
  back if anything fails.
- `sign_in()` and `callback()`: Sign in with Loft.
- A refusal (`LoftRefused`) carries a message written for the person: show
  it as it is.

To use it for real, register the tool in Loft and set `LOFT_URL`,
`LOFT_CLIENT_ID` and `APP_URL` (see `.env.example`).
