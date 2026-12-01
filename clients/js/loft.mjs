// Everything a JavaScript tool needs to know about Loft. Copy this file.
//
// Your tool has no accounts, billing or file storage of its own. Studios sign
// in with Loft, each run is paid for in the studio's Loft tokens, and the
// results go into the studio's Loft project.
//
//     1. Sign in with Loft     standard OAuth 2.1 + PKCE
//     2. Around each run       pick the input in Loft, reserve tokens, deliver
//                              the files, charge what it used
//
// Node 18 or newer (or any runtime with fetch, FormData and Blob), no
// packages. Server side only: the person's Loft key never goes to the browser.
//
// Settings (environment):
//     LOFT_URL         the sandbox (http://localhost:9100) unless set; https://app.loftapps.com for real
//     LOFT_CLIENT_ID   your tool's client ID, from Loft's Developers app
//     APP_URL          where your tool runs, e.g. http://localhost:3000
//
// `session` is any object you keep on the server for this person (a row in
// your database, a server-side session). This file reads and writes its
// `loft`, `loftVerifier` and `loftState` fields; save it after each call.

import { createHash, randomBytes } from "node:crypto";

const env = (name, fallback) => (process.env[name] || fallback).replace(/\/+$/, "");
// The sandbox unless told otherwise: a forgotten setting fails loudly on your
// machine instead of quietly signing people in to the real Loft.
export const loftUrl = () => env("LOFT_URL", "http://localhost:9100");
export const clientId = () => process.env.LOFT_CLIENT_ID || "";
export const appUrl = () => env("APP_URL", "http://localhost:3000");
export const redirectUri = () => appUrl() + "/loft/callback";
export const pickedUri = () => appUrl() + "/loft/picked"; // where Loft sends the person back after picking

/** Loft said no (out of tokens, over the monthly limit ...). The message is
 *  written for the person using the tool: show it as it is. */
export class LoftRefused extends Error {
  constructor(message, error = "") {
    super(message);
    this.name = "LoftRefused";
    this.error = error;
  }
}

const b64url = (buf) => buf.toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

// ── 1. Sign in with Loft ────────────────────────────────────────────────────

/** Where the "Sign in with Loft" button goes. */
export function signInUrl(session) {
  session.loftVerifier = b64url(randomBytes(48));
  session.loftState = b64url(randomBytes(16));
  const challenge = b64url(createHash("sha256").update(session.loftVerifier).digest());
  return loftUrl() + "/oauth/authorize?" + new URLSearchParams({
    response_type: "code", client_id: clientId(), redirect_uri: redirectUri(),
    code_challenge: challenge, code_challenge_method: "S256", state: session.loftState,
  });
}

/** Loft sent the person back (`params`: the callback's query, a
 *  URLSearchParams or a plain object): swap the code for their key. The
 *  answer also says where to call (api_base) and who the studio is
 *  (organization.name). */
export async function finishSignIn(session, params) {
  const get = (k) => (params.get ? params.get(k) : params[k]) || "";
  const expected = session.loftState;
  delete session.loftState;
  if (get("error") || !expected || get("state") !== expected) throw new LoftRefused("Sign-in was cancelled.");
  const verifier = session.loftVerifier;
  delete session.loftVerifier;
  session.loft = await token({
    grant_type: "authorization_code", code: get("code"), client_id: clientId(),
    redirect_uri: redirectUri(), code_verifier: verifier,
  });
  return session.loft;
}

async function token(form) {
  const r = await fetch(loftUrl() + "/oauth/token", { method: "POST", body: new URLSearchParams(form) });
  const body = await json(r);
  if (r.status >= 400 || !body.access_token) {
    throw new LoftRefused(body.error_description || "Sign-in with Loft failed.", body.error || "sign_in_failed");
  }
  return body;
}

async function json(r) {
  try {
    return await r.json();
  } catch {
    // not JSON: a proxy's error page, a timeout ...
    return { error: "unavailable", message: "Loft is unavailable. Try again shortly." };
  }
}

// ── 2. Around each run ─────────────────────────────────────────────────────

export class Loft {
  constructor(session) {
    if (!session?.loft) throw new LoftRefused("Sign in with Loft first.", "signed_out");
    this.session = session;
    this.me = session.loft; // access_token, refresh_token, api_base, organization
  }

  /** The studio's name, for "Signed in to <studio>". */
  get studio() {
    return this.me.organization?.name || "";
  }

  async call(method, path, { json: body, form, raw } = {}) {
    for (const attempt of [1, 2]) {
      const headers = { Authorization: "Bearer " + this.me.access_token };
      let payload;
      if (form) payload = await form(); // built afresh for a retry: a sent body can't be reused
      else if (body !== undefined) {
        headers["Content-Type"] = "application/json";
        payload = JSON.stringify(body);
      }
      let r;
      try {
        r = await fetch(this.me.api_base + path, { method, headers, body: payload });
      } catch {
        throw new LoftRefused("Loft is unavailable. Try again shortly.", "unavailable");
      }
      if (r.status === 401 && attempt === 1) {
        await this.refresh();
        continue;
      }
      if (raw && r.status < 400) return Buffer.from(await r.arrayBuffer());
      const out = await json(r);
      if (r.status >= 400 || out.error) throw new LoftRefused(out.message || "Loft refused", out.error || "");
      return out;
    }
  }

  async refresh() {
    try {
      Object.assign(this.me, await token({
        grant_type: "refresh_token", refresh_token: this.me.refresh_token, client_id: clientId(),
      }));
    } catch {
      throw new LoftRefused("Your Loft sign-in has expired. Sign in again.", "signed_out");
    }
    this.session.loft = this.me;
  }

  /** Tokens left this month (month_left), and the projects this person may charge. */
  tokens() {
    return this.call("GET", "/tokens");
  }

  /** Send the person to Loft to choose files from the project. You never
   *  browse their project: you get exactly what they pick, for a day.
   *  Returns the address to send their browser to. */
  async pick(project, kind, state, { multiple = false } = {}) {
    const out = await this.call("POST", "/tokens/picks", {
      json: { project, kind, state, multiple, return_to: pickedUri() },
    });
    return out.url;
  }

  /** What they chose: [{code, name, asset, ...}] (empty if they cancelled). */
  async picked(pick) {
    return (await this.call("GET", `/tokens/picks/${encodeURIComponent(pick)}`)).files;
  }

  /** A picked file's bytes (a Buffer). */
  download(code) {
    return this.call("GET", `/tokens/files/${encodeURIComponent(code)}`, { raw: true });
  }

  /** Before the work: the most this run could cost. Throws LoftRefused if the
   *  studio can't or won't pay; then do no work. Returns the hold's code. */
  async reserve(project, tokens, runId, description) {
    const out = await this.call("POST", "/tokens/holds", {
      json: { project, tokens, reference: runId, description },
    });
    return out.hold;
  }

  /** The run's results, all in one call, into the studio's project.
   *  `files`: [{name, data}] (data a Buffer, Uint8Array, Blob or string) or
   *  file paths. `inputs`: the picked files they were made from, so Loft keeps
   *  the lineage. Returns {asset_code, project, items}. */
  deliver(hold, files, note = "", inputs = []) {
    const form = async () => {
      const fd = new FormData();
      for (const f of files) {
        if (typeof f === "string") {
          const { readFile } = await import("node:fs/promises");
          const { basename } = await import("node:path");
          fd.append("files", new Blob([await readFile(f)]), basename(f));
        } else {
          fd.append("files", f.data instanceof Blob ? f.data : new Blob([f.data]), f.name);
        }
      }
      fd.append("note", note);
      for (const code of inputs) fd.append("inputs", code);
      return fd;
    };
    return this.call("POST", `/tokens/holds/${encodeURIComponent(hold)}/files`, { form });
  }

  /** What the run actually cost, at most what was reserved. */
  charge(hold, tokens, description = "") {
    return this.call("POST", `/tokens/holds/${encodeURIComponent(hold)}/charge`, { json: { tokens, description } });
  }

  /** The run failed: give everything back. Never throws, so it can't hide the
   *  error that made the run fail. */
  async release(hold, description = "") {
    try {
      return await this.call("POST", `/tokens/holds/${encodeURIComponent(hold)}/release`, { json: { description } });
    } catch {
      return null; // an unreleased hold is released by Loft after 24 hours
    }
  }

  /** The page in Loft where a delivered result is: link the person there. */
  resultUrl(project, assetCode) {
    return `${this.me.api_base.replace(/\/api\/v1$/, "")}/${project}/asset/${assetCode}`;
  }

  /** The whole run in one call: reserve, work, deliver, charge, and release if
   *  anything fails. `work()` returns {files, note?, inputs?, tokens?}
   *  (`tokens`: what it actually cost, if less than reserved).
   *  Returns {hold, charged, saved, link}. */
  async run({ project, tokens, description, work, runId = "run-" + randomBytes(6).toString("hex") }) {
    const hold = await this.reserve(project, tokens, runId, description); // Loft says yes or no BEFORE any work
    try {
      const result = await work();
      const saved = await this.deliver(hold, result.files, result.note || "", result.inputs || []);
      const charged = await this.charge(hold, result.tokens ?? tokens, description);
      return { hold, charged: charged.charged, saved, link: this.resultUrl(project, saved.asset_code) };
    } catch (e) {
      await this.release(hold, "Run failed");
      throw e;
    }
  }
}
