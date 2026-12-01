-- Gerado por tools/ingest/edicao_compacta.py 2017 330 270: cadastro da edição 2017 (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := 'data/manifests/enem-2017.json';
  rules jsonb := '{"source_note": "Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2017.", "options_per_item": 5, "days": [{"day": 1, "duration_minutes": 330, "start_time_local": null, "essay": true, "items": [{"area": "LC", "from": 1, "to": 45, "foreign_language": {"from": 1, "to": 5, "options": ["ingles", "espanhol"]}}, {"area": "CH", "from": 46, "to": 90}]}, {"day": 2, "duration_minutes": 270, "start_time_local": null, "essay": false, "items": [{"area": "CN", "from": 91, "to": 135}, {"area": "MT", "from": 136, "to": 180}]}], "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}'::jsonb;
  r record;
begin
  for r in select * from (values
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2017/cad_1_prova_azul_5112017.pdf','cad_1_prova_azul_5112017.pdf','prova','D1',1,'96e8f29916a9b1be2b9759af74292e3229fe7e1e0d5d0ec7c8cccea2fd21708f',1545313,'2026-12-01T20:41:12+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2017/cad_7_prova_azul_12112017.pdf','cad_7_prova_azul_12112017.pdf','prova','D2',7,'357771b0bebf4012ffee91976f6dd2003bd7e5b1b8e9ac9386c1f67fdf42c393',1687449,'2026-12-01T20:41:15+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2017/cad_1_gabarito_azul_5112017.pdf','cad_1_gabarito_azul_5112017.pdf','gabarito','D1',1,'51524449c890ec2f1f37196b1ff3e2cbe8d5a5b13df8c75e40439d091e1ae863',197114,'2026-12-01T20:41:16+00:00',1),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2017/cad_7_gabarito_azul_12112017.pdf','cad_7_gabarito_azul_12112017.pdf','gabarito','D2',7,'e163b571c66b8b0ced90e758f1c02a2077e4cb60ec614bb9996e12e6450e1db2',197286,'2026-12-01T20:41:18+00:00',1)
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2017 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '2017', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.',
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2017 · aplicação regular (referência)', 2017, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = '96e8f29916a9b1be2b9759af74292e3229fe7e1e0d5d0ec7c8cccea2fd21708f'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2017, 'regular', 'Enem 2017 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2017 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2017 and a.type = 'regular' and a.label = 'Enem 2017 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
