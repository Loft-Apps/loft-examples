import { redirect } from "next/navigation";
import { signInUrl } from "@/lib/loft.mjs";
import { session } from "@/lib/session";

// The "Sign in with Loft" button links here.
export async function GET() {
  redirect(signInUrl(await session()));
}
