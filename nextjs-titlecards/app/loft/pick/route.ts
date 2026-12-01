import { redirect } from "next/navigation";
import { randomBytes } from "node:crypto";
import { Loft, LoftRefused } from "@/lib/loft.mjs";
import { session } from "@/lib/session";

// Off to Loft to choose a background image from the project. The app never
// sees the rest of the project: only what the person sends.
export async function GET() {
  const s = await session();
  if (!s.loft || !s.project) redirect("/");
  s.pickState = randomBytes(16).toString("base64url");
  let url = "/";
  try {
    url = await new Loft(s).pick(s.project, "image", s.pickState);
  } catch (e) {
    if (!(e instanceof LoftRefused)) throw e;
    s.message = e.message;
  }
  redirect(url);
}
