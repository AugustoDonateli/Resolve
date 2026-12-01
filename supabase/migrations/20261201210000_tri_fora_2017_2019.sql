-- Áreas e anos cujos parâmetros de ITENS_PROVA não reproduzem as notas oficiais na validação de 01/12/2026
-- (tools/ingest/tri_inep.py validar; data/tri/validacao-<ano>.json), com a ordem dos itens conferida letra a letra:
-- Matemática 2019 (erro médio de 26 pontos), Ciências da Natureza 2018 (10), e Ciências Humanas, Ciências da Natureza e
-- Matemática 2017 (19, 16 e 48). Nas demais áreas e anos de 2015 a 2025 o erro é de 0,03 ponto.
-- Até entender a diferença, esses parâmetros ficam fora da estimativa de nota. As questões continuam no banco, com a
-- taxa de acerto real.
update public.item_parameters ip
   set valid = false,
       exclusion_reason = format('Parâmetros de %s não reproduzem as notas oficiais (validação de 01/12/2026); fora da estimativa até revisão.', replace(ps.label, 'Inep · ', ''))
  from public.parameter_sets ps
 where ps.id = ip.parameter_set_id
   and ps.label in ('Inep · Enem 2019 · aplicação regular · Matemática',
                    'Inep · Enem 2018 · aplicação regular · Ciências da Natureza',
                    'Inep · Enem 2017 · aplicação regular · Ciências Humanas',
                    'Inep · Enem 2017 · aplicação regular · Ciências da Natureza',
                    'Inep · Enem 2017 · aplicação regular · Matemática')
   and ip.valid;
