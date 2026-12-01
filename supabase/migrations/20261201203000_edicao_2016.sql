-- Gerado por tools/ingest/edicao_compacta.py 2016 270 330: cadastro da edição 2016 (caderno azul de cada dia).
-- Cor e duração conferidas na capa de cada caderno; regras da prova explícitas para o ano.
do $$
declare
  man text := 'data/manifests/enem-2016.json';
  rules jsonb := '{"source_note": "Instruções da capa do Caderno 1 (dia 1) e do Caderno 7 (dia 2) da aplicação regular de 2016.", "options_per_item": 5, "days": [{"day": 1, "duration_minutes": 270, "start_time_local": null, "essay": false, "items": [{"area": "CH", "from": 1, "to": 45}, {"area": "CN", "from": 46, "to": 90}]}, {"day": 2, "duration_minutes": 330, "start_time_local": null, "essay": true, "items": [{"area": "LC", "from": 91, "to": 135, "foreign_language": {"from": 91, "to": 95, "options": ["ingles", "espanhol"]}}, {"area": "MT", "from": 136, "to": 180}]}], "start_time_note": "Horário de início não consta no caderno; registrar com fonte oficial antes de usar no Dia D."}'::jsonb;
  r record;
begin
  for r in select * from (values
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2016/CAD_ENEM_2016_DIA_1_01_AZUL.pdf','CAD_ENEM_2016_DIA_1_01_AZUL.pdf','prova','D1',1,'557d1a5d7fe569a483c6a6a78df4d27c720c244848940878a8871b5333e61e69',1680751,'2026-12-01T20:41:22+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/provas/2016/CAD_ENEM_2016_DIA_2_07_AZUL.pdf','CAD_ENEM_2016_DIA_2_07_AZUL.pdf','prova','D2',7,'4323baa29921a653c036d8a58f626eeb7c98a76e41433eff18203d90d3ba56aa',1062141,'2026-12-01T20:41:25+00:00',32),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2016/GAB_ENEM_2016_DIA_1_01_AZUL.pdf','GAB_ENEM_2016_DIA_1_01_AZUL.pdf','gabarito','D1',1,'67f330f99e7106ba78737a6ea963c5b27d0635530b9e22778a4660064447505f',129607,'2026-12-01T20:41:26+00:00',1),
    ('https://download.inep.gov.br/educacao_basica/enem/gabaritos/2016/GAB_ENEM_2016_DIA_2_07_AZUL.pdf','GAB_ENEM_2016_DIA_2_07_AZUL.pdf','gabarito','D2',7,'67557d0c2c7fd2a6ecb27184f97bca5e2b478aa5d578e3e1338aca2038910052',131802,'2026-12-01T20:41:27+00:00',1)
  ) v(url, file, kind, day_code, booklet, sha, bytes, ret, pages) loop
    insert into public.sources (title, institution, url, edition, kind, retrieved_at, sha256, bytes, pages, rights_status, metadata)
    values (format('Enem 2016 · %s · %s · Caderno %s (Azul)', case when r.kind = 'prova' then 'Caderno de questões' else 'Gabarito' end, replace(r.day_code, 'D', 'Dia '), r.booklet),
            'Inep/MEC', r.url, '2016', r.kind, r.ret::timestamptz, r.sha, r.bytes, r.pages, 'Publicação do Inep; reprodução permitida com citação da fonte. Uso no Resolve: estudo pessoal; republicação ampla a revisar antes de abrir ao público.',
            jsonb_build_object('day_code', r.day_code, 'booklet', r.booklet, 'color', 'Azul', 'variant', 'padrao', 'application', 'regular', 'file', r.file, 'manifest', man))
    on conflict (url, sha256) do nothing;
  end loop;
  insert into public.exam_profiles (label, target_year, matrix_version_id, day_rules_json, status, source_id)
  select 'Enem 2016 · aplicação regular (referência)', 2016, (select id from public.matrix_versions where status = 'published' limit 1), rules, 'reference', s2.id
  from public.sources s2 where s2.sha256 = '557d1a5d7fe569a483c6a6a78df4d27c720c244848940878a8871b5333e61e69'
  on conflict (label) do nothing;
  insert into public.applications (year, type, label, profile_id)
  select 2016, 'regular', 'Enem 2016 · aplicação regular', p.id from public.exam_profiles p where p.label = 'Enem 2016 · aplicação regular (referência)'
  on conflict (year, type, label) do nothing;
  insert into public.booklets (application_id, day, booklet_number, color, variant, source_id, answer_key_source_id)
  select a.id, substr(s1.metadata->>'day_code', 2)::smallint, (s1.metadata->>'booklet')::smallint, 'Azul', 'padrao', s1.id, g.id
  from public.sources s1
  join public.applications a on a.year = 2016 and a.type = 'regular' and a.label = 'Enem 2016 · aplicação regular'
  left join public.sources g on g.kind = 'gabarito' and g.metadata->>'manifest' = man
    and g.metadata->>'day_code' = s1.metadata->>'day_code' and g.metadata->>'booklet' = s1.metadata->>'booklet'
  where s1.kind = 'prova' and s1.metadata->>'manifest' = man
  on conflict (application_id, day, booklet_number, variant) do nothing;
end $$;
