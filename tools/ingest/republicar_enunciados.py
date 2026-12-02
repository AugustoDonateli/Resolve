"""Recupera do PDF o enunciado das questões retiradas por falta dele e republica as que passam na checagem.

Uso: RESOLVE_EDITOR_EMAIL=... RESOLVE_EDITOR_PASSWORD=... python republicar_enunciados.py <lista.json> [--dry]
<lista.json>: [[ano, posição, ...], ...] (as retiradas). Registro em data/editorial/2026-12-01-enunciados-recuperados.json.
"""
import json
import sys
from pathlib import Path

import importar_enemapi as m
import recuperar_enunciado as r
from load_editorial import Api

NOTE = "Enunciado recuperado do texto do PDF oficial do Inep (o enem-api trazia só o comando ou só a imagem); figuras mantidas."


def main() -> int:
    dry = "--dry" in sys.argv
    todo = json.loads(Path(sys.argv[1]).read_text())
    api = Api()
    log, idx = [], {}
    for y, pos, *_ in todo:
        day = 1 if pos <= 90 else 2
        man = json.loads((m.REPO / "data" / "manifests" / f"enem-{y}.json").read_text())
        f = next(x for x in man["files"] if x["kind"] == "prova" and int(x["day_code"][1]) == day)
        path = str(m.ROOT / "raw" / f"enem-{y}" / f["file"])
        if path not in idx:
            m.REGION_TEXT.clear()
            idx[path] = m.pdf_index(Path(path))[1]
        d = json.loads((m.ROOT / "raw" / "enemapi" / str(y) / "questions" / str(pos) / "details.json").read_text())
        has_fig = bool(d.get("files")) or "![" in (d.get("context") or "")
        blocks, why = r.recover(y, day, f["booklet"], pos, d.get("alternativesIntroduction") or "", path, idx[path].get(pos, 0), has_fig)
        row = {"ano": y, "posicao": pos, "resultado": why}
        if blocks:
            got = api.rest("GET", "booklet_items", query=(f"?select=item_versions!inner(id,review_status),booklets!inner(booklet_number,applications!inner(year))"
                                                          f"&booklets.applications.year=eq.{y}&booklets.booklet_number=eq.{f['booklet']}&position=eq.{pos}&foreign_language=is.null"))
            retired = [g["item_versions"]["id"] for g in got if g["item_versions"]["review_status"] == "retired"]
            if len(retired) != 1:
                row["resultado"] = "versão retirada não achada"
            else:
                row["texto"] = blocks[0]["text"][:200]
                if not dry:
                    row["nova_versao"] = api.rpc("republish_with_stimulus", {"p_item_version": retired[0], "p_text_blocks": blocks, "p_note": NOTE})
        log.append(row)
    ok = [x for x in log if x["resultado"] == "ok"]
    print(f"{len(todo)} retiradas; recuperadas: {len(ok)}")
    from collections import Counter
    print(Counter(x["resultado"] for x in log).most_common())
    if not dry:
        (m.REPO / "data" / "editorial" / "2026-12-01-enunciados-recuperados.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    else:
        Path("/tmp/claude-0/-home-user-Resolve/8af7aac1-5545-51e1-bc81-f3299c2829b3/scratchpad/recup-dry.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
