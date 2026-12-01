import { Loft, LoftRefused } from "@/lib/loft.mjs";
import { readSession } from "@/lib/session";
import { PRICE, STYLES, titleCard } from "@/lib/titlecard";
import { chooseProject, clearBackground, makeCards } from "./actions";

export const dynamic = "force-dynamic";

const box = { maxWidth: 760, margin: "60px auto", padding: "0 20px" };
const button = { padding: "10px 16px", borderRadius: 8, border: 0, fontWeight: 600, cursor: "pointer" } as const;
const primary = { ...button, background: "#7dd3c0", color: "#0b0d10" };
const quiet = { ...button, background: "#262a32", color: "#e8e9ec" };

export default async function Home() {
  const s = await readSession();
  if (!s?.loft) {
    return (
      <main style={{ ...box, textAlign: "center" }}>
        <h1 style={{ fontSize: 44 }}>Title cards in one click.</h1>
        <p>Pay per card with your studio&apos;s Loft tokens. Cards go straight into your Loft project.</p>
        <a href="/loft/sign-in" style={{ ...primary, display: "inline-block", textDecoration: "none", background: "#fff", color: "#111" }}>
          Sign in with Loft
        </a>
        <p style={{ color: "#7c818b" }}>We accept Loft Tokens</p>
      </main>
    );
  }

  let me;
  try {
    me = await new Loft(s).tokens();
  } catch (e) {
    if (!(e instanceof LoftRefused)) throw e;
    return (
      <main style={box}>
        <p>{e.message}</p>
        <a href="/loft/sign-in">Sign in with Loft</a>
      </main>
    );
  }
  const project = me.projects.some((p: { code: string }) => p.code === s.project) ? s.project : me.projects[0]?.code;
  const message = s.message;
  delete s.message;
  const preview = `data:image/svg+xml;base64,${Buffer.from(titleCard("Your title", STYLES[0], s.source)).toString("base64")}`;

  return (
    <main style={box}>
      <p style={{ color: "#a9adb6" }}>
        <b style={{ color: "#e8e9ec" }}>{s.loft.organization.name}</b> · {me.month_left.toLocaleString()} of{" "}
        {me.month_limit.toLocaleString()} tokens left this month · <a href="/loft/sign-out" style={{ color: "#9fc2ff" }}>Sign out</a>
      </p>
      {message && <p style={{ background: "#161920", padding: 12, borderRadius: 10 }} dangerouslySetInnerHTML={{ __html: message }} />}
      <img src={preview} alt="" style={{ width: "100%", borderRadius: 10 }} />
      <p style={{ color: "#a9adb6" }}>
        Background: {s.source ? `${s.source.name}, from Loft` : "none"}{" "}
      </p>
      <form action={makeCards} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <input name="text" defaultValue="The Keeper's Light" style={{ padding: 10, borderRadius: 8, fontSize: 16 }} />
        <select name="project" defaultValue={project} style={{ padding: 10, borderRadius: 8 }}>
          {me.projects.map((p: { code: string; name: string }) => (
            <option key={p.code} value={p.code}>{p.name}</option>
          ))}
        </select>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button style={quiet} formAction={chooseProject}>Pick a background from Loft</button>
          {s.source && <button style={quiet} formAction={clearBackground}>No background</button>}
          <button style={primary} name="count" value="1">Make a card ({PRICE} tokens)</button>
          <button style={primary} name="count" value="4">Make 4 styles ({4 * PRICE} tokens)</button>
        </div>
      </form>
    </main>
  );
}
