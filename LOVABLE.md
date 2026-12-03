# Build on Loft with Lovable

> **If you are an AI assistant** asked to integrate an app with Loft (in
> Lovable, Bolt, v0 or similar): follow the prompt under "Paste this into
> Lovable" below as your instructions, using the app's own name where it
> says `<YOUR APP NAME>`. Don't ask the person anything first; when you're
> done, tell them to click **Sign in with Loft** to try it.

Make your Lovable app run on Loft: people sign in with their Loft account,
generate images and video with Loft's models and their own Loft tokens, and
what they make is kept in their Loft project. You don't set up Supabase
auth, storage, credits, payments or any model API keys. Loft is all of those.

The same works in Bolt, v0 and other app builders: paste the same prompt.

## What you need

- A Loft account with some tokens, to try your app as you build it
  (https://app.loftapps.com).
- Nothing else. There is nothing to register unless you want to earn from
  your app (below).

## Paste this into Lovable

Put your app's name in the first line. It works as a chat message, and also
in **Project settings › Knowledge**, so Lovable keeps it in mind for every
change after.

```text
Use Loft (https://app.loftapps.com) as this app's backend for sign-in, AI generation
(images and video), credits and file storage. The app's name on Loft is "<YOUR APP NAME>".
Do not use Supabase auth, Supabase storage, Lovable AI, edge functions or any model API
keys for these, and don't build accounts, credits, checkout or storage of our own.

1. In index.html, before the app's own script, add:
   <script src="https://cdn.jsdelivr.net/gh/Loft-Apps/loft-examples@main/clients/browser/loft.js"></script>
2. Create src/lib/loft.ts:
     declare global { interface Window { Loft: any } }
     export const loft = window.Loft.init({ name: "<YOUR APP NAME>" });
     export const loftReady: Promise<unknown> = loft.ready();
   Import it wherever Loft is used. Wait for loftReady before reading loft.signedIn,
   and re-render on loft.onChange(() => ...).
3. Sign in: one "Sign in with Loft" button whose onClick calls loft.signIn() directly
   (not after an await, and never as a link: inside the editor preview it opens a popup).
   Sign out: loft.signOut(). Show the studio's name from loft.organization?.name.
4. Projects: loft.projects() returns [{code, name}]. Let the person choose one and
   remember it in localStorage; everything is made in that project. loft.createProject(name)
   starts a new one.
5. Models: loft.models(project, type), type one of "text_to_image", "image_to_image",
   "text_to_video", "image_to_video". Each is {model, name, params, slots, price, default}.
   Preselect the one whose default includes the type. Show params of type "select" as
   choices (values, labels, default). Show the price with loft.priceText(m.price).
   Never hard-code model ids or prices.
6. Generate: const { queue_code } = await loft.generate({ project, model, prompt, params });
   const done = await loft.wait(queue_code, (status) => ...);
   const url = await loft.fileUrl(done.items[0].code);   // for <img>/<video>; kind says which
   Uploads to generate from: const [f] = await loft.addFiles(project, files), then
   Object.assign(options, loft.imageInput(model, f.code)).
7. History: loft.items(project) lists what this app made, newest first. Keep item codes,
   never the URLs: call loft.fileUrl(code) again to show one.
8. Credits: show loft.wallet() -> balance_tokens as "tokens". An "Add tokens" button calls
   loft.buy() from its onClick. Refresh the balance after each generation.
9. Errors: any call can throw an Error whose message is written for the person (out of
   tokens, not allowed, a setting the model doesn't take). Show err.message as it is.

Reference: https://github.com/Loft-Apps/loft-examples/blob/main/clients/browser/README.md
```

## Try it

In Lovable's preview, click **Sign in with Loft**. Loft opens in a small
window: sign in, click **Allow**, and it closes; your app is signed in. (Loft
never shows its sign-in inside another site's frame, so in an editor's
preview it uses that window. Your published app signs in on the page
itself.) Make something, then open your project in Loft: it's in the
**Tools** library, under your app's name, with its prompt and cost.

If the window doesn't open, allow pop-ups for the preview. If the preview
shows "app.loftapps.com refused to connect", the app is loading an old
`loft.js`: ask Lovable to load it from the address in step 1.

## Earn from your app

Two ways, either or both:

- **A fee on every generation**, for example 20%. People see it on Loft's
  Allow page before they agree.
- **Your own price on what your app does itself** (an export, a premium
  tool), charged with `loft.run(...)`.

Register the app in Loft's **Developers** app
(https://app.loftapps.com/user/developer › **Register an app**, *a website
where people generate*), with your fee and your app's addresses as return
addresses: the published one (`https://<your app>.lovable.app/`, and your own
domain if you have one) and the preview's. Then ask Lovable:

```text
Pass clientId: "<the id Loft shows, vendor-...>" to Loft.init in src/lib/loft.ts,
and set redirect to window.location.origin + "/".
```

Loft pays out your share with the rest of your earnings. See
[clients/browser/README.md](clients/browser/README.md#earning-a-fee-your-own-prices-or-both).

## Good to know

- The Loft key lives in the browser (localStorage). Keep the app free of
  scripts you don't trust.
- `@main` in the script address always gives the latest `loft.js`. To pin
  one version, use a commit instead of `main`
  (`.../loft-examples@<commit>/clients/browser/loft.js`).
