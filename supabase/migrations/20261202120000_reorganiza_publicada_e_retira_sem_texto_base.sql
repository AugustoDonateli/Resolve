-- Varredura de 02/12/2026 nas questões importadas pelo enem-api.
--
-- 1) Função de editor para reorganizar os blocos de uma questão publicada SEM mudar o texto, inclusive questão
--    com anotação aprovada (correct_published_item só aceita anotação pendente). Caso de uso: o comando grudado
--    na referência do texto ("... (adaptado). A função da linguagem que predomina ...") aparecia em letra de
--    citação. Cria versão nova (como correct_published_item), confere que o texto, sem espaços, é o mesmo e que
--    os blocos que não são texto continuam iguais, e leva junto etiquetas, resolução, distratores e evidências.
--    As evidências chegam recalculadas (p_evidence: [{old_id, block_id, start_utf16, end_utf16}]) e cada trecho
--    precisa ser idêntico ao da versão anterior.
create or replace function private.blocks_plain_text(p_blocks jsonb) returns text
language sql immutable set search_path = '' as $$
  select coalesce(string_agg(regexp_replace(coalesce(b->>'text', ''), '\s', '', 'g'), '' order by o), '')
    from jsonb_array_elements(coalesce(p_blocks, '[]'::jsonb)) with ordinality as t(b, o)
$$;

create or replace function private.blocks_non_text(p_blocks jsonb) returns jsonb
language sql immutable set search_path = '' as $$
  select coalesce(jsonb_agg(b - 'id' order by o), '[]'::jsonb)
    from jsonb_array_elements(coalesce(p_blocks, '[]'::jsonb)) with ordinality as t(b, o)
   where b->>'type' not in ('paragraph', 'source', 'heading')
$$;

create or replace function private.block_quote(p_iv uuid, p_block text, p_start int, p_end int) returns text
language sql stable set search_path = '' as $$
  select substr(b->>'text', p_start + 1, p_end - p_start)
    from public.item_versions iv
    left join public.stimulus_versions sv on sv.id = iv.stimulus_version_id
    cross join lateral jsonb_array_elements(coalesce(sv.blocks_json, '[]'::jsonb) || iv.command_blocks) b
   where iv.id = p_iv and b->>'id' = p_block
   limit 1
$$;

create or replace function public.restructure_published_item(p_item_version uuid, p_command_blocks jsonb,
                                                              p_stimulus_blocks jsonb, p_evidence jsonb, p_note text)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_old public.item_versions%rowtype; v_old_stim jsonb; v_new uuid; v_sv uuid; v_fp text;
  a record; ev record; e jsonb; n_old int; n_new int;
begin
  if not public.is_editor() then
    raise exception 'resolve_not_editor' using errcode = 'P0001';
  end if;
  select * into v_old from public.item_versions where id = p_item_version for update;
  if not found or v_old.review_status <> 'published' then
    raise exception 'resolve_item_not_published' using errcode = 'P0001';
  end if;
  if p_command_blocks is null or jsonb_array_length(p_command_blocks) = 0
     or not private.blocks_are_safe(p_command_blocks)
     or (p_stimulus_blocks is not null and not private.blocks_are_safe(p_stimulus_blocks)) then
    raise exception 'resolve_blocks_invalid' using errcode = 'P0001';
  end if;
  select blocks_json into v_old_stim from public.stimulus_versions where id = v_old.stimulus_version_id;
  if private.blocks_plain_text(coalesce(v_old_stim, '[]'::jsonb) || v_old.command_blocks)
       <> private.blocks_plain_text(coalesce(p_stimulus_blocks, '[]'::jsonb) || p_command_blocks)
     or private.blocks_non_text(coalesce(v_old_stim, '[]'::jsonb) || v_old.command_blocks)
       <> private.blocks_non_text(coalesce(p_stimulus_blocks, '[]'::jsonb) || p_command_blocks) then
    raise exception 'resolve_restructure_changes_text' using errcode = 'P0001',
      hint = 'Reorganizar não muda o texto; para corrigir texto use correct_published_item.';
  end if;

  v_sv := null;
  if p_stimulus_blocks is not null and jsonb_array_length(p_stimulus_blocks) > 0 then
    v_fp := encode(extensions.digest(convert_to(p_stimulus_blocks::text, 'UTF8'), 'sha256'), 'hex');
    select sv.id into v_sv from public.stimulus_versions sv where sv.fingerprint = v_fp;
    if v_sv is null then
      insert into public.stimulus_versions (source_id, blocks_json, fingerprint)
      values ((select sv.source_id from public.stimulus_versions sv where sv.id = v_old.stimulus_version_id), p_stimulus_blocks, v_fp)
      returning id into v_sv;
    end if;
  end if;

  insert into public.item_versions (item_id, version, stimulus_version_id, command_blocks, area_id, foreign_language,
                                    content_dependency, explanation_steps, review_status, annotation_status, annulled)
  values (v_old.item_id, v_old.version + 1, v_sv, p_command_blocks, v_old.area_id, v_old.foreign_language,
          v_old.content_dependency, v_old.explanation_steps, 'draft', v_old.annotation_status, v_old.annulled)
  returning id into v_new;

  for a in select * from public.alternatives where item_version_id = v_old.id loop
    insert into public.alternatives (item_version_id, stable_key, content_blocks, is_correct)
    values (v_new, a.stable_key, a.content_blocks, a.is_correct);
    insert into public.alternative_annotations (alternative_id, type_id, is_primary, rationale, review_status)
    select n.id, aa.type_id, aa.is_primary, aa.rationale, aa.review_status
      from public.alternative_annotations aa, public.alternatives n
     where aa.alternative_id = a.id and n.item_version_id = v_new and n.stable_key = a.stable_key;
  end loop;

  insert into public.item_skill_tags (item_version_id, skill_id, is_primary, confidence, proposed_by, model_info, review_status, reviewer_id)
  select v_new, skill_id, is_primary, confidence, proposed_by, model_info, review_status, reviewer_id
    from public.item_skill_tags where item_version_id = v_old.id;
  insert into public.item_subject_tags (item_version_id, subject_id, is_primary, confidence, proposed_by, model_info, review_status, reviewer_id)
  select v_new, subject_id, is_primary, confidence, proposed_by, model_info, review_status, reviewer_id
    from public.item_subject_tags where item_version_id = v_old.id;

  -- evidências de texto: cada uma precisa vir recalculada e com o mesmo trecho; as de cálculo vão como estão
  select count(*) into n_old from public.evidence_annotations where item_version_id = v_old.id and target_type = 'text';
  n_new := coalesce(jsonb_array_length(p_evidence), 0);
  if n_old <> n_new then
    raise exception 'resolve_restructure_evidence' using errcode = 'P0001',
      hint = format('A versão tem %s evidências de texto; vieram %s.', n_old, n_new);
  end if;
  for ev in select * from public.evidence_annotations where item_version_id = v_old.id loop
    if ev.target_type = 'text' then
      select x into e from jsonb_array_elements(p_evidence) x where x->>'old_id' = ev.id::text;
      if e is null then
        raise exception 'resolve_restructure_evidence' using errcode = 'P0001', hint = 'Evidência sem correspondente.';
      end if;
      insert into public.evidence_annotations (item_version_id, group_id, target_type, block_id, start_utf16, end_utf16,
                                               explanation_step_id, rationale)
      values (v_new, ev.group_id, 'text', e->>'block_id', (e->>'start_utf16')::int, (e->>'end_utf16')::int,
              ev.explanation_step_id, ev.rationale);
      if private.block_quote(v_old.id, ev.block_id, ev.start_utf16, ev.end_utf16)
         is distinct from private.block_quote(v_new, e->>'block_id', (e->>'start_utf16')::int, (e->>'end_utf16')::int) then
        raise exception 'resolve_restructure_evidence' using errcode = 'P0001', hint = 'Trecho de evidência mudou.';
      end if;
    else
      insert into public.evidence_annotations (item_version_id, group_id, target_type, block_id, start_utf16, end_utf16,
                                               asset_id, normalized_bbox, explanation_step_id, rationale)
      values (v_new, ev.group_id, ev.target_type, ev.block_id, ev.start_utf16, ev.end_utf16,
              ev.asset_id, ev.normalized_bbox, ev.explanation_step_id, ev.rationale);
    end if;
  end loop;

  with moved as (
    update public.booklet_items bi set item_version_id = v_new where bi.item_version_id = v_old.id returning bi.id
  )
  update public.booklet_alternative_maps m
     set item_version_id = v_new,
         alternative_id = (select n.id from public.alternatives n join public.alternatives o on o.stable_key = n.stable_key
                            where n.item_version_id = v_new and o.id = m.alternative_id)
   where m.booklet_item_id in (select id from moved);

  update public.item_versions set review_status = 'published' where id = v_new;
  update public.item_versions set review_status = 'retired' where id = v_old.id;
  insert into public.item_corrections (old_version_id, new_version_id, note, changed)
  values (v_old.id, v_new, p_note, array['blocos reorganizados']);
  return v_new;
end;
$$;
revoke all on function public.restructure_published_item(uuid, jsonb, jsonb, jsonb, text) from public, anon;
grant execute on function public.restructure_published_item(uuid, jsonb, jsonb, jsonb, text) to authenticated;
revoke all on function private.blocks_plain_text(jsonb) from public, anon;
revoke all on function private.blocks_non_text(jsonb) from public, anon;
revoke all on function private.block_quote(uuid, text, int, int) from public, anon;

-- 2) 14 questões publicadas sem texto-base nenhum (só o comando), achadas na varredura: o enem-api perdeu o
--    texto e a checagem de enunciado faltando não as pegou porque o comando sozinho parecia completo.
--    Saem do banco até o texto ser recuperado do PDF oficial.
update public.item_versions iv set review_status = 'retired'
  from (values (2014,65),(2014,145),(2014,152),(2014,173),(2014,175),(2015,142),(2015,146),(2015,156),
               (2015,166),(2015,168),(2016,60),(2016,90),(2016,150),(2016,160)) v(y, p),
       public.booklet_items bi, public.booklets b, public.applications a
 where a.year = v.y and a.type = 'regular' and b.application_id = a.id and b.variant = 'padrao'
   and bi.booklet_id = b.id and bi.position = v.p and bi.foreign_language is null
   and iv.id = bi.item_version_id and iv.review_status = 'published' and iv.stimulus_version_id is null;
