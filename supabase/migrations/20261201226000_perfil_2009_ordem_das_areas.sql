-- Enem 2009: o 1º dia começava por Ciências da Natureza (1–45) e depois Ciências Humanas (46–90), como mostram os
-- microdados (ITENS_PROVA_2009) e o caderno. Corrige a ordem no perfil de referência cadastrado em edicoes_2009_a_2014.
update public.exam_profiles
   set day_rules_json = jsonb_set(day_rules_json, '{days,0,items}',
         '[{"area": "CN", "from": 1, "to": 45}, {"area": "CH", "from": 46, "to": 90}]'::jsonb)
 where label = 'Enem 2009 · aplicação regular (referência)';
