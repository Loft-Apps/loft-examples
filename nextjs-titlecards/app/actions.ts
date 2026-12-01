"use server";

import { redirect } from "next/navigation";
import { Loft, LoftRefused } from "@/lib/loft.mjs";
import { session } from "@/lib/session";
import { PRICE, STYLES, titleCard } from "@/lib/titlecard";



/** The paid action: make 1 or 4 title cards. Loft.run() reserves first (Loft
 *  says yes or no before any work), delivers the cards into the studio's
 *  project, charges, and gives the tokens back if anything fails. */
export async function makeCards(form: FormData) {
  const s = await session();
  if (!s.loft) redirect("/");
  const text = String(form.get("text") || "Untitled").slice(0, 80);
  const count = form.get("count") === "4" ? 4 : 1;
  s.project = String(form.get("project") || s.project || "");
  const source = s.source;
  try {
    const done = await new Loft(s).run({
      project: s.project,
      tokens: count * PRICE,
      description: count === 1 ? "Title card" : `${count} title cards`,
      work: async () => ({
        files: STYLES.slice(0, count).map((style) => ({
          name: `title-card-${style.name}.svg`,
          data: titleCard(text, style, source),
        })),
        note: `Title card: ${text}`,
        inputs: source ? [source.code] : [], // what it was made from, so Loft keeps the lineage
      }),
    });
    s.message = `Done: charged ${done.charged} tokens. <a href="${done.link}">See ${count === 1 ? "it" : "them"} in Loft</a>`;
  } catch (e) {
    if (!(e instanceof LoftRefused)) throw e;
    s.message = `<b>Loft said no.</b> ${e.message.replace(/</g, "&lt;")}`; // show Loft's message as it is
  }
  redirect("/");
}

export async function chooseProject(form: FormData) {
  const s = await session();
  s.project = String(form.get("project") || "");
  redirect("/loft/pick");
}

export async function clearBackground() {
  const s = await session();
  delete s.source;
  redirect("/");
}
