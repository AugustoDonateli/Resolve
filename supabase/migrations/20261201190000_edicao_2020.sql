-- Cadastro da edição 2020 (fontes oficiais do caderno azul, perfil de referência, aplicação e cadernos), no formato compacto
-- usado desde 2022. Cor conferida no gabarito oficial; duração conferida na capa (2020, dia 1: só na imagem da capa,
-- "cinco horas e trinta minutos"). Regras do perfil iguais às de 2023 (mesma estrutura da prova).
do $$
declare
  man text := 'data/manifests/enem-2020.json';
  rights text := 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.';
  base text := 'https://download.inep.gov.br/enem/provas_e_gabaritos/';
  r record;
begin
  for r in select * from (values
    ('2020_PV_impresso_D1_CD1.pdf','prova','D1',1,'ab25200a67d34c0c0be86316572d5ca5a93d7836f005fc1a90b1f195f7e5fdd2',5554330,'2026-12-01T19:49:02+00:00',32),
    ('2020_PV_impresso_D2_CD7.pdf','prova','D2',7,'f9970a82e0ee67a31ec16e2f14c99e620738b88dfe7c68484128964a5d5d69bc',6518863,'2026-12-01T19:49:12+00:00',32),
    ('2020_GB_impresso_D1_CD1.pdf','gabarito','D1',1,'18a2a04c1eecbec4f4dd77973f9ee32efe10829ebe30ca0dd9b286eb7f8672bb',129591,'2026-12-01T19:49:14+00:00',1),
    ('2020_GB_impresso_D2_CD7.pdf','gabarito','D2',7,'9535cba49109a51196de35428d4d4951888b698186117ac2e7c4691b6da6d0f0',129835,'2026-12-01T19:49:15+00:00',1)
  ) v(file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2020 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', base || r.file, '2020', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, rights,
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2020 · aplicação regular (referência)', 2020, (select id from public.matrix_versions where status = 'published' limit 1),
         jsonb_set(p.day_rules_json, '{source_note}', to_jsonb('Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2020.'::text)),
         'reference', s2.id
  from public.exam_profiles p, public.sources s2
  where p.label = 'Enem 2023 · aplicação regular (referência)' and s2.sha256 = 'ab25200a67d34c0c0be86316572d5ca5a93d7836f005fc1a90b1f195f7e5fdd2'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2020, 'regular', 'Enem 2020 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2020 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2020 and a.type = 'regular' and a.label = 'Enem 2020 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
