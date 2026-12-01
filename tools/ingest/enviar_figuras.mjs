// Envia figuras PNG (nome = sha256) para editorial/figuras/, com a sessão de um editor. Idempotente.
// Uso: RESOLVE_EDITOR_ENV=<arquivo com E2E_EMAIL_EDITOR/E2E_PASSWORD_EDITOR> node enviar_figuras.mjs <pasta> [lista.json com os sha]
import { createRequire } from "node:module";
import { readFileSync, readdirSync } from "node:fs";
const require = createRequire(new URL("../../apps/web/package.json", import.meta.url));
const { createClient } = require("@supabase/supabase-js");
const env = Object.fromEntries(readFileSync(process.env.RESOLVE_EDITOR_ENV, "utf8").trim().split("\n").map((l) => l.split(/=(.*)/s).slice(0, 2)));
const web = Object.fromEntries(readFileSync(new URL("../../apps/web/.env.local", import.meta.url), "utf8").trim().split("\n").map((l) => l.split(/=(.*)/s).slice(0, 2)));
const db = createClient(web.NEXT_PUBLIC_SUPABASE_URL, web.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY, { auth: { persistSession: false } });
const { error: le } = await db.auth.signInWithPassword({ email: env.RESOLVE_EDITOR_EMAIL ?? env.E2E_EMAIL_EDITOR, password: env.RESOLVE_EDITOR_PASSWORD ?? env.E2E_PASSWORD_EDITOR });
if (le) throw le;
const dir = process.argv[2];
const only = process.argv[3] ? new Set(JSON.parse(readFileSync(process.argv[3], "utf8"))) : null;
let sent = 0, had = 0;
for (const f of readdirSync(dir).filter((n) => n.endsWith(".png"))) {
  const sha = f.slice(0, -4);
  if (only && !only.has(sha)) continue;
  const up = await db.storage.from("editorial").upload(`figuras/${f}`, readFileSync(`${dir}/${f}`), { contentType: "image/png", upsert: false });
  if (up.error && !/exists|Duplicate/i.test(up.error.message)) throw up.error;
  up.error ? had++ : sent++;
}
console.log(`enviadas ${sent}, já existiam ${had}`);
