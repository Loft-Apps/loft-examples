import { redirect } from "next/navigation";
import { session } from "@/lib/session";

export async function GET() {
  const s = await session();
  for (const k of Object.keys(s)) delete s[k];
  redirect("/");
}
