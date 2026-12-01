-- Duas questões importadas do enem-api com conteúdo faltando (fórmula ou valor não transcrito), achadas na revisão de 01/12/2026:
-- Enem 2018, questão 174 ("Considere 0,30 como aproximação para" sem log 2) e Enem 2021, questão 169. Saem do banco
-- (versão aposentada) até a correção pelo PDF; voltam para a lista de retidas.
update public.item_versions set review_status = 'retired'
 where id in ('2a9ec71f-0c07-459f-bd6b-35ffbd6c090b', '342930cc-48af-4dd4-9a4d-0eca47ec16c4') and review_status = 'published';
