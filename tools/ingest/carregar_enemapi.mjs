// Carrega a saída de importar_enemapi.py com import_official_items, em lotes, com a sessão de um editor. Idempotente.
// Uso: RESOLVE_EDITOR_ENV=<arquivo> node carregar_enemapi.mjs <carga.json> [--uma]
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const require = createRequire(new URL("../../apps/web/package.json", import.meta.url));
const { createClient } = require("@supabase/supabase-js");
const env = Object.fromEntries(readFileSync(process.env.RESOLVE_EDITOR_ENV, "utf8").trim().split("\n").map((l) => l.split(/=(.*)/s).slice(0, 2)));
const web = Object.fromEntries(readFileSync(new URL("../../apps/web/.env.local", import.meta.url), "utf8").trim().split("\n").map((l) => l.split(/=(.*)/s).slice(0, 2)));
const db = createClient(web.NEXT_PUBLIC_SUPABASE_URL, web.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY, { auth: { persistSession: false } });
const { error: le } = await db.auth.signInWithPassword({ email: env.RESOLVE_EDITOR_EMAIL ?? env.E2E_EMAIL_EDITOR, password: env.RESOLVE_EDITOR_PASSWORD ?? env.E2E_PASSWORD_EDITOR });
if (le) throw le;
const carga = JSON.parse(readFileSync(process.argv[2], "utf8"));
const qs = process.argv.includes("--uma") ? carga.questions.slice(0, 1) : carga.questions;
let n = 0;
for (let i = 0; i < qs.length; i += 25) {
  const { data, error } = await db.rpc("import_official_items", { p_year: carga.year, p_note: carga.note, p_questions: qs.slice(i, i + 25) });
  if (error) throw new Error(`lote ${i / 25 + 1}: ${error.message} ${error.hint ?? ""}`);
  n += data.length;
  console.log(`lote ${i / 25 + 1}: ${data.length} publicadas`);
}
console.log(`total publicadas: ${n} de ${qs.length} (as demais já estavam no banco)`);
