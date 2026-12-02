-- Republica uma questão importada que foi retirada por falta de enunciado, com o texto-base recuperado do PDF oficial
-- (tools/ingest/recuperar_enunciado.py). Cria a versão seguinte: texto recuperado + as figuras que a versão retirada já
-- tinha, mesmo comando e alternativas, e leva posição nos cadernos e letras impressas. Só editor; só versão retirada com
-- anotação pendente. Registro em item_corrections.
create function public.republish_with_stimulus(p_item_version uuid, p_text_blocks jsonb, p_note text)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_old public.item_versions%rowtype; v_new uuid; v_sv uuid; v_fp text; v_blocks jsonb; v_src uuid; a record;
begin
  if auth.uid() is null or not public.is_editor() then
    raise exception 'resolve_not_editor' using errcode = 'P0001';
  end if;
  select * into v_old from public.item_versions where id = p_item_version for update;
  if not found or v_old.review_status <> 'retired' or v_old.annotation_status <> 'pendentes' then
    raise exception 'resolve_item_not_retired' using errcode = 'P0001';
  end if;
  if jsonb_typeof(p_text_blocks) <> 'array' or jsonb_array_length(p_text_blocks) = 0 or not private.blocks_are_safe(p_text_blocks)
     or exists (select 1 from jsonb_array_elements(p_text_blocks) b where b->>'type' = 'image') then
    raise exception 'resolve_blocks_invalid' using errcode = 'P0001';
  end if;
  if char_length(trim(coalesce(p_note, ''))) < 10 or not private.text_is_safe(p_note) then
    raise exception 'resolve_import_note' using errcode = 'P0001';
  end if;
  select coalesce(jsonb_agg(b order by o), '[]'::jsonb), max(sv.source_id::text)::uuid into v_blocks, v_src
    from public.stimulus_versions sv, jsonb_array_elements(sv.blocks_json) with ordinality t(b, o)
   where sv.id = v_old.stimulus_version_id and b->>'type' = 'image';
  if v_src is null then
    select b.source_id into v_src from public.booklet_items bi join public.booklets b on b.id = bi.booklet_id
     where bi.item_version_id = v_old.id limit 1;
  end if;
  v_blocks := p_text_blocks || coalesce(v_blocks, '[]'::jsonb);
  v_fp := encode(extensions.digest(convert_to(v_blocks::text, 'UTF8'), 'sha256'), 'hex');
  select sv.id into v_sv from public.stimulus_versions sv where sv.fingerprint = v_fp;
  if v_sv is null then
    insert into public.stimulus_versions (source_id, blocks_json, fingerprint) values (v_src, v_blocks, v_fp) returning id into v_sv;
  end if;
  insert into public.item_versions (item_id, version, stimulus_version_id, command_blocks, area_id, foreign_language,
                                    content_dependency, explanation_steps, review_status, annotation_status, annulled)
  values (v_old.item_id, v_old.version + 1, v_sv, v_old.command_blocks, v_old.area_id, v_old.foreign_language,
          v_old.content_dependency, v_old.explanation_steps, 'draft', v_old.annotation_status, v_old.annulled)
  returning id into v_new;
  for a in select * from public.alternatives where item_version_id = v_old.id loop
    insert into public.alternatives (item_version_id, stable_key, content_blocks, is_correct) values (v_new, a.stable_key, a.content_blocks, a.is_correct);
  end loop;
  with moved as (
    update public.booklet_items bi set item_version_id = v_new where bi.item_version_id = v_old.id returning bi.id
  )
  update public.booklet_alternative_maps mm
     set item_version_id = v_new,
         alternative_id = (select n.id from public.alternatives n join public.alternatives o on o.stable_key = n.stable_key
                            where n.item_version_id = v_new and o.id = mm.alternative_id)
   where mm.booklet_item_id in (select id from moved);
  update public.item_versions set review_status = 'published' where id = v_new;
  insert into public.item_corrections (old_version_id, new_version_id, note, changed) values (v_old.id, v_new, p_note, array['stimulus_blocks']);
  return v_new;
end;
$$;
revoke all on function public.republish_with_stimulus(uuid, jsonb, text) from public, anon;
grant execute on function public.republish_with_stimulus(uuid, jsonb, text) to authenticated;
