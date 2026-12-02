"""Migração de cadastro de uma edição (fontes do caderno azul, perfil de referência, aplicação e cadernos), com as
regras da prova explícitas. Usada quando a capa não tem texto legível para o seed_edicao.py conferir.

Uso: python edicao_compacta.py <ano> <saida.sql> <minutos dia 1> <minutos dia 2>
A estrutura por dia segue o ano: até 2016, dia 1 = Humanas (1–45) e Natureza (46–90), dia 2 = Linguagens (91–135,
língua 91–95), Matemática (136–180) e redação; de 2017 em diante, dia 1 = Linguagens (língua 1–5), Humanas e redação,
dia 2 = Natureza e Matemática. As durações vêm da capa de cada caderno, conferida antes.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RIGHTS = "Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público."


def rules(year: int, d1: int, d2: int) -> dict:
    if year <= 2016:
        days = [{"day": 1, "duration_minutes": d1, "start_time_local": None, "essay": False,
                 "items": ([{"area": "CN", "from": 1, "to": 45}, {"area": "CH", "from": 46, "to": 90}] if year <= 2009
                           else [{"area": "CH", "from": 1, "to": 45}, {"area": "CN", "from": 46, "to": 90}])},
                {"day": 2, "duration_minutes": d2, "start_time_local": None, "essay": True,
                 "items": [{"area": "LC", "from": 91, "to": 135, **({} if year <= 2009 else {"foreign_language": {"from": 91, "to": 95, "options": ["ingles", "espanhol"]}})},
                           {"area": "MT", "from": 136, "to": 180}]}]
    else:
        days = [{"day": 1, "duration_minutes": d1, "start_time_local": None, "essay": True,
                 "items": [{"area": "LC", "from": 1, "to": 45, "foreign_language": {"from": 1, "to": 5, "options": ["ingles", "espanhol"]}},
                           {"area": "CH", "from": 46, "to": 90}]},
                {"day": 2, "duration_minutes": d2, "start_time_local": None, "essay": False,
                 "items": [{"area": "CN", "from": 91, "to": 135}, {"area": "MT", "from": 136, "to": 180}]}]
    return {"source_note": f"Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de {year}.",
            "options_per_item": 5, "days": days,
            "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def main() -> int:
    year, out, d1, d2 = int(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    man = f"data/manifests/enem-{year}.json"
    files = [f for f in json.loads((REPO / man).read_text())["files"] if f.get("status") == "baixado"]
    first = next(f for f in files if f["kind"] == "prova" and f["day_code"] == "D1")
    rows = ",\n    ".join(f"({q(f['url'])},{q(f['file'])},{q(f['kind'])},{q(f['day_code'])},{f['booklet']},{q(f['sha256'])},{f['bytes']},{q(f['retrieved_at'])},{f['pages']})" for f in files)
    out.write_text(f"""-- Gerado por tools/ingest/edicao_compacta.py {year} {d1} {d2}: cadastro da edição {year} (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := {q(man)};
  rules jsonb := {q(json.dumps(rules(year, d1, d2), ensure_ascii=False))}::jsonb;
  r record;
begin
  for r in select * from (values
    {rows}
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem {year} · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '{year}', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, {q(RIGHTS)},
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem {year} · aplicação regular (referência)', {year}, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = {q(first['sha256'])}
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select {year}, 'regular', 'Enem {year} · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem {year} · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = {year} and a.type = 'regular' and a.label = 'Enem {year} · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
""")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
