# Loft for a website with no server

`loft.js` makes Loft the whole backend of a plain HTML site: sign-in,
credits (Loft tokens), generation and file storage. No server, no packages,
no build step. Copy the file next to your pages.

```html
<script src="loft.js"></script>
<script>
  const loft = Loft.init({ name: "My Site" });   // people see this name when they allow it
  loft.ready().then(async () => {
    if (!loft.signedIn) return loft.signIn();     // Loft's sign-in, then its Allow page

    const [project] = await loft.projects();
    const models = await loft.models(project.code, "text_to_image");
    const run = await loft.generate({ project: project.code, model: models[0].model,
                                      prompt: "Rain-slick street at dusk, wide shot" });
    const done = await loft.wait(run.queue_code);
    document.querySelector("img").src = await loft.fileUrl(done.items[0].code);
  });
</script>
```

What a site may do is fixed by Loft when the person clicks **Allow**: see their
projects and files, generate images and video with their organization's
tokens, add files (reference images) and start projects. It can't change or
delete anything. What it makes or adds goes in the project's **Tools**
library, in an asset named after the site, so the work, what it was made from
and its cost show in Loft like any other generation.

| Call | Returns |
|---|---|
| `Loft.init({ name, server?, redirect?, clientId? })` | the client. `redirect` defaults to the page that calls `signIn`; it must be https, or http on localhost. `clientId`: your registered id, for a site with a fee |
| `loft.ready()` | finishes a sign-in when Loft sends the person back; call it on every page |
| `loft.signedIn`, `loft.organization`, `loft.buyTokensUrl`, `loft.feePercent` | state after sign-in |
| `loft.packs()` | no sign-in: the token packs people can buy, `[{code, name, tokens, price: {amount_cents, currency}}]` |
| `loft.buy(pack?)` | goes to Loft's payment page for that pack (none: the person picks), for their organization; Loft takes the payment and sends them back to this page. `loft.buyUrl(pack?, returnTo?)` is the address, for a link |
| `loft.signIn()`, `loft.signOut()` | |
| `loft.me()` | `{login, display_name, email}` |
| `loft.wallet()` | `{balance_tokens, spent_tokens}` |
| `loft.projects()` | `[{code, name}]` |
| `loft.createProject(name, {description?})` | `{code, name}`; refused (403) for someone who may not make projects, or at the plan's limit |
| `loft.models(project, type)` | `[{model, name, family, description, types, params, slots, price, default, inputs}]`: `params` the settings (`{key: {title, type, values, labels, default, min, max, note, advanced}}`, `type` one of `select`, `number`, `text`, `boolean`); `slots` the file inputs (`[{role, param, required, max}]`); `price` below; `default` the types the project uses it for; `inputs` the slots in words |
| `loft.prices(type?)` | no sign-in: Loft's whole catalogue, `{models: [{model, name, family, description, types, price}], round_to}`, for a pricing page |
| `loft.priceText(price)` | `"about 4 tokens an image"`; `""` for `null` |
| `loft.addFiles(project, files, {note?, inputs?})` | uploads a FileList or File[]: `[{code, name, kind}]`, in the order given |
| `loft.items(project, {app?, mine?, kind?, limit?, offset?})` | the project's files, newest first: `[{code, name, kind, status, created_on, created_by, prompt, model}]`; `app` (default true): only what this site made or added; files the person added have no `model` |
| `loft.imageInput(model, code, role?)` | the `generate` options that put one image where the model takes it; `role` (`start_frame`, `end_frame`, `reference`) picks the slot |
| `loft.hasSlot(model, role)` | whether the model takes that input |
| `loft.generate({project, model, prompt, params, start_image_code?, end_image_code?, reference_image_codes?, input_item_codes?})` | `{queue_code}`. The codes are files made or added earlier. Loft checks the run against the listing first and refuses, naming the key to fix, a setting the model doesn't have, a value it doesn't take, an input it has no slot for, or a required input left empty |
| `loft.wait(queue_code, onProgress?)` | `{status, items: [{code, name, kind}]}`: `kind` is `image`, `video` or `audio` |
| `loft.fileUrl(item_code)` | a URL for `<img>`, `<video>` or `<audio>`, good until the page closes. To keep a result, save its item `code` and call `fileUrl` again next time |
| `loft.onChange(fn)` | calls `fn()` when the person signs in or out: here, in another tab, or by signing out of Loft |

When Loft says no (out of tokens, not allowed), calls throw a `LoftError`
whose message is written for the person: show it as it is.

**Prices.** `price` is `{per, tokens, typical, by_resolution?}` or `null`
(can't be priced ahead). `per`: `"image"`, `"second"`, `"megapixel"` or
`"run"`; `tokens`: per unit, may have a fraction; `typical`: what one run at
the default settings is charged, after rounding up to `round_to` (5), so a
4-token image is charged 5: show `typical` as "per image" if you want the
number people are actually charged; `by_resolution`: `{"720p": 4, "1080p":
8}`, tokens per unit at each resolution, when resolution sets the rate. The
prices are Loft's, without a site's fee: a site with a fee adds it
(`price × (1 + fee / 100)`, your fee as registered) if it shows prices.

## Charging a fee

Register your site in Loft's **Developers** app as *a website where people
generate*, with your fee as a percentage and your page's address as its
return address. Then give `loft.js` the id it shows you (`vendor-...`):

```js
const loft = Loft.init({ name: "My Site", clientId: "vendor-my-site",
                         redirect: "https://mysite.example/studio.html" });
```

Loft then adds your fee to every generation made through your site, shows it
on the Allow page before anyone agrees (`loft.feePercent` is what they
allowed), and pays your share out with your other earnings. Your page can't
change or skip it: Loft charges it, not your code. Raising the fee later
applies to each person only once they sign in again.

The key lives in the browser (localStorage) and refreshes itself. That is the
trade for having no server: anything on your page can use it, so keep the
page free of scripts you don't trust.
