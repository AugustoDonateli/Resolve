"""Aplica o reflow (quebra de linha do PDF × verso; referência como fonte) às questões importadas já publicadas.

Uso: RESOLVE_EDITOR_EMAIL=... RESOLVE_EDITOR_PASSWORD=... python reflow_publicadas.py [--dry]
Só mexe em versões com anotação pendente (as importadas pelo enem-api); cada correção é uma versão nova pela
função correct_published_item (sessão de editor), que leva junto posição nos cadernos e letras impressas.
"""
import json
import sys

from importar_enemapi import reflow_blocks
from load_editorial import Api

NOTE = "Texto reorganizado: quebras de linha do PDF juntadas em parágrafo corrido (versos mantidos) e referência separada como fonte."


def main() -> int:
    dry = "--dry" in sys.argv
    api = Api()
    rows, off = [], 0
    while True:  # a API devolve no máximo 1000 linhas por consulta
        page = api.rest("GET", "study_items", query=f"?annotation_status=eq.pendentes&select=item_version_id,stimulus_blocks,command_blocks,alternatives&order=item_version_id&limit=1000&offset={off}")
        rows += page
        if len(page) < 1000:
            break
        off += 1000
    changed = 0
    for r in rows:
        stim = r["stimulus_blocks"] or []
        new_stim = reflow_blocks(stim)
        new_cmd = reflow_blocks(r["command_blocks"])
        alts = {a["key"]: reflow_blocks(a["content_blocks"]) for a in r["alternatives"] if reflow_blocks(a["content_blocks"]) != a["content_blocks"]}
        if new_stim == stim and new_cmd == r["command_blocks"] and not alts:
            continue
        changed += 1
        if dry:
            continue
        api.rpc("correct_published_item", {"p_item_version": r["item_version_id"], "p_alternatives": alts or {},
                                           "p_command_blocks": new_cmd if new_cmd != r["command_blocks"] else None,
                                           "p_stimulus_blocks": new_stim if new_stim != stim else None, "p_note": NOTE})
    print(f"{len(rows)} questões importadas; {'a corrigir' if dry else 'corrigidas'}: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
