# Garimpo de Ofertas

Skill para o **Claude Code** que minera ofertas de infoproduto escaladas (low, médio e high ticket)
e ajuda a montar uma oferta própria, diferente da que você estudou.

## O que faz

- **Biblioteca de Anúncios da Meta**: anúncios ativos, dias no ar, criativos novos, contas e domínio por oferta,
  ranking com temperatura (quente / morna / fria). Inclui quem vende pelo WhatsApp (X1).
  Fonte alternativa por API (ScrapeCreators) quando a Meta limita o navegador.
- **urlscan.io**: páginas novas ligadas a checkouts e UTMify.
- **Reclame Aqui**: produtos digitais com muitas reclamações recentes.
- **Raio-x** das páginas de vendas, **radar** de quem cresceu, **favoritos** e **calculadora de funil** (CPA e ROAS de equilíbrio).
- Regras embutidas: modelar em vez de copiar, alerta de promessa arriscada e pausas entre as buscas.

## Instalar

```powershell
git clone https://github.com/AndreFischer-dzn/garimpo-ofertas "$HOME\.claude\skills\garimpo-ofertas"
powershell -ExecutionPolicy Bypass -File "$HOME\.claude\skills\garimpo-ofertas\scripts\setup.ps1"
```

No Mac/Linux, clone em `~/.claude/skills/garimpo-ofertas` e rode `bash scripts/setup.sh`.
Depois abra o Claude Code numa pasta de trabalho e peça: "minera ofertas escaladas de receitas fit".

Guia completo: [LEIA-ME.md](LEIA-ME.md).

## Avisos

- Os números são sinais indiretos de escala, não faturamento.
- A coleta automatizada da Biblioteca e do Reclame Aqui é limitada pelos termos desses sites: use com moderação.
- Modele a oferta, não copie texto, criativos, marca ou conteúdo de terceiros.

## Licença

[MIT](LICENSE)
