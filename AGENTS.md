# Adding Loft to an app: instructions for coding agents

You are here because someone asked you to "integrate my app into Loft", "add
Loft", "add Pay with Loft" or "look at loft-examples and add the good stuff".
Follow this page. The person doesn't want to hear about OAuth, holds or
endpoints. They want their app to run on Loft: people sign in with Loft, pay
with Loft tokens, and what they make lands in their Loft project.

**Do not build** accounts, passwords, billing, credits, invoices, usage
tracking, job queues or file storage. Loft is all of those.

## 0. Which kind of app is it?

Read the app first, then pick one path. Don't ask the person; decide.

- **A. A website where people generate.** Its main work is sending prompts
  (and maybe images) to AI models: image, video, speech. It calls fal,
  Replicate, OpenAI, Stability, Runway or the like, or it is a mock-up that
  would. It may have its own sign-up, credits or API keys for those models.
  On Loft, people sign in with their Loft account and generate with **Loft's
  models and their own Loft tokens**; the app keeps only its pages. → **Path A**
  (below).
- **B. A tool that does its own work.** It runs its own code or its own model
  on its own machine (denoise, upscale, convert, a model you host) and wants
  to be paid for each run. On Loft, studios pay each run in Loft tokens and
  its results go into their project. → **Path B** (section 1 onwards).

A website can also charge for things it does itself, besides generating (an
export, a bundle, a layout tool, a premium feature): that is still Path A
(A2 step 9). Path B is for paid work that runs on the app's own server or
machine. An app that does both is Path B for that work and Path A for the
model calls.

---

## Path A: a website where people generate

The page talks to Loft directly, from the browser. No server is needed for
any of it; if the app has one, it no longer needs model API keys.

### A1. Ask nothing, unless they want to earn

Don't ask about Loft's prices: people pay Loft's price for each model, from
their own tokens. If the app shows prices (a pricing page, a cost next to the
Generate button), read them from Loft (A2 step 6); never type numbers in.
Ask only this, once you've wired it in and it works (if nobody can answer
while you work, put the question in your final message instead). Read the
app first and name the things it does itself that people might pay for, with
a suggested price for each:

> Do you want to earn from your site? Two ways, either or both:
>
> - **A fee on every generation**, for example 20%: an image that costs 10
>   tokens costs 12. People see it before they agree.
> - **A price on what your site does itself.** I'd suggest (a Loft token is
>   worth about a cent):
>
>   | Action | Price |
>   |---|---|
>   | Export a contact sheet | 5 tokens |
>   | Batch rename and tag | free |
>
> You set the prices; Loft doesn't need to know them. If neither, nothing
> else to do.

If they want either, wire in A2 step 9 (for their prices) and give them A4.

### A2. Wire it in

1. Copy [`clients/browser/loft.js`](clients/browser/loft.js) into the app as it
   is, next to its pages (in a framework, its `public/` or `static/` folder),
   and load it with a plain `<script src>`. In a React, Vue or Svelte app,
   call it from components through `window.Loft`; it has no packages.
   If the app already has a `loft.js`, replace the whole file with this one
   (its first lines and `Loft.version` give its date); never edit it in place.
2. One client for the whole site, made once:
   `Loft.init({ name: "<the app's name>", server: LOFT_URL })`. Put
   `LOFT_URL` in one place: the sandbox while you build
   (`http://localhost:9100`), `https://app.loftapps.com` for real.
   - A framework with public env vars (`NEXT_PUBLIC_`, `VITE_`): use one.
   - A plain page served by the app's own small server: have the server
     serve a `/config.js` (`window.LOFT_URL = "…"` from its environment) and
     load it before your script.
   - Plain HTML on a static host that already loads a `config.js`: put
     `window.LOFT_URL = window.LOFT_URL || "http://localhost:9100";` there
     (the `||` lets a test set it first).
   - Other plain HTML on a static host: at the top of the script,
     `const LOFT_URL = window.LOFT_URL || "http://localhost:9100";` (the
     sandbox by default while it's being built; a test can set
     `window.LOFT_URL` first to use another port). Change it to
     `https://app.loftapps.com` when the person puts the site online.
3. **Sign in.** Replace the app's sign-in/sign-up with one **Sign in with
   Loft** button (`loft.signIn()`) and a **Sign out** (`loft.signOut()`).
   Call `signIn()` (and `buy()`, step 4) straight from the click handler,
   never after an `await`: when the app runs inside an editor's preview frame
   (Lovable, Bolt, v0, CodeSandbox), Loft opens in a popup, and browsers only
   allow one from a click. Don't turn them into links (`href`).
   Call `loft.ready()` once on every page load, before reading
   `loft.signedIn`, and redraw on `loft.onChange(fn)`: Loft signs the site
   out when the person signs out of Loft. Keep the app's own accounts only if
   they hold something Loft doesn't (and say so to the person).
4. **Credits.** Replace any credit balance with `loft.wallet()`'s
   `balance_tokens` ("tokens"). Tokens are sold by Loft, never by the app:
   make each buy-credits button `loft.buy(pack)`, which goes to Loft's
   payment page for that pack and comes back to the page it was on (no pack:
   the person picks there). If the app shows credit packs (a pricing page),
   list Loft's: `loft.packs()` gives `[{code, name, tokens, price:
   {amount_cents, currency}}]` with no sign-in; never type a pack's price or
   size in. Read the balance again after each run and when the page becomes
   visible again (`document.addEventListener("visibilitychange", …)`). Delete
   the app's own payment code for credits (its checkout, its packs, its
   subscriptions): there is nothing to replace them with, Loft does it.
5. **Projects.** After sign-in, `loft.projects()`; let the person pick one
   and remember it (localStorage). Every generation goes into that project.
   If the app has a "new project" action for something as big as a
   production, client job or campaign (the place everything else lives),
   make it `loft.createProject(name)`: it returns `{code, name}`. Smaller
   groupings inside one (boards, albums, collections) are not projects: keep
   them in the app, as lists of item codes (step 7), stored per project. Loft may
   refuse it (not allowed to make projects, or the plan's limit): show the
   message as it is.
6. **Models.** Replace the app's model list with
   `loft.models(project, type)` (`type`: `text_to_image`, `image_to_image`,
   `text_to_video`, `image_to_video`). Never hard-code Loft model ids: pick
   from the list, by its `default` flag or by name. Each of a model's
   `params` is a setting with a `type`: `select` (one of `values`, with
   `labels` to show for them), `number` (within `min`/`max` when given),
   `text` or `boolean`, plus a `title`, `default` and sometimes a `note`. Show
   the `select` ones (aspect ratio, resolution, duration) as choices; show
   others only if the app needs them, and never those marked `advanced`
   unless it has an advanced panel. Send only keys from `params`, only when
   the person changed them; the rest keep their defaults. Loft checks every
   run against the listing before anything is charged and refuses one that
   doesn't fit with a message naming the key to fix ("seedream-5.0-pro:
   aspect_ratio must be one of: ..."): while you build, read these, they
   tell you what to change. If the app has one model list where some models need
   an input file, ask `models()` for the type that matches what the person
   gave: `text_to_image` with no file, `image_to_image` once they attach one
   (`text_to_video` / `image_to_video` for video), and reload the list when
   that changes. Each model's `default` is a list of the types the
   project uses it for when nothing is chosen (`["text_to_image"]`): preselect
   the model whose `default` includes the type you asked for.
   **Prices.** Each model has a `price`: `{per, tokens, typical}` (`per`:
   `"image"`, `"second"`, `"megapixel"` or `"run"`; `tokens` per unit;
   `typical`, what one run costs at its default settings), or `null` when it
   can't be priced ahead. Show it with `loft.priceText(price)` ("about 4
   tokens an image"; empty for `null`: show nothing then). A run is charged
   what it used, rounded up to 5 tokens; `typical` is that charge for one
   run at the default settings, the number to show if a page says "per
   image".

   **A pricing page** shown before sign-in reads `loft.prices(type)`, which
   needs no sign-in and lists Loft's whole catalogue. If the site names its
   own lineup ("Kling", "Veo"), match each row to the catalogue by `family`
   (Loft's family name: "Kling", "Seedream", "Nano Banana") or by `name`,
   never by a hard-coded id; one family has several models, so show their
   range ("from 12") or pick by `name`. A row with no match shows a dash,
   never a typed number. The sandbox's `prices()` carries a copy of Loft's
   real catalogue (names, families, prices) so you can build and test this;
   its runnable models are the pretend Sandbox ones. Prices are Loft's,
   without a site's fee: a site with a fee adds it (`price × (1 + fee /
   100)`) if it shows prices.
7. **Generate.** Replace each call to a model provider with:

   ```js
   const run = await loft.generate({ project, model, prompt, params });
   const done = await loft.wait(run.queue_code, (status) => showProgress(status));
   const item = done.items[0];                 // item.kind: "image", "video" or "audio"
   const el = document.createElement(item.kind === "video" ? "video" : item.kind === "audio" ? "audio" : "img");
   el.src = await loft.fileUrl(item.code);
   ```

   **Starting from an earlier result** (animate a frame, edit an image):
   pass its item code, the `code` from `wait`. Models differ in where an
   image goes (a start frame, a reference image, the image to edit), so
   don't choose the key yourself: for one image, spread
   `loft.imageInput(model, code)` into the `generate` options and it picks
   the key that model needs. For a second image in a given role (an end
   frame), add `loft.imageInput(model, code2, "end_frame")`, and offer that
   field only when `loft.hasSlot(model, "end_frame")`. Behind both are the
   model's `slots`: each names its `role`, the `param` to set (a `_codes`
   param takes a list, a `_code` one a single code), whether it is
   `required`, and its `max`. `inputs` says the same in words, for the
   person. `addFiles` returns its items in the order the files were given.

   **Starting from the person's own file** (a reference image, a photo to
   animate): `const [ref] = await loft.addFiles(project, input.files)`, then
   pass `ref.code` the same way. The file is kept in their Loft project, in
   the site's own asset, and what is made from it records that it was.
   In `loft.items`, files the person added have no `model`; leave them out
   of a gallery of results with `items.filter(i => i.model)` if the app
   shows only what was made.

   **Keeping results.** `fileUrl` gives a link that works only until the page
   closes. For a history or gallery of what the site made, don't keep your
   own list: `loft.items(project)` gives everything this site made or added
   in the project, newest first, each with its `kind`, and `prompt` and
   `model` for generations; show each through `fileUrl(code)`. Paginate with
   `{limit, offset}`; `{kind: "video"}` filters. If the app arranges results
   itself (a board), save the item `code`s, never the links. The files stay
   in the person's Loft project.

   Remove the provider's SDK and API key from the app (and from its server
   and `.env`, if it had them only for this). If the key was ever committed,
   it is still in the git history: tell the person to revoke it with the
   provider. Remove any polling, webhooks or
   storage the app had for results: `wait` and `fileUrl` replace them. If the
   app has a server whose only Loft-related job was proxying the model,
   delete that route and keep the server for serving the pages.
8. **When Loft says no**, every call throws a `LoftError` whose `message` is
   written for the person ("Not enough tokens (this needs 12, you have 3).
   Add tokens to continue."). Show it where the result would have been, as it
   is, in a place that is visible signed in or out (a sign-in can fail too).
   Don't rephrase or retry it.
9. **Charging for the site's own actions** (only if the person set prices in
   A1). Wrap each paid action in one call:
   ```js
   const done = await loft.run(
     { project, tokens: 5, description: "Contact sheet export" },
     async (hold) => { /* do the work */ return { tokens: 5 }; });
   ```
   `run` reserves the tokens before the work, charges after (the `tokens` the
   work returns, if less: never more than reserved), and gives them all back
   if the work throws. Price by the unit the work grows with (5 pages at 2
   tokens = 10), in whole tokens, and show the price on the button
   ("Export · 5 tokens"). Only a site with a client ID from Developers can
   charge (A4): show paid actions only when `loft.canCharge`, and otherwise
   leave them out or free. A refusal (`e.code` `"insufficient_tokens"`,
   `"monthly_limit"`, …) is shown as in step 8. Anything the action makes
   goes into the project with `loft.addFiles` as usual. The work runs in the
   page, so a determined person could skip paying; if that matters, do the
   paid work on a server instead (Path B).

Follow [`website/index.html`](website/index.html): the whole pattern on one
page (sign-in, balance and Add tokens, project remembered, models with their
default and settings, generate, errors). The calls it doesn't use
(`createProject`, `prices`, `addFiles`, `items`) are described at the top of
`loft.js`. A site's fee and its own charges (step 9) count against the
monthly limit the organization sets for it; generating alone has none.

### A3. Test it against the sandbox, yourself

```sh
python3 <path to loft-examples>/sandbox/loft_sandbox.py --auto    # http://localhost:9100
```

(Port 9100 taken? `--port 9200`, and use that address wherever this page says
9100.) Serve the app (its dev server, or `python3 -m http.server` for plain HTML)
on `http://localhost:<port>` with `LOFT_URL=http://localhost:9100`. `--auto`
approves sign-ins without a click. Its generations are pretend: a sample
still after a few seconds, priced like real ones. Drive it with a browser you
can script (Playwright, or whatever you have), or open it and click. Check:

- [ ] Sign in → back on the page, signed in, the token balance shown.
- [ ] Projects and models listed from Loft, not from the app's own list.
- [ ] Generate → progress, then the image shown; the balance goes down (the
      tokens are set aside when the run starts and charged when it finishes);
      the run shows on the sandbox page (http://localhost:9100).
- [ ] If the app makes video: a video model → a playing clip (the sandbox's
      **Sandbox Video** returns a short one). If it starts from an earlier
      result: **Sandbox Animate** (`image_to_video`) with that result's code.
- [ ] Each buy button goes to Loft's payment page with its pack chosen (in
      the sandbox a pretend one: **Pay (pretend)**), and comes back to the
      page it was on with the new balance. A pricing page shows the packs
      from `loft.packs()`.
- [ ] If the app keeps results: reload → they're still there (from
      `loft.items`, or from the item codes it saved).
- [ ] If the app takes the person's files: add one → change it with
      **Sandbox Edit** (`image_to_image`, `input_item_codes`) or animate it
      with **Sandbox Animate** (`image_to_video`, `start_image_code`); the
      file and the result both show in `loft.items(project)`, and the run on
      the sandbox page lists the file as its input.
- [ ] If the app shows prices: they come from `loft.prices` / the model's
      `price` (the sandbox's own models: 4 tokens an image, charged 5; 6 an
      edit, charged 10; 4 a second of video, 8 at 1080p). A pricing page
      that names real models finds them in the sandbox's `prices()` too.
- [ ] If the app offers an end frame: **Sandbox Animate** takes one
      (`end_image_code`); the field shows only for models that have that
      slot.
- [ ] If the app starts projects: a new one appears in `loft.projects()` and
      on the sandbox page; a name containing "fail" shows Loft's refusal.
- [ ] A prompt containing "fail" → Loft's message shown, the tokens returned.
- [ ] `POST http://localhost:9100/settings` with `wallet=1` (form-encoded;
      it changes only what you send) → the next generation shows "Not enough
      tokens…". Put it back with `wallet=5000`.
- [ ] `POST http://localhost:9100/sign-out-all` (as signing out of Loft does)
      → on the next page load or call, the app shows itself signed out.
- [ ] Sign out in the app → signed out; Sign in works again.
- [ ] If the site charges for its own actions (step 9), with
      `clientId: "vendor-test"`: a paid action → the sandbox page's Runs
      table shows it reserved, then charged; make the work throw → released;
      `wallet=1` → the refusal shown. Without a `clientId` → the paid
      actions are hidden (`loft.canCharge` is false).
- [ ] No model provider key left anywhere in the app or its `.env`.

If you can't run anything, say so and give the person these checks instead.

### A4. What only the person can do

Nothing, to start: on real Loft the site registers itself the first time
someone signs in. Tell them:

> It works against the Loft sandbox. To make it real, set
> `LOFT_URL=https://app.loftapps.com` and put the site online at an https
> address (or run it on http://localhost). People sign in with their Loft
> account; if they don't have one, they can make one on the way, and come
> straight back.

If they want to earn (a fee, their own prices, or both; A1):

> Go to https://app.loftapps.com/user/developer, click **Register an app**,
> choose **A website where people generate**, set your fee (0 if you only
> charge for your own actions), and add your page's address (the one that
> calls `loft.signIn()`) as a return address. Then give me the id it shows
> (`vendor-…`).

Then pass it: `Loft.init({ name, server, clientId: "vendor-…", redirect:
"<that address>" })`. People who signed in before sign in once more. In the
sandbox, any `clientId` such as `vendor-test` acts as a registered site:
`loft.canCharge` is true, and a fee set as **Website fee %** on its page
shows on the Allow page (`loft.feePercent` is what the person allowed).

---

## Path B: a tool that does its own work

### B1. Ask the person one thing: what costs what

Read their app first. List every action a person can run in it that does real
work (a render, a conversion, a generation, a batch job), then ask, in plain
words, what each should cost. Suggest prices so they only have to say yes or
adjust:

> Your app does three things people would pay for. A Loft token is worth about
> a cent. I'd suggest:
>
> | Action | Price |
> |---|---|
> | Clean up one frame | 4 tokens a frame |
> | Upscale an image | 10 tokens an image |
> | Preview at low resolution | free |
>
> Change any of these, or say "go" and I'll use them.

Price by the unit the work grows with (per frame, per megapixel, per minute,
per image), in whole tokens. Free actions need no Loft calls and no sign-in.
Suggest a price for the app's main action even if it's the only one: an app
with nothing paid has nothing to integrate. If every action becomes paid, the
app now needs sign-in to be used at all: that's expected; say so to the person.

Most prices are known before the run starts (5 frames at 4 tokens = 20): then
you reserve and charge the same number. Reserve more than you charge only when
the cost depends on what the run finds (it stops early, it skips frames that
are already clean): reserve the most it could cost, charge what it used.

Don't ask anything else. Decide the rest yourself from the app.

### B2. Wire it in

Copy the client for the app's language, as it is:

- Python: [`clients/python/loft.py`](clients/python/loft.py) (needs `requests`)
- JavaScript / TypeScript (Next.js, Express, Remix, SvelteKit ...):
  [`clients/js/loft.mjs`](clients/js/loft.mjs) (Node 18+, no packages)

Any other language: port `clients/python/loft.py`; it is under 200 lines and
the port is mechanical. Keep the same functions and behaviour: sign-in
(`sign_in_url`, `finish_sign_in`), a client with `tokens`, `pick`, `picked`,
`download`, `reserve`, `deliver`, `charge`, `release`, `result_url` and
`run`, refresh-and-retry-once on a 401, any reply that isn't JSON treated as
"unavailable", and a `release` that never throws. In a port, build a
multipart body afresh for the retry; a sent one can't be reused.
Read [`README.md`](README.md) only if you need an endpoint's exact shape.

Pick the closest example and follow its shape: [`hello/`](hello/) (Flask,
smallest), [`gradio-upscale/`](gradio-upscale/) (Gradio / Hugging Face
Spaces), [`nextjs-titlecards/`](nextjs-titlecards/) (Next.js App Router,
server actions), [`denoiser/`](denoiser/) (everything).

Then, in the app:

1. **Sign in.** A **Sign in with Loft** button (to `sign_in_url`), a callback
   route at `<app url>/loft/callback` (calls `finish_sign_in`), and sign-out.
   Signing in replaces any login the app had. Use Loft's answer for the
   studio's name (`organization.name`).
2. **Keep the Loft key on the server.** A tool's key can charge the studio's
   tokens for any run, so it never goes to the browser (Path A's website key
   can only generate, which is why it may). Store what `finish_sign_in` returns
   (access token, refresh token, `api_base`) in the server-side session or the
   app's database, never in browser storage or a client-side bundle. All Loft
   calls are made from server code (Next.js: route handlers or server actions;
   serverless: keep it in the app's DB keyed by the session). If the app has
   no sessions, add the framework's standard ones with a store that survives a
   restart (its database, Redis, or a file store). Not a cookie-only session
   (Flask's built-in one and Starlette/FastAPI's `SessionMiddleware` are
   signed cookies: the key would go to the browser); a JSON file per session
   id, in a git-ignored folder, is enough. Save the session after every Loft
   call, not only after sign-in: a refresh replaces the key in it. An
   in-memory store is fine for trying it out; if you use one, tell the person
   that everyone is signed out when the app restarts.
   Settings (`LOFT_URL`, `LOFT_CLIENT_ID`, `APP_URL`) come from the
   environment. Set `APP_URL` to the app's own address and port: Loft sends
   people back to `APP_URL/loft/callback`, and the client's default
   (`http://localhost:9120`) is only right for the denoiser example. Load `.env` the framework's usual way (python-dotenv, Next.js
   does it itself) before the client reads them, and default them to the
   sandbox, never to the real Loft, while the person develops.
3. **Show what's left.** After sign-in, call `tokens()`: show `month_left`
   and let the person pick one of `projects` (that's where results go and what
   gets charged). Remember the pick.
4. **Wrap every paid action** in the client's `run`, which does exactly this:

   ```
   hold = reserve(project, most_it_could_cost, run_id)   # Loft says yes or no BEFORE any work
   try:
       do the work
       deliver(hold, all result files, note, inputs)      # one call, into the studio's project
       charge(hold, what_it_actually_cost)                # never more than reserved
   except anything:
       release(hold)                                      # a failed run costs nothing
   ```

   ```python
   done = Loft(session).run(project, tokens, "Upscale 2x", lambda: {
       "files": [out_path], "note": "Upscaled 2x", "inputs": [picked_code]})
   ```

   ```js
   const done = await new Loft(session).run({ project, tokens, description: "Upscale 2x",
     work: async () => ({ files: [{ name: "out.png", data: buffer }], inputs: [pickedCode] }) });
   ```

   - `work()` returns the result files (paths, or name + bytes), an optional
     `note`, the picked `inputs`, and `tokens` if the run cost less than
     reserved (otherwise it is charged what was reserved).
   - Reserve the most the run could cost (the full batch); charge what it used.
   - Description: a few words for the action ("Upscale 2x"). The studio sees it
     on its bill.
   - `run` returns `link`: the result in Loft. Link the person there.
   - Write the steps out by hand only if the work can't happen inside one
     call (a job queue, a webhook later): same order, same release on failure.
5. **When Loft says no, show its message as it is.** `reserve` (and the others)
   raise with a message written for the person ("This would take you over
   Northlight's monthly limit for your tool"). Show it where the result would
   have been. Don't rephrase it and don't retry it.

6. **Inputs from Loft.** If the action works on a file (a frame, a plate, a
   clip), add a **Pick from Loft** button next to the app's own upload: it
   calls `pick(project, kind, state)` (`kind` "image", "video", "audio" or "")
   and redirects the browser to the address it returns. Loft shows the
   person their project's published takes; they choose, and Loft sends them
   back to `<app url>/loft/picked?pick=…&state=…` (or with `error=cancelled`).
   Add that route: check `state`, call `picked(pick)`, `download(code)` each
   file, and work on it. Pass the codes as `inputs` to `deliver`, so Loft
   records what the result was made from. The app never browses the
   project: it gets exactly what was picked, for a day. Keep the app's own
   upload too.

### B3. Test it against the sandbox, yourself

Before you ask the person for anything, prove it works. The repo has a
pretend Loft that speaks the same API, standard library only:

```sh
python3 <path to loft-examples>/sandbox/loft_sandbox.py --auto    # http://localhost:9100
```

Run the app with `LOFT_URL=http://localhost:9100` and any `LOFT_CLIENT_ID`
(e.g. the app's name). `--auto` approves sign-ins and picks without a click,
so you can drive it with an HTTP client that follows redirects: open the
app's sign-in route, follow it through the sandbox back to the callback, and
keep the app's cookie. Then check, on the sandbox page (http://localhost:9100)
or in your requests:

- [ ] Sign in → back in the app, signed in, tokens left shown.
- [ ] A paid action → its run shows as charged, its files as delivered.
- [ ] Pick from Loft → back with the file → run → the delivery lists it under
      "Made from".
- [ ] `POST http://localhost:9100/settings` with `month_limit=1` (form-encoded;
      it changes only what you send) → the next paid action shows Loft's
      refusal and does no work. Put it back with `month_limit=500`.
- [ ] `POST http://localhost:9100/expire` → the app still works (it refreshed:
      the sandbox page's call list shows a 401, then "refreshed its key").
- [ ] `POST http://localhost:9100/sign-out-all` → the app asks the person to
      sign in again, without an error page.
- [ ] Sign out in the app → signed out; Sign in works again.
- [ ] A run that fails on purpose → the error shown, the run released.

If you can't run anything, say so and give the person these checks instead.

### B4. The one step only the person can do

Registering the tool needs their Loft login. Tell them exactly this, filling
in their app's address:

> It works against the Loft sandbox. To make it real:
>
> 1. Go to https://app.loftapps.com/user/developer (sign up if you don't have
>    a Loft account) and click **Register an app**.
> 2. Give it your app's name, and this return address:
>    `<app url>/loft/callback` (add `http://localhost:<port>/loft/callback`
>    too while you test).
> 3. Open the tool, copy the **client ID** under **Integrate**, and set
>    `LOFT_CLIENT_ID=<it>` and `LOFT_URL=https://app.loftapps.com` in `.env`.

Add `LOFT_CLIENT_ID`, `LOFT_URL` and `APP_URL` to the app's `.env.example`,
with the sandbox values as they are (`LOFT_URL=http://localhost:9100`) and
the real ones commented beside them. There is no client secret.

The tool works in their own organization straight away; other studios can use
it once Loft has reviewed it. They don't need to do anything for the review.
Once it's real, the same checks apply in Loft: the run shows in
**Developers**, the result in the project's **Tools** library, and the
monthly limit is under Loft › Outside Tools › Change.

## Reference

- [`website/`](website/): a website where people generate (Path A), one page.
- [`clients/browser/`](clients/browser/): the browser client and its reference.
- [`hello/`](hello/), [`gradio-upscale/`](gradio-upscale/),
  [`nextjs-titlecards/`](nextjs-titlecards/): small working tools, one per stack.
- [`denoiser/`](denoiser/): a complete working app (Flask). `app.py`'s `run()`
  is the pattern written out step by step; `price()` is how it prices one.
- [`sandbox/`](sandbox/): the pretend Loft, and what it does and doesn't do.
- [`README.md`](README.md): every endpoint, response and refusal code.
