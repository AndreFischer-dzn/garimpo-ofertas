# Como ler os sinais de escala

A lógica: quem paga anúncio todo dia por semanas só continua se está vendendo. A
Biblioteca de Anúncios não mostra gasto nem vendas de anúncios comerciais no Brasil, então
a escala é **inferida** por sinais indiretos. Trate como evidência forte, não como prova.

## Os sinais

| Sinal | Campo no relatório | Leitura |
|---|---|---|
| Anúncios ativos da oferta | `anuncios_estimados` | 5+ = testando com verba · 20+ = escalando · 50+ = escalada forte |
| Anúncios na conta toda | `ativos_no_anunciante` | conta com centenas de anúncios = operação grande (pode ter vários produtos) |
| Anúncio mais antigo ainda no ar | `dias_max` | 14+ dias = já se pagou várias vezes · 60+ = oferta perene |
| Criativos novos em 7 dias | `novos_7d` | continua investindo e testando agora |
| Variações do mesmo criativo | entra em `anuncios_estimados` | "N anúncios usam esse criativo" = duplicando o que funciona |
| Várias contas → mesmo destino | `n_paginas` > 1 | a mesma oferta rodando em perfis diferentes (escala horizontal ou afiliados) |
| Vários vídeos testados | `criativos_video` | operação madura de criativo |
| Crescimento desde a última mineração | `variacao_desde_ultima` | "ESCALANDO AGORA" = acelerou desde a última vez que você minerou |
| Anúncios no domínio (busca pelo domínio) | `anuncios_no_dominio`, `anunciantes_no_dominio` | conta a oferta inteira, inclusive afiliados; 2+ contas no mesmo domínio = afiliados ou várias BMs (forte) |
| Rede de páginas com a mesma copy | `n_paginas` > 1 em ofertas `x1:` | mesma oferta X1 rodando em várias páginas: escala horizontal |
| Estrutura de copy low ticket | `por_que_infoproduto` com `copy: ...` | "+100 receitas", "de R$ 97 por R$ 19", "ideal para", "veja por dentro": confirma infoproduto |

## Score (0–100) e temperatura

- **Score** = escala (até 40) + tempo no ar (até 25) + criativos novos (até 20) + diversidade (até 15). Ordena o ranking.
- **Temperatura** (coluna, não muda a ordem):
  - 🔥 **QUENTE**: 20+ anúncios **e** 3+ novos em 7 dias → validada e acelerando.
  - 🌤️ **MORNA**: 8+ anúncios, ou oferta nova com 3+ criativos novos → validada estável, ou começando a pegar.
  - ❄️ **FRIA**: pouca coisa → só referência de ângulo e criativo.

Os limites ficam em `config.example.json → temperatura` e podem ser ajustados em `garimpo/config.json`.

## Combinações

- **Score alto + 🔥** → prioridade para estudar e modelar.
- **Score alto + 🌤️ sem criativos novos** → validada, mas pode estar saturando. Minere de novo em 7 dias e compare.
- **Score baixo + 🌤️ com criativos novos** → oferta nova ganhando tração. Entrar cedo é vantagem, mas o risco é maior.
- **Muitos anunciantes com o mesmo formato e ângulo** → nicho em corrida; janela curta. Só entre com um ângulo diferente.

## Limitações honestas

- A busca por termo mostra só os anúncios que contêm aquele termo. O total real da conta vem com `--aprofundar` ou `--pagina-id`, e o da oferta inteira com `--aprofundar-dominio`.
- X1 (WhatsApp) não tem página de vendas: preço e entrega só aparecem na conversa. Trate o preço como `[hipótese]`.
- urlscan e Reclame Aqui são sinais **de fora** da Meta: servem para achar nomes e domínios, não para medir escala. Confirme sempre na Biblioteca.
- Anúncio no ar não é anúncio lucrativo: há quem deixe anúncio ruim rodando com verba baixa. Por isso o peso de tempo + criativos novos.
- A contagem muda rápido em low ticket. Todo relatório tem data; não decida com mineração de semanas atrás.
