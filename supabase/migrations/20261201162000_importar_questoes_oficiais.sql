-- Importação de questões oficiais já conferidas por código (tools/ingest/importar_enemapi.py), com a sessão de um editor.
-- A conferência (gabarito igual ao do Inep nos microdados, palavras presentes no PDF oficial, forma completa) é feita
-- antes, fora do banco; aqui entram só as questões aprovadas nela. Cada versão publicada registra a revisão do editor
-- com a origem do texto. Idempotente: posição já ocupada no caderno é pulada. Decidido com Guto em 01/12/2026.
create function public.import_official_items(p_year smallint, p_note text, p_questions jsonb)
returns table (out_position smallint, out_language text, out_item_version uuid)
language plpgsql security definer set search_path = '' as $$
#variable_conflict use_column
declare
  q jsonb; f jsonb; k text;
  v_booklet uuid; v_source uuid; v_area uuid; v_assets jsonb; v_asset uuid;
  v_stim jsonb; v_cmd jsonb; v_item uuid; v_sv uuid; v_iv uuid; v_bi uuid; v_alt uuid; v_alts jsonb; v_fp text;
begin
  if auth.uid() is null or not public.is_editor() then
    raise exception 'resolve_not_editor' using errcode = 'P0001', hint = 'Só editores importam questões.';
  end if;
  if jsonb_typeof(p_questions) <> 'array' or jsonb_array_length(p_questions) not between 1 and 50 then
    raise exception 'resolve_import_size' using errcode = 'P0001', hint = 'Importe de 1 a 50 questões por vez.';
  end if;
  if char_length(trim(coalesce(p_note, ''))) < 10 or not private.text_is_safe(p_note) then
    raise exception 'resolve_import_note' using errcode = 'P0001', hint = 'Descreva a origem e a conferência.';
  end if;

  for q in select * from jsonb_array_elements(p_questions) loop
    select b.id, b.source_id into v_booklet, v_source from public.booklets b join public.applications a on a.id = b.application_id
     where a.year = p_year and a.type = 'regular' and b.day = (q->>'day')::smallint
       and b.booklet_number = (q->>'booklet')::smallint and b.variant = 'padrao';
    if v_booklet is null then
      raise exception 'resolve_import_booklet' using errcode = 'P0001', hint = format('Caderno %s do dia %s não cadastrado.', q->>'booklet', q->>'day');
    end if;
    continue when exists (select 1 from public.booklet_items bi where bi.booklet_id = v_booklet
                           and bi.position = (q->>'position')::smallint and bi.foreign_language is not distinct from q->>'lang');
    if (q->>'answer') not in ('A', 'B', 'C', 'D', 'E') then
      raise exception 'resolve_import_answer' using errcode = 'P0001', hint = format('Questão %s sem gabarito válido.', q->>'position');
    end if;
    select ar.id into v_area from public.areas ar join public.matrix_versions mv on mv.id = ar.matrix_version_id
     where ar.code = q->>'area' and mv.status = 'published';

    v_assets := '{}'::jsonb;
    for f in select * from jsonb_array_elements(coalesce(q->'figures', '[]'::jsonb)) loop
      insert into public.assets (source_id, page, bbox, storage_path, media_type, width, height, alt_text, sha256)
      values (v_source, (q->>'page')::smallint, array[0, 0, (q->'page_size'->>0)::numeric, (q->'page_size'->>1)::numeric],
              'figuras/' || (f->>'sha') || '.png', 'image/png', (f->>'w')::int, (f->>'h')::int, null, f->>'sha')
      returning id into v_asset;
      v_assets := v_assets || jsonb_build_object(f->>'id', v_asset);
    end loop;
    v_stim := private.attach_assets(q->'stimulus', v_assets);
    v_cmd := private.attach_assets(q->'command', v_assets);

    v_fp := encode(extensions.digest(convert_to(format('importacao|%s|%s|%s|', p_year, q->>'position', coalesce(q->>'lang', '-')) || v_cmd::text, 'UTF8'), 'sha256'), 'hex');
    insert into public.items (canonical_fingerprint) values (v_fp) returning id into v_item;
    v_sv := null;
    if jsonb_array_length(v_stim) > 0 then
      select sv.id into v_sv from public.stimulus_versions sv
       where sv.fingerprint = encode(extensions.digest(convert_to(v_stim::text, 'UTF8'), 'sha256'), 'hex');
      if v_sv is null then
        insert into public.stimulus_versions (source_id, blocks_json, fingerprint)
        values (v_source, v_stim, encode(extensions.digest(convert_to(v_stim::text, 'UTF8'), 'sha256'), 'hex'))
        returning id into v_sv;
      end if;
    end if;
    insert into public.item_versions (item_id, version, stimulus_version_id, command_blocks, area_id, foreign_language, review_status, annotation_status)
    values (v_item, 1, v_sv, v_cmd, v_area, q->>'lang', 'draft', 'pendentes')
    returning id into v_iv;
    v_alts := '{}'::jsonb;
    foreach k in array array['A', 'B', 'C', 'D', 'E'] loop
      insert into public.alternatives (item_version_id, stable_key, content_blocks, is_correct)
      values (v_iv, k, private.attach_assets(q->'alternatives'->k, v_assets), k = q->>'answer')
      returning id into v_alt;
      v_alts := v_alts || jsonb_build_object(k, v_alt);
    end loop;
    insert into public.booklet_items (booklet_id, position, item_version_id, source_page, foreign_language)
    values (v_booklet, (q->>'position')::smallint, v_iv, (q->>'page')::smallint, q->>'lang')
    returning id into v_bi;
    foreach k in array array['A', 'B', 'C', 'D', 'E'] loop
      insert into public.booklet_alternative_maps (booklet_item_id, item_version_id, printed_letter, alternative_id)
      values (v_bi, v_iv, k, (v_alts->>k)::uuid);
    end loop;
    insert into public.editorial_reviews (entity_type, entity_version_id, reviewer_id, checklist, decision, notes)
    values ('item_version', v_iv, auth.uid(), jsonb_build_object('importacao', true, 'conferencia_automatica', true), 'aprovar', p_note);
    update public.item_versions set review_status = 'published' where id = v_iv;

    out_position := (q->>'position')::smallint;
    out_language := q->>'lang';
    out_item_version := v_iv;
    return next;
  end loop;
end;
$$;
revoke all on function public.import_official_items(smallint, text, jsonb) from public, anon;
grant execute on function public.import_official_items(smallint, text, jsonb) to authenticated;
