# Frame Maker: a website on Loft

The smallest website where people sign in with Loft and generate with their
own Loft tokens. One HTML page and [`loft.js`](loft.js). No server, no
accounts, no billing, no storage: Loft is all of those. What people make lands
in their Loft project (Tools › Frame Maker).

## Run it in two minutes, no account

```sh
python3 ../sandbox/loft_sandbox.py      # a pretend Loft, in its own terminal
python3 -m http.server 8000             # in this folder
```

Open http://localhost:8000, click **Sign in with Loft**, **Allow**, then make a
frame. The sandbox's generations are pretend: a sample still after a few
seconds. A prompt with "fail" in it fails, so you can see the error shown and
the tokens returned. Watch it all on the sandbox page, http://localhost:9100.

## Where to look

- `LOFT_URL` at the top of the script: the sandbox while you build,
  `https://app.loftapps.com` for real.
- `loft.ready().then(show)` on load, and `loft.onChange(show)`: the page
  follows whether the person is signed in, including when they sign out of
  Loft itself.
- The form's submit: `generate` → `wait` → `fileUrl`. Any refusal (out of
  tokens, a project they can't use) arrives as an error whose message is
  written for the person: it's shown as it is.

## To earn from it

Register the site in Loft's **Developers** app as *a website where people
generate* and pass `clientId` (see
[`../clients/browser/README.md`](../clients/browser/README.md)). Then either
or both:

- **A fee on every generation**: set it when you register.
- **Your own prices for what the site does itself**: wrap the action in
  `loft.run({project, tokens, description}, work)`. It reserves the tokens,
  runs `work`, charges, and gives them back if `work` throws. Loft never
  needs your price list.

In the sandbox, use any `clientId` (`vendor-frame-maker`): `loft.canCharge`
is true, and **Website fee %** on its page sets the fee.
