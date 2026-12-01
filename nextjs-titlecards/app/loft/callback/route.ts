import { redirect } from "next/navigation";
import { finishSignIn, LoftRefused } from "@/lib/loft.mjs";
import { session } from "@/lib/session";

// Loft sends the person back here after they sign in.
export async function GET(request: Request) {
  const s = await session();
  try {
    await finishSignIn(s, new URL(request.url).searchParams);
  } catch (e) {
    if (!(e instanceof LoftRefused)) throw e;
  }
  redirect("/");
}
