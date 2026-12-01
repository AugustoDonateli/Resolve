-- Cadastro da edição 2021 (fontes oficiais do caderno azul, perfil de referência, aplicação e cadernos), no formato compacto
-- usado desde 2022. Cor conferida no gabarito oficial; duração conferida na capa (2020, dia 1: só na imagem da capa,
-- "cinco horas e trinta minutos"). Regras do perfil iguais às de 2023 (mesma estrutura da prova).
do $$
declare
  man text := 'data/manifests/enem-2021.json';
  rights text := 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.';
  base text := 'https://download.inep.gov.br/enem/provas_e_gabaritos/';
  r record;
begin
  for r in select * from (values
    ('2021_PV_impresso_D1_CD1.pdf','prova','D1',1,'387bfbd3c30074f595b59e404fc11619c5fdf0dec1d712520e9eb931bf348599',2254970,'2026-12-01T19:48:43+00:00',32),
    ('2021_PV_impresso_D2_CD7.pdf','prova','D2',7,'887b2a10ebb163f0c40db2ab4f67a5a4b5959ceb74ce7273466a755b8e55f540',1354632,'2026-12-01T19:48:48+00:00',32),
    ('2021_GB_impresso_D1_CD1.pdf','gabarito','D1',1,'b9d1a2cca6ba38dbac52e437371af2557173d38bfe0d0cbc948b1060547eead4',224151,'2026-12-01T19:48:51+00:00',1),
    ('2021_GB_impresso_D2_CD7.pdf','gabarito','D2',7,'c78b77767c239fb93350f502f2f9f83bcadc7ae467d77b0a6cd887de8b5f4cc7',224392,'2026-12-01T19:48:52+00:00',1)
  ) v(file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2021 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', base || r.file, '2021', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, rights,
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2021 · aplicação regular (referência)', 2021, (select id from public.matrix_versions where status = 'published' limit 1),
         jsonb_set(p.day_rules_json, '{source_note}', to_jsonb('Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2021.'::text)),
         'reference', s2.id
  from public.exam_profiles p, public.sources s2
  where p.label = 'Enem 2023 · aplicação regular (referência)' and s2.sha256 = '387bfbd3c30074f595b59e404fc11619c5fdf0dec1d712520e9eb931bf348599'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2021, 'regular', 'Enem 2021 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2021 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2021 and a.type = 'regular' and a.label = 'Enem 2021 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
