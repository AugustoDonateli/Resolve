#!/usr/bin/env bash
# Publica uma edição já conferida por importar_enemapi.py: figuras, questões e a parte de TRI até a migração da fonte.
# Uso: RESOLVE_EDITOR_ENV=<arquivo> bash publicar_edicao.sh <ano> <data-iso-do-download-dos-microdados> <saida-da-migracao-da-fonte>
# Depois: aplicar a migração da fonte (MCP) e rodar `tri_inep.py carregar <modelo> <anos...>`.
set -euo pipefail
y=$1; when=$2; mig=$3
carga=../../data/editorial/enem-$y-enemapi-carga.json
tmp=$(mktemp)
python3 - "$carga" "$tmp" "$y" <<'PY'
import json, sys, collections
d = json.load(open(sys.argv[1]))
json.dump(sorted({f["sha"] for q in d["questions"] for f in q["figures"]}), open(sys.argv[2], "w"))
ch = collections.defaultdict(dict)
for q in d["questions"]:
    ch[f"{q['booklet']}|{q['lang'] or '-'}"][str(q["position"])] = q["answer"]
json.dump(ch, open(f"../../data/tri/chaves-{sys.argv[3]}.json", "w"), indent=1)
print("áreas:", dict(collections.Counter(q["area"] for q in d["questions"])))
PY
node enviar_figuras.mjs raw/enemapi/$y/carga/figs "$tmp"
node carregar_enemapi.mjs "$carga" | tee -a ../../data/editorial/2026-12-01-enem$y-publicacao.log | tail -1
python3 tri_inep.py manifesto /home/user/inep/microdados_enem_$y.zip $y "$when" | tail -1
python3 tri_inep.py provas /home/user/inep/microdados_enem_$y.zip $y ../../data/tri/chaves-$y.json > /dev/null
python3 -c "import json;print(json.load(open('../../data/tri/enem-$y-provas.json'))['cadernos'])"
python3 tri_inep.py ler /home/user/inep/microdados_enem_$y.zip $y --amostra 8000 2>&1 | tail -1
python3 tri_inep.py validar $y 2>&1 | grep -o "^[A-Z][A-Z] .*erro_medio_abs': [0-9.]*"
python3 tri_inep.py fontes "$mig" $y > /dev/null && echo "fonte: $mig"
