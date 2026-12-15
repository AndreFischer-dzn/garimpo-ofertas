# Validar a demanda e modelar a SUA versão

## 1. Validar fora da Meta (10 minutos)

Antes de criar qualquer coisa, confirme que o tema tem procura além dos anúncios:

- **Google Trends**: compare o tema com um tema de referência já escalado. Tendência caindo há 12 meses = cuidado.
- **Autocomplete** do Google, YouTube e TikTok: descubra **as palavras que o público usa** (vão para a headline e para as buscas).
- **Volume de busca** (Keyword Planner, Ubersuggest) quando possível: 3 a 5 mil buscas/mês no tema já é um bom piso.
- **Comentários** em posts orgânicos e nos próprios anúncios: "quero", "link?", "quanto?" = demanda; "golpe", "não recebi" = problema na oferta (e chance para você fazer melhor).
- **Reclame Aqui**: busque o nome do produto/vendedor. Muitas reclamações também indicam volume de vendas — e mostram exatamente o que os compradores odiaram.

## 2. Desmontar a oferta de referência (raio-x)

Rode `raio_x.py` no top 3–5 e preencha, para cada uma:

| Item | O que anotar |
|---|---|
| Promessa central | resultado + prazo + para quem |
| Mecanismo | o "como" que torna a promessa crível (método, formato, tecnologia) |
| Formato e entrega | PDF, app, área de membros, WhatsApp, vídeo |
| Preço e parcelamento | preço cheio, preço de oferta, parcelas |
| Bônus | quantos e de que tipo |
| Garantia | dias e condições |
| Funil | página curta, VSL, quiz, carta longa; order bump/upsell se der para ver |
| Prova | depoimentos, números, autoridade |
| Ângulos dos criativos | dor, desejo, curiosidade, antes/depois, demonstração |
| Pontos fracos | o que os comentários e o Reclame Aqui criticam |

## 3. Modelar = mesma demanda, oferta própria

**Pode** aproveitar: o nicho, a demanda comprovada, a faixa de preço, o tipo de formato,
a estrutura genérica do funil, a ideia de ter bônus e garantia.

**Não pode**: copiar texto, imagens, vídeos, nome, marca, logotipo, design da página,
depoimentos ou o conteúdo do produto. Isso viola direitos autorais e marca, faz a Meta
reprovar anúncios e derrubar contas, e gera chargeback e reclamação.

Como diferenciar (escolha pelo menos 2):

- **Ângulo novo**: outra dor ou outro desejo do mesmo público.
- **Recorte de público**: "para iniciantes", "para mães", "para 50+", "para quem trabalha fora".
- **Mecanismo próprio**: um nome e uma lógica de método que sejam seus.
- **Formato melhor**: app em vez de PDF, vídeo curto em vez de apostila, checklist + planilha.
- **Oferta mais forte**: bônus que resolvem as objeções que você viu nos comentários; garantia clara.
- **Experiência melhor**: entrega imediata e sem atrito, suporte, atualização — onde a concorrência falha.

## 4. Brief da sua oferta (entregável)

Ao final, gere `garimpo/projetos/<nome>/brief.md` com:

```markdown
# <Nome da sua oferta>
Referências estudadas: <links da Biblioteca + data da mineração>
Demanda: <sinais: anúncios, dias, trends, comentários>

## Público e dor
## Promessa (resultado + prazo + para quem) — sem promessa proibida
## Mecanismo próprio
## Formato e entrega
## Conteúdo do produto (sumário)
## Preço, parcelas, order bump e upsell
## Bônus (cada um resolve uma objeção)
## Garantia
## Diferenciais frente às referências
## 5 ângulos de criativo + 3 ganchos por ângulo
## Riscos (políticas da Meta, saturação, compliance)
## Próximos passos (MVP em até 7 dias)
```


## Conta rápida antes de escolher (regras práticas do mercado low ticket)

- **Ticket mínimo ≈ CPM em reais.** Com CPM de R$ 20, um produto de R$ 9,90 sem order bump dificilmente
  se paga; some order bumps e upsell para chegar no ticket médio. Use o CPM do nicho/país como piso.
- **Não rode no país de onde a oferta foi modelada** se puder evitar: minerar no Brasil e vender em
  Portugal/LATAM (ou o contrário) evita disputar leilão com quem já escalou.
- **X1 (WhatsApp)**: a mesma oferta pode virar página própria + checkout, com entrega automática — é um
  diferencial legítimo frente a quem vende "receba antes, pague depois".
- Tudo isso é estimativa: marque como `[hipótese]` até ter os números do seu próprio teste.
