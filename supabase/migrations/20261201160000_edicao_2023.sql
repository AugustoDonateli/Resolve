-- Gerado por tools/ingest/seed_edicao.py 2023 a partir de data/manifests/enem-2023.json — não editar à mão.
-- Fontes, perfil de referência (regras conferidas nas capas), aplicação regular e cadernos da edição 2023.
do $$
declare d jsonb := $j${"sources":[{"title":"Enem 2023 · Caderno de questões · Dia 1 · Caderno 1 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2023_PV_impresso_D1_CD1.pdf","edition":"2023","kind":"prova","retrieved_at":"2026-12-01T15:58:57+00:00","sha256":"8f0f7ff3ae3bdf64754fdc48d7c79bad696b053f80d3083373580dc48b484fc8","bytes":6977304,"pages":32,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D1","booklet":1,"color":"Azul","variant":"padrao","application":"regular","file":"2023_PV_impresso_D1_CD1.pdf","manifest":"data/manifests/enem-2023.json"}},{"title":"Enem 2023 · Caderno de questões · Dia 2 · Caderno 7 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2023_PV_impresso_D2_CD7.pdf","edition":"2023","kind":"prova","retrieved_at":"2026-12-01T15:59:04+00:00","sha256":"49e7ad9d0ab25710f6e5c4c3296fc40b63d86a3a87d5f25d83e8ecc81b98415b","bytes":3753721,"pages":32,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D2","booklet":7,"color":"Azul","variant":"padrao","application":"regular","file":"2023_PV_impresso_D2_CD7.pdf","manifest":"data/manifests/enem-2023.json"}},{"title":"Enem 2023 · Gabarito · Dia 1 · Caderno 1 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2023_GB_impresso_D1_CD1.pdf","edition":"2023","kind":"gabarito","retrieved_at":"2026-12-01T15:59:06+00:00","sha256":"d01f0ca9e0855b69428cf0942585259d046a2d63706568fa73a1efefb760d5c1","bytes":592479,"pages":1,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D1","booklet":1,"color":"Azul","variant":"padrao","application":"regular","file":"2023_GB_impresso_D1_CD1.pdf","manifest":"data/manifests/enem-2023.json"}},{"title":"Enem 2023 · Gabarito · Dia 2 · Caderno 7 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2023_GB_impresso_D2_CD7.pdf","edition":"2023","kind":"gabarito","retrieved_at":"2026-12-01T15:59:11+00:00","sha256":"cf40c0c8b19145440132673b11ec682ceef2e047eb1cfa1a2f19a0f908c12410","bytes":592375,"pages":1,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D2","booklet":7,"color":"Azul","variant":"padrao","application":"regular","file":"2023_GB_impresso_D2_CD7.pdf","manifest":"data/manifests/enem-2023.json"}}],"year":2023,"profile":{"label":"Enem 2023 · aplicação regular (referência)","rules":{"source_note":"Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2023.","options_per_item":5,"days":[{"day":1,"duration_minutes":330,"start_time_local":null,"essay":true,"items":[{"area":"LC","from":1,"to":45,"foreign_language":{"from":1,"to":5,"options":["ingles","espanhol"]}},{"area":"CH","from":46,"to":90}]},{"day":2,"duration_minutes":300,"start_time_local":null,"essay":false,"items":[{"area":"CN","from":91,"to":135},{"area":"MT","from":136,"to":180}]}],"start_time_note":"Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."},"source_sha256":"8f0f7ff3ae3bdf64754fdc48d7c79bad696b053f80d3083373580dc48b484fc8"},"label":"Enem 2023 · aplicação regular","manifest":"data/manifests/enem-2023.json"}$j$::jsonb; s jsonb;
begin
  for s in select * from jsonb_array_elements(d->'sources') loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (s->>'title', 'Inep/MEC', s->>'url', s->>'edition', s->>'kind', (s->>'retrieved_at')::timestamptz, s->>'sha256',
            (s->>'bytes')::bigint, (s->>'pages')::int, s->>'rights', s->'meta')
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select d->'profile'->>'label', (d->>'year')::smallint, (select id from public.matrix_versions where status = 'published' limit 1),
         d->'profile'->'rules', 'reference', s2.id
  from public.sources s2 where s2.sha256 = d->'profile'->>'source_sha256'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select (d->>'year')::smallint, 'regular', d->>'label', p.id from public.exam_profiles p where p.label = d->'profile'->>'label'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, s1.metadata->>'color',
         s1.metadata->>'variant', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = (d->>'year')::smallint and a.type = 'regular' and a.label = d->>'label'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = s1.metadata->>'manifest'
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = d->>'manifest'
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
