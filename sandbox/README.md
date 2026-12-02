# Loft sandbox

A pretend Loft on your own computer. Build and test a tool that takes Loft
tokens before you have a Loft account, a client ID or a reviewed tool.

```sh
python3 sandbox/loft_sandbox.py         # Python 3.9+, nothing to install
```

Open http://localhost:9100 and point your tool at it:

```sh
LOFT_URL=http://localhost:9100
LOFT_CLIENT_ID=my-tool                  # anything; it's how the sandbox names your tool
```

It speaks the same Sign in with Loft (OAuth 2.1 + PKCE) and token API as
`app.loftapps.com`, with the same responses, refusal codes and messages. You
get a pretend studio, **Sandbox Studio**, with two projects and some
published takes to pick (the files in `sandbox/samples`: add your own).

The sandbox page shows everything your tool does: every call, each
reservation and what it was charged or released, the files delivered into
each project and what they were made from. On that page you can also play the
studio's owner:

- set the **wallet**, the **monthly limit** and the **most per run**, to see
  `insufficient_tokens`, `monthly_limit` and `run_limit` refusals
- untick a project, to see `project_not_allowed`
- **pause** the tool for this person, to see `paused`
- **expire keys now**, to check your tool refreshes on a 401
- **sign everyone out**, to check it asks the person to sign in again

## A website (people generate with their tokens)

Point the page at it: `Loft.init({ name, server: "http://localhost:9100" })`
([clients/browser](../clients/browser/)). It registers itself, signs in, and
can list projects and models, start projects, add files, list a project's
files, generate, wait and fetch the result, with the same replies and
refusals as Loft. The generations are pretend: **Sandbox Image**, **Sandbox
Edit** (image-to-image, `input_item_codes`), **Sandbox Video** and **Sandbox
Animate** (image-to-video from a `start_image_code`, optionally to an
`end_image_code`) finish after a few seconds with a sample still or clip,
priced like real ones and rounded up to 5 tokens as Loft does (4 tokens an
image, charged 5; 6 an edit, charged 10; 4 a second of video, 8 at 1080p).
A prompt containing "fail" fails, and its tokens come back. A project name
containing "fail" is refused, as Loft refuses someone who may not start one.

Buying tokens: `loft.packs()` lists Loft's packs (`GET /api/v1/packs`) and
`loft.buy(pack)` goes to a pretend payment page: **Pay (pretend)** adds the
pack's tokens to the wallet and sends the person back to the page they came
from, as Loft's does (only to the site that sent them).

The price list (`GET /api/v1/models`, `loft.prices()`) also carries a copy
of Loft's real catalogue (`catalogue.json`, dated inside): real names,
families and prices, for building a pricing page. Only the Sandbox models
can be run here. **Website fee %** on the page adds a fee to sites that
pass a `clientId` (any id, e.g. `vendor-test`), shown on the Allow page.
**Sign everyone out** is what signing out of Loft does to a website.

Another port: `--port 9200`, then use `http://localhost:9200` wherever these
pages say 9100.

`POST /settings` changes only the fields you send (form-encoded; repeat
`project` for each project to allow): `wallet=1` sets the wallet and leaves
the rest. `paused=1` / `paused=0`, `fee_percent=20`.

For scripts and coding agents that can't click, `--auto` approves sign-ins and
picks without asking (a pick gets the first take of the kind asked for, or
the first two when the tool asked for several).

## When it works here

Register the tool in Loft (`https://app.loftapps.com/user/developer` →
**Register an app**), then change two settings:

```sh
LOFT_URL=https://app.loftapps.com
LOFT_CLIENT_ID=<the client ID from Developers › your tool › Integrate>
```

Nothing else changes. Things the sandbox doesn't do: the studio's enable page
on first sign-in (the sandbox is always enabled), budgets and allowances
(`budget`), Loft's speed limit (`too_fast`), and tool review
(`vendor_pending`). It keeps everything in memory: stopping it signs every
tool out. Delivered files are kept in a folder in your system's temp directory
(or `--delivered DIR`) until **Reset**, never in this repo.
