---
name: garimpo-ofertas
description: Minera ofertas de infoproduto escaladas (low, médio e high ticket) na Biblioteca de Anúncios da Meta (navegador ou API ScrapeCreators), no urlscan.io (páginas novas ligadas a checkouts e UTMify) e no Reclame Aqui (produtos com muitas reclamações recentes), ranqueia por sinais de escala, faz raio-x das páginas de vendas e ajuda a modelar uma oferta própria. Use quando a pessoa disser "minerar ofertas", "achar oferta escalada", "o que está vendendo em X", "espionar anunciante", "oferta para modelar", "garimpo", "urlscan", "reclame aqui" ou /garimpo-ofertas.
---

# Garimpo de Ofertas

Achar o que **já está vendendo** antes de criar um infoproduto, e transformar isso numa
oferta **própria**. Quem paga anúncio todo dia por semanas validou a demanda; a sua parte é
entrar com uma versão melhor e diferente, nunca com uma cópia.

`$SKILL` = a pasta desta skill (onde está este arquivo). Os resultados ficam em
`./garimpo/` na pasta onde o Claude Code está aberto. Nos comandos abaixo, use `python3`
no lugar de `python` se o sistema for Mac/Linux e `python` não existir.

## Menu

Se a pessoa não disse o que quer, mostre:

```
[1] Configurar (primeira vez)
[2] Minerar ofertas escaladas (Biblioteca da Meta)
[3] Espionar um anunciante (todos os anúncios dele)
[4] Raio-x das páginas de vendas
[5] Validar e escolher a oferta
[6] Modelar minha versão (brief)
[7] Páginas novas pelo urlscan.io (checkouts e UTMify)
[8] Produtos com muitas reclamações (Reclame Aqui)
[9] Radar: quem cresceu e quais buscas rendem
[10] Favoritos (swipe file de estudo)
[11] Calculadora de funil (CPA e ROAS de equilíbrio)
```

Fluxo normal: 1 → 2 → 4 → 5 → 6. As opções 7 e 8 acham **nomes e domínios** que ainda não
apareceram na Meta; confirme cada achado na Biblioteca (opção 2 com o nome/domínio como termo).
Ao terminar cada etapa, ofereça a próxima.

## [1] Configurar

1. Rode `bash "$SKILL/scripts/setup.sh" --checar` (Windows: `python -c "import playwright"`).
   Se faltar, rode `bash "$SKILL/scripts/setup.sh"` (Windows: `powershell -ExecutionPolicy Bypass -File "$SKILL/scripts/setup.ps1"`).
2. Pergunte (um card, no máximo 3 perguntas): país onde vai vender, faixa de preço que
   quer trabalhar, nichos de interesse (ou "qualquer um"). Salve só o que mudar do padrão
   em `garimpo/config.json` (chaves de `$SKILL/config.example.json`: `pais`, `moeda`,
   `preco_low_min`, `preco_low_max`, `nichos_foco`, `temperatura`...).

## [2] Minerar

1. Leia `$SKILL/references/termos-e-nichos.md`. Monte **4 a 8 buscas por nicho** combinando
   âncora de oferta + termo do nicho (+ checkout/formato). Mostre as buscas em uma linha e siga.
2. Rode:
   ```bash
   python "$SKILL/scripts/minerar.py" --termo '"acesso imediato" receitas fit' --termo "receitas fit pdf" \
     --termo 'kiwify marmitas' --pais BR --aprofundar 5
   ```
   - Muitos termos: salve em `garimpo/termos.txt` e use `--termos-arquivo garimpo/termos.txt`.
   - Outros mercados: `--pais PT,ES,MX,US` com os termos traduzidos (tabela no arquivo de termos).
   - Só vídeos (para estudar criativos): `--midia video`.
   - `--aprofundar-dominio 3`: busca o **domínio** das 3 melhores ofertas na Biblioteca e conta todos os
     anúncios que levam para lá (pega afiliados e outras contas). Pula X1 e domínios compartilhados
     (kiwify.app, vercel.app...), onde a contagem misturaria produtos. Soma ~30 s por domínio.
   - `--baixar-thumbs`: salva as miniaturas do top 10 em `<pasta>/thumbs/` **só para estudar o padrão
     visual**. Abra cada imagem com a leitura de imagem e compare com as assinaturas de
     `$SKILL/references/padroes-visuais.json` (BATE / PARCIAL / NÃO + o que viu). Serve para decidir o
     FORMATO do criativo próprio; nunca use a imagem como criativo.
   - Vendas pelo WhatsApp (X1, "receba antes, pague depois") entram no ranking com checkout
     `WhatsApp (X1)`, agrupadas por página + copy (mesma copy em várias páginas = rede de páginas).
     Para descartar como antes: `--sem-x1`.
   - Cada oferta traz `tipo_landing` (página de vendas, presell, quiz, VSL, advertorial, checkout, loja
     ou conversa no WhatsApp), deduzido só pelo link. Marcas grandes (lista `marcas_descartar` do
     `sinais.json`) e e-commerce são descartados; a estrutura da copy (gancho em pergunta, lista com emoji,
     quantidade + conteúdo, preço âncora, entrega digital, CTA de material, também em EN/ES/FR/DE/IT)
     soma até +3 pontos com os pesos de `padroes_copy`.
   - Depois de mudar `sinais.json`/config: `--reanalisar garimpo/mineracoes/<pasta>` refaz o ranking
     sem abrir a Meta de novo.
   - Cada busca leva ~30–60 s; `--aprofundar N` soma ~20 s por anunciante. Avise a pessoa.
     Rode com timeout longo (10 min) ou em segundo plano; com mais de 8 buscas, divida em lotes.
   - Saída: `garimpo/mineracoes/<data>-<termo>/` com `relatorio.md`, `ofertas.csv`,
     `ofertas.json`, `anuncios.json`, `descartadas.json`. O terminal traz o top 10 em JSON.
3. Se vier `bloqueios` ou 0 anúncios:
   - Rode `python "$SKILL/scripts/minerar.py" --login` com timeout de 6 min (abre o Facebook;
     a pessoa entra uma vez; a sessão fica em `garimpo/sessao.json`) e repita a mineração.
   - Se pedir verificação, repita com `--visivel`.
   - Se aparecer "Rate limit exceeded" (a Meta limitou o IP): espere 15–30 min **ou**, se a pessoa tiver
     chave, use a fonte por API: `--fonte api` (ScrapeCreators, chave na variável `SCRAPECREATORS_API_KEY`).
     **Avise antes que gasta créditos**: 1 crédito por página de resultado (`--paginas-api`, padrão 2) e
     1 por anunciante/domínio aprofundado; o script mostra a estimativa e os créditos restantes.
     Nunca troque para a API sozinho sem a pessoa concordar.
   - Se ainda falhar: `--so-links` gera os links das buscas. Abra com a ferramenta de navegador
     disponível (Claude in Chrome / navegador do app) e anote por anunciante: nome, nº de
     resultados, data "Veiculação iniciada em" do anúncio mais antigo, "N anúncios usam esse
     criativo", link de destino. Último recurso: peça prints à pessoa.
4. **Julgue o resultado** (o script é o primeiro filtro, você é o segundo). Leia
   `$SKILL/references/sinais-de-escala.md` e:
   - descarte o que não é infoproduto (loja, serviço local, político, app de banco...);
   - classifique cada oferta: **Direto** (mesmo problema e público do que a pessoa quer vender),
     **Adjacente** (mesmo tipo de oferta em tema vizinho: serve de estrutura e criativo) ou
     **Ideia de produto** (low ticket escalado em outro tema);
   - marque como "escalada, mas tóxica" quem tiver `alerta` ou promessa proibida (`$SKILL/references/compliance.md`);
   - una linhas que são a mesma oferta em domínios diferentes, se ficar óbvio pela copy.
5. **Entregue sempre neste formato** (dados do `ofertas.json`, sem recalcular nem inventar):

   ```
   🔥 3 quentes · 🌤️ 5 mornas · ❄️ 12 frias   (termos: ...; país: BR; data)
   ```
   | # | Oferta | Anúncios | Temp. | Score | No ar | Novos 7d | Preço | Checkout | Tipo |
   |---|---|---|---|---|---|---|---|---|---|

   - Máximo 10 linhas; anúncios em negrito; link da Biblioteca no nome. Em "Anúncios", acrescente
     `(N na conta)` e `(~N no domínio, K contas)` quando o JSON trouxer esses campos.
   - "Tipo" = Direto / Adjacente / Ideia (seu julgamento). Marque ⚠️ quem tiver `alerta`.
   - Embaixo: 1 linha por oferta do top 5 com o `motivo_temperatura` e se vale estudar.
   - **Top 3 recomendado** com o porquê (escala + encaixe no perfil e na faixa de preço).
   - Alertas: nicho saturado, ofertas tóxicas, bloqueios.
   - Caminho do `relatorio.md`. Pergunte qual oferta aprofundar.

Rodar a mesma mineração dias depois mostra `variacao_desde_ultima` e marca
**ESCALANDO AGORA** quem cresceu (histórico em `garimpo/historico.json`).

## [3] Espionar um anunciante

```bash
python "$SKILL/scripts/minerar.py" --pagina-id <PAGE_ID> --incluir-tudo
```
O `page_id` está em `page_ids` no `ofertas.json` ou no link `view_all_page_id=` da Biblioteca.
Mostra todos os anúncios ativos: produtos diferentes da mesma conta (esteira), variações de
criativo, há quanto tempo cada um roda. Resuma: produtos, ângulos que se repetem, criativo
mais antigo (o campeão), testes recentes.

## [4] Raio-x das páginas

```bash
python "$SKILL/scripts/raio_x.py" --da-mineracao garimpo/mineracoes/<pasta> --top 5
# ou links soltos: python "$SKILL/scripts/raio_x.py" https://... https://...
```
Traz: tipo de funil (quiz, VSL, página curta, carta longa), preços e parcelas, checkout,
player de vídeo, garantia, bônus, prova social, escassez, forma de entrega, títulos, print
e texto da página (`garimpo/raio-x/<data>/`). Leia os `.txt` só para entender a estrutura.
Monte uma tabela comparando as páginas e aponte padrões (preço mais comum, funil dominante,
bônus típicos) e brechas.

## [5] Validar e escolher

Siga a parte 1 e 2 de `$SKILL/references/validar-e-modelar.md` e use
`$SKILL/references/fontes-extras.md` (Reclame Aqui, Google Ads Transparency, Trends,
TikTok Creative Center) com a ferramenta de navegador, se houver. Termine com uma
recomendação clara: **qual oferta modelar, por quê, e o risco principal**. A decisão é da pessoa.

## [6] Modelar minha versão

Siga a parte 3 e 4 de `$SKILL/references/validar-e-modelar.md`. Pergunte o que a pessoa
sabe fazer ou tem de conteúdo, escolha pelo menos 2 diferenciais e escreva
`garimpo/projetos/<nome>/brief.md` no modelo do arquivo. Ofereça em seguida: sumário do
produto, copy da página, roteiros de criativo — sempre texto novo.

## [7] Páginas novas pelo urlscan.io

```bash
python "$SKILL/scripts/minerar_urlscan.py" --dias 14 [--nicho culinaria] [--palavra receitas]
```
Usa a busca pública do urlscan.io (sem cadastro; ~30 buscas/min e até 100 resultados por busca sem chave;
chave opcional em `URLSCAN_API_KEY`). Três buscas, com pausa de 2,5 s entre elas:
- **rastreador**: páginas que carregam a UTMify → alguém rodando tráfego pago para ela;
- **checkout**: páginas que carregam scripts de Hotmart, Kiwify, Cakto, Eduzz...;
- **produto**: páginas de checkout escaneadas → o título é o nome do produto.

Saída em `garimpo/urlscan/<data>-<nicho>/relatorio.md` + `urlscan.json`. Entregue uma tabela por busca
(máx. 10 linhas cada): página/produto, domínio, scans, dias com scan, idade do domínio (**novo** = até 60
dias; "subdomínio" = vercel/netlify, idade desconhecida), nicho e o link `[buscar ads]`. Diga que scan
não é venda: é página que alguém analisou. Ofereça confirmar os 3 melhores na Biblioteca
(`minerar.py --termo "<domínio ou nome do produto>" --incluir-tudo`).

## [8] Reclame Aqui

```bash
python "$SKILL/scripts/minerar_reclameaqui.py" [--nicho culinaria] [--empresa kiwify --empresa hotmart]
```
Lê só a **primeira página pública** de reclamações de cada plataforma (Kiwify, Hotmart, Eduzz, Cakto,
Monetizze, Perfect Pay, Ticto, Braip, Greenn, Kirvano, Lastlink, Hubla), com 8–12 s de pausa entre elas,
e extrai os nomes de produto citados. O Reclame Aqui usa Cloudflare: **quando pedir verificação o script
para na hora** e o relatório traz os links para abrir à mão. Nesse caso ofereça: rodar de novo com
`--visivel` (a pessoa resolve a verificação na janela) ou abrir os links com o navegador do app.
`--so-links` só gera os links. Saída em `garimpo/reclameaqui/<data>/`.
Entregue: plataformas lidas (com "reclamações em 6 meses" do próprio RA), tabela de produtos (menções,
plataforma, nicho, mais recente, `[buscar ads]`) e 3–5 reclamações de exemplo. Reclamação é indício de
volume, não prova, e o que os compradores reclamam é a lista de melhorias da versão própria.

## [9] Radar

```bash
python "$SKILL/scripts/minerar.py" --radar
```
Sem abrir nada: mostra as ofertas que mais cresceram entre as duas últimas medições
(`garimpo/historico.json`) e as buscas que mais renderam quentes/mornas (`garimpo/termos-rendimento.json`).
Use as buscas que rendem como ponto de partida da próxima mineração. Precisa de pelo menos duas
minerações em dias diferentes.

## [10] Favoritos

```bash
python "$SKILL/scripts/favoritos.py" add-rank garimpo/mineracoes/<pasta> 6 --tags "receitas,fit" --nota "olhar a pv"
python "$SKILL/scripts/favoritos.py" listar [--tag fit] [--busca marmita]
python "$SKILL/scripts/favoritos.py" remover <id>
```
Guarda em `garimpo/favoritos.json` só a referência (página, domínio, links da Biblioteca, sinais, nota).
Não guarda criativo nem copy. Ofereça salvar quando a pessoa disser "gostei dessa" ou "guarda essa".

## [11] Calculadora de funil

```bash
python "$SKILL/scripts/calc_funil.py" --preco 17 --bump 9.9 --bump-taxa 0.3 --upsell 37 --upsell-taxa 0.1 [--cpa-atual 9]
```
Dá ticket médio, líquido por venda, CPA e ROAS de equilíbrio e o CPA alvo (margem padrão 30%).
Taxas da plataforma, imposto e reembolso têm padrão (Kiwify ~8,99% + R$ 2,49, Simples 6%, 5%):
pergunte os reais da pessoa se ela souber. Use no passo [5] para checar se o preço da oferta
modelada aguenta o CPM do nicho (ticket mínimo ≈ CPM em reais, ver `validar-e-modelar.md`).

## Regras

- **Modelar, nunca copiar.** Não reutilize texto, imagem, vídeo, nome, marca, design,
  depoimentos ou conteúdo de outra oferta, nem baixe criativos para subir como seus.
  Se a pessoa pedir "clonar" ou "copiar", explique em uma frase o risco (direitos autorais,
  conta da Meta derrubada) e ofereça a versão modelada.
- Promessas de cura, emagrecimento com número/prazo e ganho financeiro garantido não entram
  no brief, mesmo que a referência use.
- Toda contagem tem data e link. Sem evidência = escreva `[hipótese]`.
- Navegador sempre próprio e invisível (Playwright), nunca as abas pessoais da pessoa.
- Miniaturas baixadas (`--baixar-thumbs`) e prints do urlscan são **só para estudo**: nunca viram
  criativo, capa ou imagem da oferta própria.
- API paga (ScrapeCreators) só com a chave da pessoa e depois de avisar que gasta créditos.
- Reclame Aqui e urlscan: respeite as pausas e o limite; se bloquear, pare e entregue os links.
- Pausas entre buscas já estão no script; não rode dezenas de termos de uma vez sem necessidade.
- Os números são sinais indiretos de escala, não faturamento. Diga isso quando alguém tratar como certeza.
