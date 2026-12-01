-- Gerado por tools/ingest/edicao_compacta.py 2018 330 300: cadastro da edição 2018 (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := 'data/manifests/enem-2018.json';
  rules jsonb := '{"source_note": "Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2018.", "options_per_item": 5, "days": [{"day": 1, "duration_minutes": 330, "start_time_local": null, "essay": true, "items": [{"area": "LC", "from": 1, "to": 45, "foreign_language": {"from": 1, "to": 5, "options": ["ingles", "espanhol"]}}, {"area": "CH", "from": 46, "to": 90}]}, {"day": 2, "duration_minutes": 300, "start_time_local": null, "essay": false, "items": [{"area": "CN", "from": 91, "to": 135}, {"area": "MT", "from": 136, "to": 180}]}], "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}'::jsonb;
  r record;
begin
  for r in select * from (values
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2018/1DIA_01_AZUL_BAIXA.pdf','1DIA_01_AZUL_BAIXA.pdf','prova','D1',1,'5ee5ee4289901a95d0790d4816632660618ff373748b37c9bd44417ee494e64a',1826209,'2026-12-01T20:41:07+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2018/2DIA_07_AZUL_BAIXA.pdf','2DIA_07_AZUL_BAIXA.pdf','prova','D2',7,'cfca731b6655487b52e870ede46b227810534d01efc9c8295a03af809e02c7d8',725679,'2026-12-01T20:41:09+00:00',32)
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2018 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '2018', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.',
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2018 · aplicação regular (referência)', 2018, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = '5ee5ee4289901a95d0790d4816632660618ff373748b37c9bd44417ee494e64a'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2018, 'regular', 'Enem 2018 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2018 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2018 and a.type = 'regular' and a.label = 'Enem 2018 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
