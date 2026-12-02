-- Anotação de 2022-119 (lote de 02/12/2026): as justificativas das alternativas C e D estavam trocadas.
-- C (0,75 A) sai de somar as três f.e.m. sem inverter nenhuma (4,5 V ÷ 6 Ω); D (1,00 A) é a corrente nominal da lâmpada.
update public.alternative_annotations aa
   set rationale = v.txt
  from (values
    ('C', 'Esquece a pilha invertida: soma as três f.e.m. (4,5 V) e divide pela resistência total de 6 Ω.'),
    ('D', 'Usa a corrente nominal da lâmpada (4,5 W ÷ 4,5 V), como se as pilhas estivessem certas e sem resistência interna.'),
    ('E', 'Combina de forma errada as f.e.m. e as resistências.')
  ) v(k, txt), public.alternatives al
 where al.id = aa.alternative_id and aa.is_primary and al.stable_key = v.k
   and al.item_version_id = (select s.item_version_id from public.study_items s
                              where s.appearances @> '[{"year":2022,"position":119,"color":"Azul"}]' and not s.annulled limit 1);
