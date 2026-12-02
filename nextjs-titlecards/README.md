# Title Cards (Next.js)

A Next.js app (App Router, TypeScript) that makes title cards and takes Loft
tokens for them: 3 tokens a card, or 12 for four styles at once. Pick a
background from your Loft project, and the cards go back into it with the
background recorded as what they were made from.

Everything it knows about Loft is [`lib/loft.mjs`](lib/loft.mjs): no
packages, server side only.

## Run it in two minutes, no account

```sh
python3 ../sandbox/loft_sandbox.py      # a pretend Loft, in its own terminal
npm install
npm run dev
```

Open http://localhost:3000. `.env.development` already points at the
sandbox.

## Where to look

| File | What it does |
|---|---|
| `app/actions.ts` | `makeCards`: the paid action, one `new Loft(s).run({...})` |
| `app/loft/sign-in`, `app/loft/callback` | Sign in with Loft |
| `app/loft/pick`, `app/loft/picked` | the person picks a background in Loft |
| `app/page.tsx` | tokens left, projects, the form |
| `lib/session.ts` | a cookie id and the Loft key, kept on the server |
| `lib/loft.mjs` | the Loft client (copy it as it is) |

## For real

Register the tool in Loft (`https://app.loftapps.com/user/developer` →
**Register an app**) with the return address `https://<your app>/loft/callback`,
then set in `.env.local` or your host's settings:

```sh
LOFT_URL=https://app.loftapps.com
LOFT_CLIENT_ID=<client ID from Developers › your tool › Integrate>
APP_URL=https://<your app>
```

Sessions are kept in memory to keep the example short. On a serverless host
(Vercel, Netlify) memory doesn't last between requests, so keep the session
in your database or a KV store, keyed by the same cookie id, before you
deploy.
