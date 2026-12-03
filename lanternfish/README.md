# Lanternfish: a whole website on Loft

A small, finished-looking website for making images and video, built only from
static pages and [`loft.js`](js/loft.js). Lanternfish has no server, no
accounts, no billing and no storage of its own. People sign in with Loft, pay
with their organization's Loft tokens, and everything they make lands in their
Loft project (Tools › Lanternfish), with the prompt and model that made it.

- **index.html**: the home page. Its model list and prices come from
  `loft.prices()` and its token packs from `loft.packs()`. Neither needs a
  sign-in. "Buy on Loft" goes to Loft's checkout through `loft.buy(code)`.
- **studio.html**: pick a project, or make a new one. Choose Image or Video,
  pick a model and write a prompt. You can add a start image. You see the
  price before you click. Your work in the project is listed beside the form.

## Run it in two minutes, no account

```sh
python3 ../sandbox/loft_sandbox.py      # a pretend Loft, in its own terminal
python3 -m http.server 8070             # in this folder
```

Open http://localhost:8070, then click **Sign in with Loft** and **Allow**.
Open the studio and make something. The sandbox's generations are pretend: a
sample still or clip arrives after a few seconds. A prompt with "fail" in it
fails, so you can see the error and the tokens coming back.

## Point it at the real Loft

Change one line in [`js/config.js`](js/config.js):

```js
window.LOFT_URL = "https://app.loftapps.com";
```

To earn a fee on what people spend, register the site under Developers in
Loft. Then pass its `clientId` to `Loft.init` in [`js/site.js`](js/site.js).

## Where to look

- [`js/site.js`](js/site.js): `Loft.init`, the header's sign-in and balance,
  and `loft.onChange`. The header follows sign-in and sign-out, including a
  sign-out from Loft itself.
- [`js/studio.js`](js/studio.js): `projects` / `createProject`, `models`
  (for the project and the kind of thing being made), `priceText`,
  `addFiles` + `imageInput` for a start image, then `generate` → `wait` →
  `fileUrl`, and `items` for the history. Loft writes its errors for the
  person, so they are shown as they are.
