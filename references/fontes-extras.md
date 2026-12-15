# Fontes além da Biblioteca da Meta (manuais)

Use para confirmar uma oferta ou achar ideias que ainda não estão na Meta.

## Com script

| Fonte | Script | O que traz | Limites |
|---|---|---|---|
| **urlscan.io** | `minerar_urlscan.py` | páginas com UTMify (tráfego pago), páginas que carregam checkout, e páginas de checkout (título = produto), com idade do domínio | busca pública ~30/min, 100 resultados por busca sem chave; pausa de 2,5 s; chave opcional `URLSCAN_API_KEY` |
| **Reclame Aqui** | `minerar_reclameaqui.py` | reclamações recentes das plataformas (Kiwify, Hotmart, Eduzz, Cakto...) → nomes de produto por nicho, e o total de reclamações em 6 meses | só a 1ª página de cada empresa; Cloudflare costuma bloquear da 2ª empresa em diante no modo invisível → `--visivel` ou links à mão |
| **ScrapeCreators** (API) | `minerar.py --fonte api` | a mesma Biblioteca da Meta, sem navegador, quando a Meta bloqueia o IP | paga: 1 crédito por página de resultado (100 grátis no cadastro); chave em `SCRAPECREATORS_API_KEY` |

## Manuais (navegador)

Abra no navegador (Claude in Chrome, navegador do app ou à mão).

| Fonte | Para quê | Como |
|---|---|---|
| **Reclame Aqui (leitura à mão)** | Volume de vendas e pontos fracos da concorrência | Busque o nome do produto, do vendedor ou "hotmart"/"kiwify" + tema. Leia o que os compradores reclamam: é a lista de melhorias da sua versão. |
| **TikTok Creative Center** (Top Ads) | Criativos que performam no TikTok | ads.tiktok.com/business/creativecenter → Top Ads, filtre país e setor "Educação"/"Serviços". |
| **Google Ads Transparency** | Se a oferta também roda no Google/YouTube | adstransparency.google.com → busque o domínio da página de destino. Rodar em dois canais = oferta forte. |
| **Marketplaces de produtores** | Ranking e "mais vendidos" | Marketplace da Hotmart (temperatura), Kiwify, Eduzz, ClickBank (gravity) e Digistore24 lá fora. |
| **YouTube / TikTok orgânico** | Demanda e linguagem do público | Vídeos virais sobre o tema e os comentários pedindo material. |
| **Google Trends** | Tendência do tema | trends.google.com, compare com um tema de referência. |

## Ordem sugerida

1. Minerar na Meta (script) → top 5. Em paralelo, urlscan e Reclame Aqui para achar nomes e domínios novos.
2. Raio-x das páginas (script).
3. Para o top 2: Reclame Aqui + Google Ads Transparency + Trends.
4. Decidir e escrever o brief (ver `validar-e-modelar.md`).

## Reclame Aqui: slugs das plataformas

O script usa estes slugs (`/empresa/<slug>/lista-reclamacoes/`): kiwify, hotmart, eduzz, cakto, monetizze,
perfect-pay, ticto, braip, greenn, kirvano, lastlink, hubla. Só **kiwify** foi confirmado lendo de verdade
(2026-12-15). Se uma plataforma vier como `nao_existe`, abra reclameaqui.com.br, busque o nome e passe o
slug certo com `--empresa <slug>`.
