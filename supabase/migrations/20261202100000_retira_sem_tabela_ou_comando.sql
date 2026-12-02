-- Questões do enem-api publicadas sem uma parte essencial, achadas na anotação de 02/12/2026:
-- 2019-146 (cita "no gráfico", sem o gráfico), 2021-107 ("no quadro", sem o quadro),
-- 2021-108 ("da tabela", sem a tabela) e 2023-99 (sem o comando da questão).
-- Saem do banco (versão aposentada) até a parte faltante ser recuperada do PDF oficial.
update public.item_versions iv set review_status = 'retired'
  from (values (2019,146),(2021,107),(2021,108),(2023,99)) v(y, p), public.booklet_items bi, public.booklets b, public.applications a
 where a.year = v.y and a.type = 'regular' and b.application_id = a.id and b.variant = 'padrao'
   and bi.booklet_id = b.id and bi.position = v.p and bi.foreign_language is null
   and iv.id = bi.item_version_id and iv.review_status = 'published';
