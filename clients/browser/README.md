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
projects and files, and generate images and video with their organization's
tokens. It can't change or delete anything. What it makes goes in the
project's **Tools** library, in an asset named after the site, so the work and
its cost show in Loft like any other generation.

| Call | Returns |
|---|---|
| `Loft.init({ name, server?, redirect?, clientId? })` | the client. `redirect` defaults to the page that calls `signIn`; it must be https, or http on localhost. `clientId`: your registered id, for a site with a fee |
| `loft.ready()` | finishes a sign-in when Loft sends the person back; call it on every page |
| `loft.signedIn`, `loft.organization`, `loft.buyTokensUrl`, `loft.feePercent` | state after sign-in |
| `loft.signIn()`, `loft.signOut()` | |
| `loft.me()` | `{login, display_name, email}` |
| `loft.wallet()` | `{balance_tokens, spent_tokens}` |
| `loft.projects()` | `[{code, name}]` |
| `loft.models(project, type)` | `[{model, name, description, params, types, default, inputs}]`: `default` lists the types the project uses it for; `inputs` says what it needs ("start frame (required)") |
| `loft.generate({project, model, prompt, params, start_image_code?, end_image_code?, input_item_codes?})` | `{queue_code}`. The codes are results made earlier (`items[].code` from `wait`): a start frame to animate, images to edit |
| `loft.wait(queue_code, onProgress?)` | `{status, items: [{code, name, kind}]}`: `kind` is `image`, `video` or `audio` |
| `loft.fileUrl(item_code)` | a URL for `<img>`, `<video>` or `<audio>`, good until the page closes. To keep a result, save its item `code` and call `fileUrl` again next time |
| `loft.onChange(fn)` | calls `fn()` when the person signs in or out: here, in another tab, or by signing out of Loft |

When Loft says no (out of tokens, not allowed), calls throw a `LoftError`
whose message is written for the person: show it as it is.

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
