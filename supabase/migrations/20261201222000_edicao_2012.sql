-- Gerado por tools/ingest/edicao_compacta.py 2012 270 330: cadastro da edição 2012 (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := 'data/manifests/enem-2012.json';
  rules jsonb := '{"source_note": "Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2012.", "options_per_item": 5, "days": [{"day": 1, "duration_minutes": 270, "start_time_local": null, "essay": false, "items": [{"area": "CH", "from": 1, "to": 45}, {"area": "CN", "from": 46, "to": 90}]}, {"day": 2, "duration_minutes": 330, "start_time_local": null, "essay": true, "items": [{"area": "LC", "from": 91, "to": 135, "foreign_language": {"from": 91, "to": 95, "options": ["ingles", "espanhol"]}}, {"area": "MT", "from": 136, "to": 180}]}], "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}'::jsonb;
  r record;
begin
  for r in select * from (values
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2012/caderno_enem2012_sab_azul.pdf','caderno_enem2012_sab_azul.pdf','prova','D1',1,'4ec3b666f399b3b20ed05d25b764f5dd97f11559fe62a92b324707b8ea415f7b',1922670,'2026-12-01T22:16:37+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2012/caderno_enem2012_dom_azul.pdf','caderno_enem2012_dom_azul.pdf','prova','D2',7,'3c7822668a69ec3d5adb3067a5ca4ef92a246df4a0efde43f0ce1db17113c400',2784958,'2026-12-01T22:16:41+00:00',32)
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2012 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '2012', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.',
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2012 · aplicação regular (referência)', 2012, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = '4ec3b666f399b3b20ed05d25b764f5dd97f11559fe62a92b324707b8ea415f7b'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2012, 'regular', 'Enem 2012 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2012 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2012 and a.type = 'regular' and a.label = 'Enem 2012 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
