-- Mesma regra de 20261201210000_tri_fora_2017_2019.sql para as edições antigas: Matemática 2013 (erro médio de 19 pontos)
-- e Ciências da Natureza 2011 (27) não reproduzem as notas oficiais; nas outras áreas de 2009 a 2014 o erro é de 0,03.
update public.item_parameters ip
   set valid = false,
       exclusion_reason = format('Parâmetros de %s não reproduzem as notas oficiais (validação de 01/12/2026); fora da estimativa até revisão.', replace(ps.label, 'Inep · ', ''))
  from public.parameter_sets ps
 where ps.id = ip.parameter_set_id
   and ps.label in ('Inep · Enem 2013 · aplicação regular · Matemática', 'Inep · Enem 2011 · aplicação regular · Ciências da Natureza')
   and ip.valid;
