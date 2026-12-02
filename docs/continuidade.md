# Continuidade

Nota única: o que funciona, o que foi feito mas ainda não passou por uso real, o que falta e onde retomar. Objetivo em vigor: concluir a plataforma inteira (ver `CLAUDE.md`).

Estado do banco em 11/11/2026: **366 questões publicadas**: Enem 2025, cadernos 1 e 7 (182), e Enem 2024, cadernos 1 e 7 (184). Todas com conteúdo conferido contra os PDFs oficiais e etiquetas pendentes, publicadas com a conta de editor de teste por autorização de Guto (registro em `data/editorial/2026-11-11-*publicacao.log`). As anuladas ficam fora do banco. Temas oficiais de 2025 e 2024 publicados; o Dia D tem 12 cadernos completos (2024 e 2025, dias 1 e 2).

Em 15/11/2026 (sessão 1 do plano v2): **TRI com os parâmetros oficiais do Inep** em 364 das 366 questões (as outras 2 foram retiradas pelo Inep na calibração), cálculo conferido contra as notas oficiais dos microdados de 2024 e 2025 (erro médio de 0,03 ponto, o arredondamento da própria nota), e **taxa de acerto real** das 366 no Raio-X.

## 0. Reconstrução visual: identidade Mesa (em andamento)

Direção escolhida por Guto em 11/11/2026 entre três protótipos (artefato "Direções do Resolve"). Regras em `CLAUDE.md`.

Feito e publicado (auditoria `audit:ui` 81 aprovados, 2 pulados por horário):
- **Base**: tokens (mesa, papel, caneta do corretor), tipografia, luminária que segue o cursor, folha com furos de fichário sobre pilha, divisórias de fichário como navegação (abas embaixo no celular), chegada animada por seção.
- **Questão**: página dupla no PC (texto à esquerda; comando e alternativas à direita, sempre à vista); bolinha preenchida com rabisco, alternativa riscada, círculo e visto do corretor; carimbo "Certa" ou nota "gabarito: X"; tela final com placar e tira de bolinhas.
- **Hoje**: é a mesa. Folha do dia com todo o plano; ao lado, questão do dia, agenda e os objetos caderno, fichas (com revisões vencidas), folha e régua, que são atalhos com rótulo.
- **Estudar**: abertura do caderno, com treino livre e sumário de todos os modos.
- **Entrada**: caderno fechado com as "instruções" e ficha de identificação.

Segunda leva (12/11), também publicada:
- **Revisar**: maço de fichas que engrossa com a fila e é dado ficha a ficha; linha do tempo dos intervalos (1, 3, 7, 14, 30 dias).
- **Redação**: abertura com a folha de 30 linhas e sumário; a tela de escrita é a folha pautada, com as 30 linhas enchendo ao lado (mesma contagem da folha simulada).
- **Dia D**: cartão-resposta de verdade (três colunas, cinco bolinhas por questão, setas ← → na linha); depois da entrega, gabarito circulado em vermelho e xis no erro. Conferido com uma prova real da conta de teste (marcar, recarregar, entregar).
- **Sumário** (`components/ui/sumario.tsx`) como forma padrão de listar tudo o que uma seção tem; página 404 na mesa.
- No celular a barra de baixo é uma tira de papel (uma barra escura fazia o verificador de contraste ler como ilegível o texto que passava por baixo dela).

Velocidade e cliques (12/11, publicado):
- A área da folha cobria as divisórias e engolia o clique: corrigido, com teste de clique real em cada aba na auditoria.
- Troca de aba lenta: as funções passam a rodar em São Paulo (`vercel.json` e `preferredRegion = "gru1"`), junto do banco; cada seção tem folha de espera (`loading.tsx`) que aparece no clique; a conferência de login é feita uma vez por requisição (`lib/supabase/server.ts`). Medido aqui: a aba responde em cerca de 50 ms. O ganho da região só vale em produção; se continuar lento, conferir no painel da Vercel se a região das funções ficou `gru1`.
- Com a folha de espera, endereço inexistente dentro das seções responde 200 com a página "Esta folha não está no caderno" (a área editorial continua respondendo 404).
- A folha de escrever só destrava quando o salvamento local está ligado (o que fosse digitado antes disso se perdia ao recarregar).

Falta aprofundar (hoje usam só a base, já coerente): Rotina (agenda com marca-texto), Progresso (régua como protagonista), Mais, Grupos e duelo, área editorial, abertura do envelope do Dia D revista na nova paleta. Também: busca "Ir para…" com todos os destinos. Nenhuma imagem externa é necessária; texturas e traços são gerados em código.

Defeito corrigido no caminho: com uma única revisão vencida (3 min), o plano do dia criava um bloco de 3 min, que o banco recusa (mínimo de 5), e nada era gravado. Agora a revisão ocupa no mínimo 5 min (teste em `planner.test.ts`).

## 1. Funciona (verificado com dados reais ou de ponta a ponta no projeto)

- **Conta, perfis e papéis** (aluno, editor). Matriz de acesso contra o projeto: **293/293** (`pnpm test:access`), cobrindo também grupos, repertório, trilha, meta de curso, questão do dia, data da prova, TRI, fila de anotação, conferência e guia.
- **Hoje** (`/hoje`): plano nos horários livres, foco com relógio do servidor, agenda com remarcação, feito hoje, ficou de fora, se-então, sequência. Agora também:
  - bloco com **"Abrir a atividade"** (revisão, redação ou treino já na área do bloco);
  - **contagem até a prova** e chip de **reta final**;
  - cartão da **questão do dia** (sem questões publicadas, diz isso).
- **Plano adaptativo** (`adaptativo-v1`, regra da plataforma): o treino livre vai para a área com maior taxa de erro em 14 dias (mínimo de 10 respostas por área); sem dados suficientes, para a área há mais tempo sem treino. O motivo aparece no bloco. Testado (unidade).
- **Reta final** (`reta-final-v1`): data do 1º dia informada em Rotina, marcada como provisória até o edital. Nos últimos 60 dias, o plano troca o treino livre por "Bloco de ritmo". Conferido no navegador refazendo o plano com uma data de teste, depois removida.
- **Rotina** (`/rotina`): horários, exceções, metas, se-então, folgas, sequência, **data da prova**.
- **Redação**:
  - página inicial com caminhos;
  - temas, editor com salvamento e recuperação, folha de 30 linhas;
  - treino por peças;
  - envio, correção em etapas A → B → discrepância → C, reescrita e evolução;
  - trilha "Redação do zero";
  - repertório pessoal com fonte obrigatória;
  - **redação por foto**: enviar a foto da folha (reduzida no aparelho, até 4), ver ao lado do editor e digitar olhando para ela. Conferido no navegador: envio, exibição e remoção.
- **Revisar**: **feed finito de cartões por gestos** (vira, arrasta, teclado, botões, tela final). Conferido no celular com a demonstração `/revisar/demonstracao`.
- **Progresso**: relatório de 7 dias e **meta de curso** (`/progresso/meta`): curso, instituição, corte e pesos informados com fonte obrigatória, média ponderada numa régua 0–1000 e quanto falta na quinta nota. Conferido no navegador; a conta bate com o cálculo à mão.
- **Grupos e duelos** (`/grupos`): criar, entrar por código, apelido, sair, convite. Políticas testadas em transação e na matriz. **Duelo real em 11/11** entre as contas A e B (Matemática, 5 questões publicadas): B não vê o placar de A antes de terminar; depois, os dois veem o placar completo. Ao terminar, a tela final é "Duelo concluído" com "Ver o placar".
- **Dia D, prova inteira em uso real (11/11)**, conta A:
  - 2024 · dia 2 · azul, horário livre: abriu, marcou no caderno, transcreveu no cartão (a divergência apareceu), recarregou (cartão voltou do servidor), entregou, resultado 1/89 válidas (1 anulada), replay com 16 eventos e blocos de acertos, histórico;
  - 2025 · dia 1 · azul · inglês, no celular: redação salva, igual depois de recarregar, entregue com a proposta oficial.
  - A correção da redação do Dia D depende da chave de IA (seção 3, item 2).
- **Comando primeiro, caça ao distrator, questão do dia e texto compartilhado com questões publicadas (11/11)**: trecho marcado e guardado; classificação dos distratores guardada; a comparação diz "indisponível" porque as etiquetas estão pendentes. Texto compartilhado das questões 6 a 10 de 2025 numa sessão real: texto inteiro na primeira, recolhido nas seguintes.
- **Banco**: filtro por **edição** (Enem 2025, Enem 2024) além de área, habilidade, assunto e dia. A origem das questões mostra o ano e sempre o caderno azul (fonte do texto importado).
- **Matriz e incidência** (`/estudar/matriz`): as 120 habilidades oficiais com página e fonte, por área e competência, e a ficha de cada habilidade.
- **TRI com dados oficiais (15/11)**: microdados do Inep de 2024 e 2025 baixados (o intermediário do certificado já estava em `tools/ingest/certs`; não era ICP-Brasil). Fluxo em `tools/ingest/tri_inep.py` e no README da importação.
  - Cada caderno do banco foi ligado à prova do Inep cujo gabarito bate em 100% das posições; 366 itens com o código oficial (`items.official_item_code`).
  - Parâmetros a, b, c de 364 itens; 2 ficam inválidos com o motivo do Inep ("problema de convergência").
  - Validação: o motor em Python (`tri_engine.py`, idêntico ao `engine.ts`, com teste) reproduz a nota oficial de 8 mil participantes por área e ano: erro médio de 0,025 a 0,032 ponto, D = 1, priori normal padrão, 40 pontos entre −4 e 4 (o que o documento "procedimentos de análise" do Inep descreve). A escala de cada área (Linguagens 108,09·θ + 499,98; Humanas 112,32·θ + 501,49; Natureza 113,11·θ + 501,14; Matemática 129,67·θ + 500,02) é a mesma nos dois anos. Relatórios em `data/tri/`.
  - Regra do Inep reproduzida: quem deixa a área inteira em branco recebe 0.
  - Modelos `enem-inep-{lc,ch,cn,mt}-v1` registrados como validados; cada um reúne os conjuntos de 2024 e 2025 (`tri_model_parameter_sets`).
  - **Diagnóstico** mostra a estimativa por área com faixa e as 6 questões erradas que mais subiriam a nota ("Enem 2024 · questão 42 · +35"). Conferido com a conta A: Linguagens 362 com 47 respostas.
  - **Dia D**: o resultado mostra a nota de cada área pelo mesmo cálculo do Inep (uma casa decimal, como no boletim). Conferido nos três Dias D da conta A.
  - **Raio-X**: "No Enem 2024, 70% dos participantes acertaram esta questão. A errada mais marcada foi a B, escolhida por 14%." A contagem por alternativa denuncia o gabarito, por isso `item_response_stats` só é lida pelo editor e pelo Raio-X depois da resposta (matriz de acesso).
  - Conferências: a taxa pela tabela de letras de cada caderno bate até a 5ª casa com a taxa pelo gabarito do Inep nos mesmos cadernos; matriz de acesso 270/270; axe sem violações no Diagnóstico e no Dia D (claro e escuro).
- **Área editorial**: propostas, dúvidas, etiquetas, cartões, temas, publicação de conteúdo conferido; a prévia do aluno desenha tabelas e linhas numeradas.
- **Cadernos 1 e 7 conferidos contra os PDFs oficiais** (registros em `data/editorial/2026-11-1*`):
  - palavras grudadas: corrigidas em 80 propostas; a causa foi corrigida em `extract.py`;
  - texto compartilhado das questões 06 a 10 do caderno 1: estava ausente e foi incluído;
  - caderno 7: figuras, alternativas em imagem, tabelas, fórmulas, símbolos (°, π), comandos e listas;
  - letras do cruzamento com o caderno 5 conferidas no PDF oficial.
  - O Dia D do dia 2 (caderno 7) fica completo assim que as 87 forem publicadas: o dia 2 não tem redação, e as anuladas entram como anuladas.
- **Auditoria visual e de acessibilidade**: `pnpm --filter @resolve/web audit:ui` com 87 aprovados e 1 pulado em 16/11 (o fluxo do plano do dia é pulado depois das 21h de Brasília). `pnpm check`: 141 testes do app + 7 do pacote de UI.
- **Conferência das anotações e tutorial (16/11)**: descritos em "Retomar por aqui". Tutorial percorrido de ponta a ponta com a conta B (ficha, primeira questão, Raio-X, tour, dicas, recomeçar).

## 2. Implementado, mas não validado em uso real (falta conteúdo publicado ou chave)

| Recurso | Como foi verificado | O que falta para validar |
| --- | --- | --- |
| Raio-X, caderno de erros, revisão espaçada, triagem, ritmo | testes e transações; treino com questões publicadas conferido | uso ao longo de dias (a revisão espaçada depende de datas) |
| Comparação de evidência (comando) e de distratores com a revisão editorial | regra testada em unidade | etiquetas editoriais aprovadas (hoje todas pendentes) |
| **Treino por habilidade** e incidência | telas mostram "indisponível" | etiquetas de habilidade revisadas em questões publicadas |
| **Feed de cartões reais** | demonstração no navegador | cartões de conceito publicados (hoje: 0) |
| Correção de redação real | avaliador de teste, sem tokens | chave e política de IA |
| Estimativa TRI no uso de Guto | conferida contra notas oficiais e com a conta de teste | uso real: estimativa com poucas respostas fica perto do meio e com faixa larga, como deve ser; vale olhar depois de umas 20 respostas por área |

## 3. Falta, com o bloqueio específico

1. ~~Publicar as 182 questões aptas~~: feito em 11/11.
   - Treino conferido de ponta a ponta com a conta A: sessão aberta, resposta gravada, gabarito oficial.
   - Dia D: 6 cadernos liberados (dia 1 azul e amarelo, em espanhol e inglês, com redação; dia 2 azul e amarelo).
   - Prova inteira em uso real: feita em 11/11 (seção 1).
   - A correção da redação do dia 1 depende da chave de IA (item 2).
   - Destrava quase tudo da seção 2 e o **Dia D do dia 2** (caderno 7).
   - Para o Dia D do dia 1, falta também publicar o **tema oficial** em `/editor/temas`.
   - A conferência foi feita por Claude, com a conta de editor de teste; cada revisão registra a autoria. Antes de publicar, vale dar uma olhada na prévia do aluno de algumas questões (por exemplo, 6, 165 e 138).
2. **Chave `RESOLVE_ANTHROPIC_API_KEY`** como segredo da Edge Function `corrigir-redacao` e **política de IA** nova (modelo e saída suficiente; a `redacao-ref-v0` corta em 1.500 tokens). Destrava:
   - correção real;
   - etiquetagem;
   - retorno do treino por peças;
   - leitura automática da foto da redação;
   - **tutor** (F7-T32–34). O tutor não foi construído: não há como implementar nem avaliar o contrato sem chamadas reais.
3. ~~Parâmetros oficiais de TRI~~: feito em 15/11. Falta a **previsão** (F7-T23–25), que exige histórico mínimo de estimativas comparáveis da própria conta.
4. **Dados brasileiros agregados** (F7-T28): a taxa por questão está no Raio-X. Falta a agregação por habilidade e assunto ("o Brasil erra mais em…"), que depende das etiquetas revisadas (sessão 2). As contagens por prova e posição podem ser refeitas com `tri_inep.py ler` (cerca de 40 s por edição).
5. **Notas de corte verificáveis** (EXT-CURSO, F7-T37): sem fonte importada. A meta de curso funciona com dados informados pela conta e com fonte.
6. **Redações nota 1000 e corpus de calibração**: Guto traz. Biblioteca nota 1000 e calibração aguardam.
7. **Notificação / WhatsApp da questão do dia** (EXT-CANAL): a questão do dia existe só dentro do app.
8. **Outros cadernos** (cores 2 a 6 e 8 a 12): ainda não foram importados como propostas. Use as ferramentas de `tools/ingest`, descritas no README.
   - O extrator já está corrigido para espaços.
   - Mesmo assim, repita as checagens que pegaram defeitos nos cadernos 1 e 7: palavras longas grudadas, `(cid:`, `°°`, "aproximação para p", alternativa muito maior que as irmãs, texto-base vazio, listas no comando.
9. **Fichas de cinco minutos** (F7-T30) e **links de aulas curadas** (F7-T31): a ficha atual é a da habilidade, com texto oficial. Fichas com regra, motivo e exemplo são conteúdo editorial a escrever com fonte. Os cartões de conceito já existem como estrutura.

## Edições e correções

- Fluxo de nova edição descrito em `tools/ingest/README.md` ("Nova edição"); 2024 foi feito assim. Próximas: 2023, 2022… (mesmo padrão de endereço no Inep).
- Questão publicada com erro: `correct_published_item` (editor) cria versão nova e aposenta a anterior; usada nas questões 157 e 178 do caderno 7 de 2025.
- Ainda manual: transcrever frações empilhadas embaralhadas (`checar_extracao.py` aponta) e escrever o texto alternativo das figuras.

## Retomar por aqui

**Decisão de Guto (02/12/2026): a chave de IA do produto fica para o final.** Correção de redação real, tutor e anotação em massa pela API esperam. Até lá, a anotação das questões importadas é feita nas conversas, por amostra (primeiro lote: 200 questões).

**Primeiro lote de anotação na conversa (02/12/2026), aprovado e publicado por autorização de Guto.**
- **191 questões anotadas** das importadas (Enem 2020 a 2023): MT 44, LC 50, CH 50, CN 47. Cada uma com passos da resolução, tipo e justificativa de cada distrator, evidência literal no texto, habilidade e assunto. Arquivos em `data/editorial/anotacoes-lote2/{MT,LC,CH,CN}.jsonl`, carregados com `tools/ingest/anotar.py carregar` e aprovados pela conta de editor de teste (nenhuma recusada). Agora são **557 questões com Raio-X e etiquetas aprovadas** (366 + 191).
- Raio-X conferido no navegador em MT 2023-138, LC 2023-15 e CN 2022-119.
- `anotar.py`: lê todas as edições (paginado; gabarito de `data/tri/chaves-<ano>.json`) e acha a evidência mesmo com espaço não separável ou quebra de linha no texto publicado.
- **Ressalvas:** em MT, parte das justificativas de distrator descreve um caminho de erro plausível ("erra a conversão…"), não uma conta refeita para cada letra; vale revisar. As dúvidas de quem anotou ficam no campo `inc` de cada linha (ex.: Filosofia em CH foi mapeada para CH.2.17, CH.1.6 ou CH.2.2, porque a árvore de assuntos não tem Filosofia; 2021-142 tem "dados" no lugar de "dardos"; 2021-158 repete um trecho do comando). Puladas: MT 2022-145 (o gabarito E não foi reproduzido) e 2020-140 (a figura não fecha com a conta).
- **Retiradas 4 questões quebradas** achadas na anotação (`20261202100000_retira_sem_tabela_ou_comando.sql`): 2019-146, 2021-107, 2021-108 e 2023-99 (tabela ou comando faltando). Banco: **2.465 publicadas**. Falta varrer o banco atrás desse defeito (comando ou tabela perdidos no enem-api), que a heurística atual não pega.
- 2022-119: justificativas dos distratores C, D e E estavam trocadas; corrigidas (`20261202110000_corrige_distratores_2022_119.sql`).
- **Defeito corrigido no site:** a API devolve no máximo 1000 linhas por pedido. Com 2.465 questões, o banco de questões mostrava zero habilidades (a lista de ids estourava o endereço) e os sorteios de treino, simulado, diagnóstico e treino por habilidade só enxergavam 1000 questões. Agora tudo passa por `selectAll` (`apps/web/src/lib/supabase/all.ts`, paginação com ordem estável; 3 testes).
- **Varredura de questões quebradas (02/12, publicada por autorização de Guto):**
  - **14 retiradas sem texto-base** (só o comando no lugar): 2014-65, 145, 152, 173, 175; 2015-142, 146, 156, 166, 168; 2016-60, 90, 150, 160 (`20261202120000_reorganiza_publicada_e_retira_sem_texto_base.sql`). Banco: **2.451 publicadas**, 557 com Raio-X.
  - **30 com o comando grudado na referência do texto** (2019 e 2023; a pergunta aparecia em letra de citação): separadas por `tools/ingest/separar_comando_da_fonte.py` com a função nova `restructure_published_item` (só editor; versão nova, confere que o texto não muda e leva junto etiquetas, distratores, passos e evidências recalculadas; único corte aceito: alternativas repetidas no fim do comando, caso da 2023-81). 18 delas tinham Raio-X aprovado e continuam com ele (conferido no banco e no navegador em 2023-147 e 2023-52). Matriz de acesso 367/367.
  - Sem defeito real nas outras suspeitas: "qual gráfico representa…" tem os gráficos nas alternativas; listas no lugar de tabela (2020-178) estão completas.
  - Detalhe visual que ficou: em 2023-52, "TEXTO I" está dentro do parágrafo e "TEXTO II" é título. 2024-99 (importada do PDF) tem índices soltos ("f r 0" no lugar de f_r e f_0).
- Próximo lote: mesmo fluxo (exportar texto por área, anotar, `anotar.py carregar`, aprovar). Faltam cerca de 1.890 importadas sem anotação.

**Enem 2023 importado pelo caminho novo (01/12/2026), publicado por autorização de Guto.** Em vez de extrair dos PDFs, o texto vem pronto do repositório público `yunger7/enem-api` (2009 a 2023) e é conferido por código; passo a passo em `tools/ingest/README.md` ("Nova edição pelo enem-api").
- **147 questões publicadas** do caderno azul (dia 1: 73; dia 2: 74), com gabarito igual ao do Inep, parâmetros oficiais de TRI e taxa de acerto real dos microdados (2,8 milhões de participantes). O cálculo da nota reproduz as notas oficiais de 2023 (erro médio de 0,03 ponto).
- **36 retidas** para correção pelo PDF, com o motivo em `data/editorial/enem-2023-enemapi-relatorio.json`: palavras que não batem com o PDF (23), figura quebrada no enem-api (6), fórmula como imagem no meio da frase (6), fórmula em LaTeX (3), uma questão com quatro alternativas sem os gráficos (132) e uma anulada pelo Inep (164, fica fora). Duas não existem no enem-api (34 e 174).
- Entram sem Raio-X e sem etiquetas de conteúdo (`annotation_status = 'pendentes'`): a explicação depende da anotação (IA). Até lá não aparecem no banco filtrado por assunto nem nas lições.
- Peças novas: `baixar_enemapi.py`, `importar_enemapi.py`, `enviar_figuras.mjs`, `carregar_enemapi.mjs` e a função `import_official_items` (só editor; matriz de acesso 363/363). `tri_inep.py` agora lê o arquivo único de microdados das edições até 2023 e aceita a partir de 30 questões por área para identificar a prova.
- **Enem 2022 (01/12/2026), mesmo caminho:** 147 publicadas (dia 1: 76; dia 2: 71), TRI e taxas carregadas, cálculo conferido contra as notas oficiais de 2022 (erro médio de 0,03 ponto). 38 retidas: palavras que não batem com o PDF (25), fórmula como imagem no meio da frase (10), alternativas incompletas (144 e 166), notação a conferir (1), gabarito do enem-api diferente do Inep (143: enem-api A, Inep D) e uma anulada (157). A cor do caderno saiu do gabarito oficial ("Azul"), porque a capa de 2022 não traz a cor em texto. Em 2022 o Inep repete o caderno azul de Humanas numa segunda prova (1055 e 1175, mesmos itens): `tri_inep.py provas` fica com a primeira e conta as duas.
- Ajustes no conferidor feitos em 2022 e já aplicados às duas edições: palavra partida em duas no enem-api é juntada quando a junção está no PDF da questão ("reconheci mento"); troca por palavra parecida só com 1 letra de diferença, ou 2 em palavras de 10 letras ou mais.
- **Enem 2021 e 2020 (01/12/2026), mesmo caminho, publicados por autorização de Guto.** 2021: 96 publicadas (dia 1: 47; dia 2: 49), 89 retidas. 2020: 148 publicadas, 34 retidas; 4 não existem no enem-api (5 espanhol, 144, 168 e 179). TRI e taxas carregadas para as duas; cálculo conferido contra as notas oficiais de cada ano (erro médio de 0,03 ponto).
  - O PDF de 2021 não tem texto legível (fonte sem tabela de caracteres): as páginas passam por OCR (tesseract por+eng+spa, instalado na sessão; cache em `tools/ingest/raw/ocr`). Em página lida por OCR o PDF confere mas não corrige: palavra igual ou só sem acento passa; palavra que existe no dicionário das outras provas (`raw/dicionario.json`, gerado dos PDFs com texto) passa; erro de digitação do enem-api só é trocado pela palavra do OCR se ela estiver no dicionário e aparecer no mesmo ponto. Por isso 2021 tem mais retidas: o enem-api de 2021 tem muitos erros de digitação e 7 gabaritos errados (todos pegos pela conferência).
  - 2020: capa só em imagem (duração conferida olhando a capa: "cinco horas e trinta minutos"); cabeçalho "Questão 01" em minúsculas; ligaduras fi/fl/ff lidas com espaço ("biografi a"), agora emendadas.
- **Conferidor, ajustes de 01/12** (aplicados a todas as edições): leitura por coluna nas páginas de duas colunas (2022 e 2023 ganharam 16 questões com isso); troca por palavra parecida só se ela aparece no PDF ao lado da mesma vizinha; separação de palavra grudada só como o PDF da questão mostra (espaço ou hífen, "anglo-americanos"); texto com marcação ou caractere de controle é retido (a mesma regra do banco); "l" no lugar de "I" maiúsculo.
- **Reflow do texto** (`reflow_blocks` em `importar_enemapi.py`): o enem-api copia as quebras de linha do PDF. Prosa (linhas de largura parecida que terminam no meio da frase) vira parágrafo corrido; verso, lista e título mantêm a quebra; a referência do fim ("SOBRENOME, X. ...", "Disponível em") vira bloco de fonte; "* " vira "• ". As 554 questões importadas antes do reflow foram corrigidas com `reflow_publicadas.py` (215 versões novas por `correct_published_item`, registro em `data/editorial/2026-12-01-reflow-publicadas.log`). Conferido no navegador: prosa, poema em espanhol, lista e fonte.
- **Enem 2019 a 2015 (01/12/2026), mesmo caminho, publicados por autorização de Guto:** 2019: 159; 2018: 129; 2017: 144; 2016: 151; 2015: 157 (741 questões). PDFs oficiais pelos endereços antigos do servidor do Inep (`download.inep.gov.br/educacao_basica/enem/provas/<ano>/...`, ver `tools/ingest/sources/enem-<ano>.json`); de 2015 a 2018 o PDF não tem texto legível e vai para o OCR. Estrutura da prova por ano: até 2016, dia 1 = Humanas (1–45) e Natureza (46–90), 4h30; dia 2 = Linguagens (91–135, língua 91–95), Matemática e redação, 5h30; 2017: dia 2 com 4h30. O cadastro de cada edição tem as regras explícitas (`edicao_compacta.py`).
  - Microdados antigos: em 2017 cada área vem numerada a partir de 1 e Linguagens de 1 a 50 (inglês 1–5, espanhol 6–10); `normalize_positions` em `tri_inep.py` converte para a posição do caderno. Em 2018 a prova laranja (adaptada) empata com a azul em Humanas: fica a azul.
  - **Validação da nota:** 2015, 2016, 2020 a 2025 reproduzem as notas oficiais nas quatro áreas (0,03 ponto). Não reproduzem: Matemática 2019 (26 pontos), Natureza 2018 (10) e Humanas, Natureza e Matemática 2017 (19, 16 e 48), com a ordem dos itens conferida. Os parâmetros dessas áreas e anos ficaram fora da estimativa de nota (`20261201210000_tri_fora_2017_2019.sql`); as questões continuam no banco com a taxa de acerto real. Entender a diferença fica como pendência (hipóteses: parâmetros publicados numa métrica diferente nesses anos ou nota oficial calculada com outro conjunto de itens).
  - Revisão no site: questão de 2015 (estrutura antiga), 2017 com figura e 2018 com fonte. Achado: o enem-api às vezes perde fórmulas sem deixar marca. Duas questões cortadas foram retiradas (2018/174 e 2021/169) e o conferidor passou a reter comando que termina em preposição seguido de frase nova. Restos de marcação do markdown ("\[", "\-") limpos na importação e nas 42 publicadas que tinham.
- **Continuação em 01/12 (pedido "faz o que está faltando"), publicada por autorização de Guto:**
  - **Enem 2009 a 2014** importados pelo mesmo caminho (PDFs nos endereços antigos do Inep, ver `tools/ingest/sources/enem-<ano>.json`). Estrutura antiga em todos (dia 1 Humanas e Natureza 4h30, dia 2 Linguagens, Matemática e redação 5h30); **2009 começa por Natureza (1–45)** e não tem língua estrangeira. 2010: o enem-api traz acentos como caracteres combinantes (o texto é normalizado em NFC); 2011: linhas do PDF em código vão para o OCR. Microdados até 2012 sem a coluna de prova adaptada e 2009 sem a de língua (tratados em `tri_inep.py`). Códigos de item do Inep que se repetem entre edições ficam só na primeira questão.
  - **Validação da nota:** além de 2017–2019, não reproduzem as notas oficiais Matemática 2013 (19 pontos) e Natureza 2011 (27); fora da estimativa (`20261201230000_tri_fora_2011_2013.sql`). As outras áreas de 2009 a 2025 batem (0,03). Investigado: nenhum item isolado explica, nem discriminações altas com vírgula deslocada; a hipótese que sobra é calibração diferente da publicada.
  - **Retidas recuperadas:** alinhamento ao PDF (a palavra entre as mesmas duas vizinhas, se for parecida), gabarito do enem-api errado com texto certo passa a usar o oficial do Inep. +39 publicadas de 2015 a 2023.
  - **Revisão achou enunciados faltando:** o enem-api às vezes traz só o comando, sem o texto-base (ou só a imagem). Comparando o tamanho do texto com o trecho da questão no PDF e com o OCR das figuras (`raw/ocr_figs`), **257 publicadas estavam sem enunciado e foram retiradas** (`20261201231000_retira_sem_enunciado_enemapi.sql`); o conferidor agora retém esse caso ("enunciado faltando no enem-api").
  - **Enunciados recuperados:** `recuperar_enunciado.py` pega no PDF o texto da questão entre o cabeçalho e o início do comando (tira cabeçalho, rodapé, rótulos de figura e texto de balão; no OCR só aceita se 97% das palavras estiverem no dicionário das provas) e `republicar_enunciados.py` republica com `republish_with_stimulus` (só editor; versão seguinte com texto + figuras que já havia). **70 das 257 voltaram**; registro em `data/editorial/2026-12-01-enunciados-recuperados.json`. As 187 restantes ficam retiradas (128 com OCR fraco, 30 sem achar o comando no PDF, 18 com rótulos de figura, 11 outros).
  - Depois de `tri_inep.py carregar`, reaplicar a exclusão das áreas fora da estimativa (a carga insere parâmetros novos como válidos): está no fim de `20261201230000_tri_fora_2011_2013.sql` e de `..._2017_2019.sql`; rodar de novo as duas atualizações.
- **Banco em 01/12: 2.469 questões** (2.465 depois das retiradas de 02/12) de 17 edições (2009 a 2025), todas com 5 alternativas e 1 correta, taxa de acerto real e figuras com arquivo.
- **Próximo:** recuperar o enunciado das 187 que seguem retiradas e corrigir as demais retidas a partir do PDF (texto do PDF + figuras do enem-api; nas edições com PDF legível dá para automatizar boa parte; nas de OCR, conferir); anotação (Raio-X e etiquetas) das importadas, que depende da IA.

**Sessão 3 (Fable 5.2) feita em 16/11: conferência relâmpago e tutorial.** Publicada por autorização permanente de Guto.

- **Conferência das anotações** (`/editor/anotacoes`, atalho em Mais e na Revisão editorial; só editor):
  - fila por área, na ordem do caderno, com contador do que falta; a ficha vizinha é buscada enquanto a atual é lida;
  - à esquerda, a questão como o aluno vê, com a evidência proposta em marca-texto; à direita, a anotação: dúvida de quem anotou (quando há), gabarito circulado, tipo e justificativa de cada errada com a porcentagem que marcou cada letra na prova, resolução, habilidade, assunto e dependência de conteúdo;
  - três decisões: **Aprovar** (tecla A), **Ajustar** (E: todos os campos editáveis; nova evidência a partir do trecho selecionado na questão) e **Devolver** (D, com motivo). J e K trocam de questão; os atalhos podem ser desligados na própria tela. Aprovar é definitivo: a tecla não vale nos primeiros instantes de uma ficha nova;
  - a decisão é gravada antes do carimbo "Conferida"; depois a tela passa para a próxima por conferir.
  - Verificado no navegador sem gravar nada real (o teste manda a ação com uma proposta inexistente e simula a resposta): **as 366 propostas continuam por conferir. A conferência é de Guto.** A gravação em si (`approve_item_annotation`) foi testada em transação desfeita na sessão 2.
- **Tutorial** (aprender fazendo, na própria mesa; nada de tela de boas-vindas):
  - **Primeiros passos** no alto da folha de Hoje, um aberto por vez, cada um com "pular": ficha de identificação, primeira questão, tour da mesa. Somem quando os três terminam.
  - **Ficha de identificação**: curso e instituição (viram meta de curso, sem nota de corte), horas por semana (`profiles.weekly_hours`), língua estrangeira (`user_preferences.default_language`) e 1º dia de prova. A data vem preenchida com 7/11/2027 e o aviso de que é estimativa (o edital não saiu; a prova costuma cair em dois domingos de novembro). Editável depois em Mais › Ficha de identificação.
  - **Primeira questão**: `first_question()` escolhe uma questão real, só de texto, que 60% ou mais acertaram na prova (28 servem hoje), preferindo as ainda não respondidas e as já conferidas. Depois da resposta o Raio-X abre sozinho, com uma frase de apresentação. Enquanto a anotação da questão não for aprovada, a frase diz que a correção comentada ainda está em conferência.
  - **Tour da mesa**: seis paradas (folha de hoje, agenda, caderno, fichas, folha de redação, régua), uma frase cada. Só começa por pedido, só avança por toque, botão ou seta, fecha com Esc e não tem movimento para quem prefere reduzido.
  - **Dicas da primeira vez** (triagem, ritmo, Dia D, duelo): ficha curta com o que é, quando usar e quanto tempo leva, no lugar em que o recurso começa. Aparece uma vez (fica registrada quando entra na tela) e continua em **Mais › Como funciona**, onde também está "Recomeçar o tutorial".
  - Estado em `profiles.guide` (chave → quando foi visto), só pelas funções `mark_guide` e `reset_guide`.
- Verificações: `pnpm check` (141 testes do app + 7 de UI), build, matriz de acesso **293/293**, `audit:ui` **87 aprovados e 1 pulado**, com dois testes novos (`e2e/tutorial.spec.ts` com a conta B; conferência em `e2e/editor.spec.ts`) e axe sem violações em todas as telas novas. As contas de teste A e editor ficaram com o guia marcado como visto, para a auditoria de Hoje não mudar.
- Não validado em uso real: a conferência com decisões de verdade (é o próximo passo, de Guto) e o tutorial numa conta nova de verdade. Horas por semana e língua estrangeira ficam guardadas, mas ainda não mudam o plano nem o treino: quem usa é o plano anual (sessão 13 do roteiro).
- Dois testes antigos falharam uma vez na suíte cheia e passaram ao repetir (`rotina.spec.ts` "plano de hoje…" e `estudo.spec.ts` "ritmo…"): dependem do horário e da carga, não da sessão 3.

**Anotações aprovadas em lote (16/11)**: Guto preferiu não conferir uma a uma e mandou dar todas como corretas. As 366 estão aprovadas (363 pela conta de editor de teste, com a nota "aprovada em lote por autorização de Guto, sem conferência individual"; 3 já estavam aprovadas pela tela). As 46 dúvidas de quem anotou continuam guardadas no `payload` de cada proposta. Com isso o Raio-X fica completo e destravam treino por habilidade, banco por assunto, incidência e o perfil por área. Erro encontrado depois se corrige com `correct_published_item` (versão nova).

**Agora: polimento do site**, pedido por Guto em 16/11 e aprovado inteiro ("pode aplicar tudo"). Plano em etapas P1 a P8 em `docs/plan/polimento.md`, com registro do que foi feito. **Polimento concluído e publicado (P1 a P8, 16 e 17/11)**, com as exceções registradas em `docs/plan/polimento.md` (seção Registro): base visual e Mais; abertura do Dia D; Estudar em três portas com sugestão e treino na medida; horários rápidos, marcar no dia e caminho da redação; grupos com placar semanal de tempo, aplauso, duelo de tempo e resumo; Progresso com perfil por área e tema, padrão de erro, ritmo, melhor horário e últimas semanas. Matriz de acesso 325/325; 158 testes de unidade. Ficou de fora: revisão com intervalo ajustável (falta histórico para calibrar), Rotina como grade visual e evolução da nota no tempo. **Pendências anotadas por Guto em 17/11** (fazer depois da sessão 4; detalhes no fim de `docs/plan/polimento.md`): horas por semana menores na ficha (ele estuda cerca de 2 h); tirar do Mais os itens de editor e de desenvolvimento; dar mais destaque aos grupos; tempo de estudo guardado sozinho e disputa de tempo sem precisar convidar. **Sessão 4 feita e publicada (17/11), com a confirmação de Guto para as migrações que apagam contas.** Clube por convite: você é o dono (`/mais/clube`, só aparece para você): cria convites (link `/convite/<código>`, 1 a 5 usos, 1 a 30 dias, até 5 convidados), vê as contas com o último acesso e a cota de IA do mês, suspende, reativa ou remove apagando todos os dados (confirmação digitada). Quem entra por convite aceita os termos (`/termos`, públicos) e ganha cota de US$ 1,50 por mês, dentro do teto de US$ 10 do clube. Cada conta tem **Mais › Conta e dados**: cota do mês, termos aceitos, baixar todos os dados (JSON com redações e links das fotos) e excluir a conta. Decisões em `docs/decisions/0002-conta-supabase.md`, itens 22 a 28. Conferido no navegador de ponta a ponta com uma conta criada por convite (criada, exportada, suspensa, reativada e excluída por ela mesma; nada sobrou no banco) e testado no banco em transações desfeitas. Matriz de acesso 345/345; 162 testes de unidade; `audit:ui` 76 aprovados na rodada cheia com 4 falhas de carga (repetidas: 28 de 28). Não validado em uso real: a cota bloqueando uma chamada de IA (depende da chave de IA, ainda não ligada); o convite com uma pessoa de verdade. **Pendências de 17/11 feitas e publicadas** (horas menores na ficha; Mais só com ajuda, conta e clube; Grupos na navegação e na mesa; tempo de estudo automático e ranking do grupo sem convite, com opção de sair). Registro no fim de `docs/plan/polimento.md`. **Próximo: as lições** (ensinar, não só exercitar), nessa ordem ou na que Guto preferir.

**Sessão 7: piloto das lições, feito e publicado (17/11)**, por autorização permanente de Guto. Três lições em `/estudar/licoes`, pela porta "Aprender", agora a primeira de Estudar: Porcentagem, Leitura de gráficos e Comando em Linguagens. Cada uma segue a seção 2A.2 do plano:
- pergunta de entrada: quem acerta pode pular para as questões; quem erra recebe um exemplo a mais na explicação;
- o essencial, com exemplo antes da regra;
- exemplo resolvido sobre uma questão real do banco, com o gabarito circulado e os passos;
- exemplo com lacunas sobre outra questão real: resposta numérica em formato brasileiro ou escolha, dica no erro, "ver a resposta" depois de dois erros;
- "Sozinho": abre uma sessão de treino com 2 ou 3 questões reais escolhidas, e o banco filtrado pelo assunto;
- pegadinhas, com a porcentagem dos microdados do Inep que marcou cada distrator;
- cartões de resumo.

Em cada parte há "Entendi", "Confuso aqui" e "Chato", com nota opcional (tabela `lesson_feedback`; cada conta só vê e muda as próprias). Em tela larga, um índice fixo mostra as partes e o que já foi marcado. Conteúdo em `apps/web/src/lib/lessons/content/`, checado por `lib/lessons/style.ts` nos testes: palavras proibidas, frase até 32 palavras, parágrafo até 75, sem exclamação, emoji ou pergunta de abertura, e o treino não repete as questões dos exemplos e das pegadinhas.

Verificações: `pnpm check` (173 testes do app), build, matriz de acesso **361/361** (10 novas para as marcações), `audit:ui` **103 aprovados e 1 pulado**, com a lição em todas as larguras, temas, zoom, teclado e toque do iPhone, e um teste de ponta a ponta (as questões reais carregam, as lacunas aceitam "29.424" e "R$ 245,20", o treino abre).

Pendente no piloto: "para ir além" ficou de fora, porque nenhum link de aula foi conferido (não se inventa link); os cartões só aparecem na lição e entram na revisão espaçada quando a lição sair do piloto; os componentes interativos são a sessão 8.

Corrigido no caminho: depois de "Refazer plano de hoje", o aviso "Plano montado." aparecia antes de o plano novo chegar à tela, e "Começar foco" nesse instante apontava para um bloco já trocado ("Não foi possível registrar agora"). Agora o aviso entra junto com o plano novo; se o bloco tiver saído do plano, a mensagem diz isso e a tela se atualiza.

**Sessão 8, primeira leva (17/11), publicada:** um recurso por lição, só onde a seção 2A.3 justifica, com a dificuldade escrita no próprio conteúdo (`resource.difficulty`). Componentes em `components/lessons/resources.tsx`, todos por teclado e toque, sem movimento e com texto equivalente:
- Porcentagem: **controle deslizante** de aumento e desconto sobre R$ 100, com barras e a conta escrita (10% e 10% dão R$ 99).
- Leitura de gráficos: **gráfico em etapas** (título, eixo, legenda, o número pedido), com marca-texto em cada ponto. Dados de exemplo, ditos na tela como inventados; tabela equivalente para leitor de tela.
- Comando em Linguagens: **grifo no comando**. O aluno toca nas palavras, compara com o grifo revisado e vê o que faltou e o que não precisava. Os três comandos são exemplos no estilo do Enem, não questões reais.

A checagem de estilo cobre também os textos dos recursos. Faltam linha do tempo e mapa (servem a História e Geografia, nas lições em lote).

**Próximo: Guto lê as três lições e marca as partes.** Com as marcações, ajustar o molde e seguir para a sessão 8 (componentes de lição) e depois para as lições em lote (9 a 11).

**Sessão 2 (Opus 5.5) feita em 16/11: árvore de conteúdos e anotação das 366.**
- Árvore: os 379 objetos de conhecimento do anexo da matriz v1 (página a página, `tools/ingest/objetos.py` → `data/matriz/enem-objetos-v1.json`) viraram `subjects` com código curto (`MT.1.2.4`), em área → disciplina (só Natureza divide) → tema → objeto. Onde o objeto oficial junta vários conteúdos (sobretudo Matemática), há 26 subdivisões do Resolve, marcadas como tal (`data/matriz/assuntos-resolve-v1.json`). Filosofia e Sociologia não têm objeto próprio no anexo: essas questões usam o objeto mais próximo e trazem a dúvida registrada.
- Anotação: as 366 questões publicadas têm proposta completa em `item_annotation_proposals` (habilidade principal e secundária, assunto, dependência de conteúdo, trecho de evidência, tipo e justificativa de cada distrator, resolução passo a passo), feita lendo cada questão e olhando as figuras quando necessário. Fonte versionada em `data/editorial/anotacoes/*.jsonl`; carga com `tools/ingest/anotar.py` (confere cada trecho no texto e as letras). 46 propostas trazem uma dúvida para a conferência.
- Nada disso chega ao aluno ainda: a aprovação é do editor (`approve_item_annotation`, que grava tudo de uma vez numa versão publicada com anotação pendente; `return_item_annotation` devolve com motivo). Testado em transação desfeita. Matriz de acesso 279/279: conta comum não lê as propostas (trazem o gabarito).
- A tela de conferência veio na sessão 3 (acima). Assim que as propostas forem aprovadas, destravam treino por habilidade, banco por assunto, incidência, Raio-X completo e o perfil por área pedido por Guto.

Roteiro em `docs/plan/plano-v2.md`, seção 8. **Sessão 1 (Opus 5.5) feita em 15/11**: microdados, parâmetros, validação da TRI, nota do Dia D, taxa de acerto no Raio-X. 

Para outras edições (2023, 2022… e o banco 2015–2025 do plano), os microdados seguem o mesmo endereço; `tri_inep.py` já faz provas, leitura, validação e carga assim que os cadernos da edição estiverem no banco. Os zips não ficam no repositório; baixar de novo leva uns 10 minutos por edição.

Pedido de Guto (16/11/2026), a fazer depois da etiquetagem: **perfil por área e assunto**. A partir dos acertos e erros (e da nota TRI de cada área), mostrar onde a pessoa vai bem e onde vai mal ("Humanas: vai bem; Exatas: precisa de reforço"), em linguagem simples, para ela se enxergar e até para ajudar a pensar em curso e profissão. O mapa de habilidades atual não ficou claro para ele: explicar ou substituir por essa visão.

Outros passos sem bloqueio externo:
- fichas de cinco minutos com fonte (item 9);
- rodar de novo `audit:ui` com os dados reais (as telas de Diagnóstico e Dia D não estão na suíte; conferidas à parte com axe em 15/11).

Publicação: por autorização permanente de Guto (11/11/2026), o trabalho verificado vai direto para `claude/new-session-vhzm54` (Vercel). As sessões 1 (15/11), 2 e 3 (16/11) foram publicadas assim; os dados de TRI e taxas e as propostas de anotação foram carregados com a conta de editor de teste.

Lembretes:
- Migrações sem `delete`/`drop`; tabela nova revoga `anon` e entra na matriz.
- Antes de cada commit: `git checkout apps/web/next-env.d.ts; rm -f apps/web/AGENTS.md`.
- Ambiente local: `apps/web/.env.local` e senhas das contas de teste por `tools/dev/test-accounts.mjs`.
