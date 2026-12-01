# Loft clients

One file each, no packages. Copy the one for your language into your app.

| File | For | Needs |
|---|---|---|
| [`python/loft.py`](python/loft.py) | Flask, FastAPI, Gradio, Django ... | `requests` |
| [`js/loft.mjs`](js/loft.mjs) | Next.js, Express, Remix, SvelteKit ... (server side) | Node 18+ |

Both have the same parts:

- `sign_in_url` / `signInUrl`, `finish_sign_in` / `finishSignIn`: Sign in with Loft.
- `Loft(session)`: `tokens`, `pick`, `picked`, `download`, `reserve`,
  `deliver`, `charge`, `release`, `result_url` / `resultUrl`, and a key that
  refreshes itself on a 401.
- `run(...)`: a whole paid action in one call: reserve, do the work, deliver
  the files, charge, and release if anything fails.

```python
done = Loft(session).run(project, 10, "Upscale 2x", lambda: {"files": ["out.png"]})
```

```js
const done = await new Loft(session).run({
  project, tokens: 10, description: "Upscale 2x",
  work: async () => ({ files: ["out.png"] }),
});
```

Settings come from the environment: `LOFT_URL`, `LOFT_CLIENT_ID`, `APP_URL`.
While you build, use the [sandbox](../sandbox/).
