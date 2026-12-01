-- Gerado por tools/ingest/edicao_compacta.py 2019 330 300: cadastro da edição 2019 (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := 'data/manifests/enem-2019.json';
  rules jsonb := '{"source_note": "Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2019.", "options_per_item": 5, "days": [{"day": 1, "duration_minutes": 330, "start_time_local": null, "essay": true, "items": [{"area": "LC", "from": 1, "to": 45, "foreign_language": {"from": 1, "to": 5, "options": ["ingles", "espanhol"]}}, {"area": "CH", "from": 46, "to": 90}]}, {"day": 2, "duration_minutes": 300, "start_time_local": null, "essay": false, "items": [{"area": "CN", "from": 91, "to": 135}, {"area": "MT", "from": 136, "to": 180}]}], "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}'::jsonb;
  r record;
begin
  for r in select * from (values
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2019/caderno_de_questoes_1_dia_caderno_1_azul_aplicacao_regular.pdf','caderno_de_questoes_1_dia_caderno_1_azul_aplicacao_regular.pdf','prova','D1',1,'63117da6cc5ccaffda1a44a401a63283b3e152e2d643b2b3a133ad15afa1e352',7560418,'2026-12-01T20:40:54+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2019/caderno_de_questoes_2_dia_caderno_7_azul_aplicacao_regular.pdf','caderno_de_questoes_2_dia_caderno_7_azul_aplicacao_regular.pdf','prova','D2',7,'a476882608be2bf1353af8b26c60838ac187f2d1a3653524c90de62b0372efa6',3528807,'2026-12-01T20:41:00+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2019/gabarito_1_dia_caderno_1_azul_aplicacao_regular.pdf','gabarito_1_dia_caderno_1_azul_aplicacao_regular.pdf','gabarito','D1',1,'64acd7f272276858a7baa0e5d1194c71964483afe3a258b240f535f9edb2afdc',165462,'2026-12-01T20:41:02+00:00',1),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2019/gabarito_2_dia_caderno_7_azul_aplicacao_regular.pdf','gabarito_2_dia_caderno_7_azul_aplicacao_regular.pdf','gabarito','D2',7,'f90f7be81fee2bf1648c4757c7f5361c7423bd4ea623868917ad5c9513d25644',166467,'2026-12-01T20:41:04+00:00',1)
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2019 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '2019', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.',
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2019 · aplicação regular (referência)', 2019, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = '63117da6cc5ccaffda1a44a401a63283b3e152e2d643b2b3a133ad15afa1e352'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2019, 'regular', 'Enem 2019 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2019 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2019 and a.type = 'regular' and a.label = 'Enem 2019 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
