-- Gerado por tools/ingest/seed_edicao.py 2022 a partir de data/manifests/enem-2022.json — não editar à mão.
-- Fontes, perfil de referência (regras conferidas nas capas), aplicação regular e cadernos da edição 2022.
do $$
declare d jsonb := $j${"sources":[{"title":"Enem 2022 · Caderno de questões · Dia 1 · Caderno 1 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2022_PV_impresso_D1_CD1.pdf","edition":"2022","kind":"prova","retrieved_at":"2026-12-01T18:52:38+00:00","sha256":"4aafd3567873578507f2bd47970c71d701c3db776654188b7d597e7284303adc","bytes":7714964,"pages":32,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D1","booklet":1,"color":"Azul","variant":"padrao","application":"regular","file":"2022_PV_impresso_D1_CD1.pdf","manifest":"data/manifests/enem-2022.json"}},{"title":"Enem 2022 · Caderno de questões · Dia 2 · Caderno 7 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2022_PV_impresso_D2_CD7.pdf","edition":"2022","kind":"prova","retrieved_at":"2026-12-01T18:52:48+00:00","sha256":"ab4cdea89504ab1bfc9435addacea482417cd82e9f220abaa6a317a10bd0b0f9","bytes":6854310,"pages":32,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D2","booklet":7,"color":"Azul","variant":"padrao","application":"regular","file":"2022_PV_impresso_D2_CD7.pdf","manifest":"data/manifests/enem-2022.json"}},{"title":"Enem 2022 · Gabarito · Dia 1 · Caderno 1 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2022_GB_impresso_D1_CD1.pdf","edition":"2022","kind":"gabarito","retrieved_at":"2026-12-01T18:52:51+00:00","sha256":"023dda43b3b4e7b275d7155d9d856451dc14d607f891601c65f9a0fcc3c8ed7e","bytes":211180,"pages":1,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D1","booklet":1,"color":"Azul","variant":"padrao","application":"regular","file":"2022_GB_impresso_D1_CD1.pdf","manifest":"data/manifests/enem-2022.json"}},{"title":"Enem 2022 · Gabarito · Dia 2 · Caderno 7 (Azul)","url":"https://download.inep.gov.br/enem/provas_e_gabaritos/2022_GB_impresso_D2_CD7.pdf","edition":"2022","kind":"gabarito","retrieved_at":"2026-12-01T18:52:53+00:00","sha256":"1b4b0cd0978bfc6c862d9631c4f8a5c25091938d09acfd2bd8c8b510764cb118","bytes":210705,"pages":1,"rights":"Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.","meta":{"day_code":"D2","booklet":7,"color":"Azul","variant":"padrao","application":"regular","file":"2022_GB_impresso_D2_CD7.pdf","manifest":"data/manifests/enem-2022.json"}}],"year":2022,"profile":{"label":"Enem 2022 · aplicação regular (referência)","rules":{"source_note":"Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2022.","options_per_item":5,"days":[{"day":1,"duration_minutes":330,"start_time_local":null,"essay":true,"items":[{"area":"LC","from":1,"to":45,"foreign_language":{"from":1,"to":5,"options":["ingles","espanhol"]}},{"area":"CH","from":46,"to":90}]},{"day":2,"duration_minutes":300,"start_time_local":null,"essay":false,"items":[{"area":"CN","from":91,"to":135},{"area":"MT","from":136,"to":180}]}],"start_time_note":"Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."},"source_sha256":"4aafd3567873578507f2bd47970c71d701c3db776654188b7d597e7284303adc"},"label":"Enem 2022 · aplicação regular","manifest":"data/manifests/enem-2022.json"}$j$::jsonb; s jsonb;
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
