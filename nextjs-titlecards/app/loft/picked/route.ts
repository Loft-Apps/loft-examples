import { redirect } from "next/navigation";
import { Loft } from "@/lib/loft.mjs";
import { session } from "@/lib/session";

const TYPES: Record<string, string> = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", gif: "image/gif" };

// Back from Loft with what they chose.
export async function GET(request: Request) {
  const s = await session();
  const q = new URL(request.url).searchParams;
  const expected = s.pickState;
  delete s.pickState;
  if (!s.loft || !expected || q.get("state") !== expected || q.get("error")) redirect("/");
  const loft = new Loft(s);
  const [file] = await loft.picked(q.get("pick") || "");
  if (file) {
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    if (TYPES[ext]) {
      const data = (await loft.download(file.code)).toString("base64");
      s.source = { code: file.code, name: file.name, data, type: TYPES[ext] };
    } else {
      s.message = `${file.name} can't be a background (PNG, JPEG, WebP or GIF).`;
    }
  }
  redirect("/");
}
