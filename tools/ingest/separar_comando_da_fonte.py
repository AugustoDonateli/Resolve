"""Separa o comando que o enem-api colou na referência do texto ("... 2018 (adaptado). A função da linguagem ...").

Uso: RESOLVE_EDITOR_EMAIL=... RESOLVE_EDITOR_PASSWORD=... python separar_comando_da_fonte.py [--dry]

Caso tratado: questão sem texto-base em que o comando tem [parágrafo do texto, fonte com referência + comando].
Vira texto-base [parágrafo, fonte só com a referência] e comando [parágrafo com o comando]. Quando a fonte traz
também um "TEXTO II" com a segunda referência, os dois textos ficam no texto-base. Alternativas repetidas no fim
do comando (" • gestão ... cultural") são cortadas. Cada questão vira versão nova por restructure_published_item
(sessão de editor), que confere que o texto não mudou e leva junto a anotação aprovada, com as evidências
recalculadas aqui (o mesmo trecho, em outro bloco ou posição).
"""
from __future__ import annotations

import json
import re
import sys

from load_editorial import Api

NOTE = "Comando separado da referência do texto (o enem-api colou os dois); texto inalterado."
YEAR_END = re.compile(r"\b(1[5-9]|20)\d\d(\s*\((adaptado|fragmento)\))?\.?\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ“\"])")
REF_START = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚ][A-ZÁÉÍÓÚ]+, [A-Z]\.)")


def split_source(t: str) -> tuple[str, str] | None:
    m = YEAR_END.search(t)
    if not m or not t[m.end():].strip():
        return None
    return t[:m.end()].rstrip(), t[m.end():].strip()


def plan(r: dict) -> tuple[list[dict], list[dict]] | None:
    cb = r["command_blocks"] or []
    if r["stimulus_blocks"] or [b.get("type") for b in cb] != ["paragraph", "source"]:
        return None
    p, s = cb
    sp = split_source(s["text"])
    if not sp:
        return None
    cit, cmd = sp
    stim = [dict(p, id="s1"), dict(s, id="s2", text=cit)]
    if cmd.startswith("TEXTO II"):
        rest = cmd[len("TEXTO II"):].strip()
        m = REF_START.search(rest)
        if not m:
            return None
        second = split_source(rest[m.end():])
        if not second:
            return None
        stim += [{"id": "s3", "type": "heading", "text": "TEXTO II"},
                 {"id": "s4", "type": "paragraph", "text": rest[:m.start()].strip()},
                 {"id": "s5", "type": "source", "text": second[0]}]
        cmd = second[1]
    if " • " in cmd:  # alternativas coladas no fim do comando; a função confere que o corte é exatamente elas
        cmd = cmd[:cmd.index(" • ")].rstrip()
    return stim, [{"id": "c1", "type": "paragraph", "text": cmd}]


def u16(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def slice16(s: str, a: int, b: int) -> str:
    return s.encode("utf-16-le")[2 * a:2 * b].decode("utf-16-le")


def remap(old_blocks: list[dict], new_blocks: list[dict], ev: dict) -> dict:
    old = {b["id"]: b.get("text") or "" for b in old_blocks}
    quote = slice16(old[ev["block_id"]], ev["start_utf16"], ev["end_utf16"])
    hits = [(b["id"], b["text"].find(quote)) for b in new_blocks if (b.get("text") or "").count(quote) == 1]
    total = sum((b.get("text") or "").count(quote) for b in new_blocks)
    if total != 1 or not hits:
        raise ValueError(f"evidência ambígua ou perdida: {quote[:60]!r}")
    bid, i = hits[0]
    t = next(b["text"] for b in new_blocks if b["id"] == bid)
    start = u16(t[:i])
    return {"old_id": ev["id"], "block_id": bid, "start_utf16": start, "end_utf16": start + u16(quote)}


def main() -> int:
    dry = "--dry" in sys.argv
    api = Api()
    rows, off = [], 0
    sel = "?select=item_version_id,area,stimulus_blocks,command_blocks,annotation_status,appearances&annulled=eq.false&order=item_version_id"
    while True:  # a API devolve no máximo 1000 linhas por consulta
        page = api.rest("GET", "study_items", query=f"{sel}&limit=1000&offset={off}")
        rows += page
        if len(page) < 1000:
            break
        off += 1000
    done = skipped = 0
    for r in rows:
        if not any(b.get("type") == "source" for b in r["command_blocks"] or []):
            continue
        ap = (r.get("appearances") or [{}])[0]
        label = f"{ap.get('year')}-{ap.get('position')}"
        pl = plan(r)
        if not pl:
            print("sem plano:", label)
            skipped += 1
            continue
        stim, cmd = pl
        evs = api.rest("GET", "evidence_annotations",
                       query=f"?item_version_id=eq.{r['item_version_id']}&target_type=eq.text&select=id,block_id,start_utf16,end_utf16")
        evidence = [remap(r["command_blocks"], stim + cmd, e) for e in evs]
        print(label, r["annotation_status"], f"{len(evidence)} evidência(s)", "|", cmd[0]["text"][:70])
        if not dry:
            api.rpc("restructure_published_item", {"p_item_version": r["item_version_id"], "p_command_blocks": cmd,
                                                   "p_stimulus_blocks": stim, "p_evidence": evidence, "p_note": NOTE})
        done += 1
    print(f"{'a reorganizar' if dry else 'reorganizadas'}: {done}; sem plano: {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
