// Who is this: a cookie with a random id, and their Loft key kept here on the
// server. Never put the Loft key in the browser (no localStorage, no client
// components).
//
// Kept in memory to keep the example short: a real app keeps these in its
// database or Redis, keyed by the same id (and everyone is signed out when
// this process restarts). On serverless hosts (Vercel) memory doesn't last
// between requests, so use a store there from the start.

import { cookies } from "next/headers";
import { randomBytes } from "node:crypto";

export type Session = {
  loft?: { access_token: string; refresh_token: string; api_base: string; organization: { name: string } };
  project?: string;
  source?: { code: string; name: string; data: string; type: string }; // a picked image, as base64
  pickState?: string;
  message?: string;
  [key: string]: unknown;
};

const store: Map<string, Session> = ((globalThis as any).__titlecardSessions ??= new Map());

/** This person's session, or undefined (page renders can read cookies, not set them). */
export async function readSession(): Promise<Session | undefined> {
  const sid = (await cookies()).get("sid")?.value;
  return sid ? store.get(sid) : undefined;
}

/** This person's session, made if needed. Only in route handlers and server actions. */
export async function session(): Promise<Session> {
  const jar = await cookies();
  let sid = jar.get("sid")?.value;
  if (!sid || !store.has(sid)) {
    sid = randomBytes(24).toString("base64url");
    store.set(sid, {});
    jar.set("sid", sid, { httpOnly: true, sameSite: "lax", secure: process.env.APP_URL?.startsWith("https://"), path: "/" });
  }
  return store.get(sid)!;
}
