# Garimpo de Ofertas — como instalar

Skill para o **Claude Code** que minera ofertas de infoproduto escaladas na Biblioteca de
Anúncios da Meta, acha páginas novas pelo urlscan.io, acha produtos com muitas reclamações no
Reclame Aqui, faz raio-x das páginas de vendas e ajuda a montar uma oferta própria.

## Você precisa de

- **Claude Code** instalado no computador (Windows, Mac ou Linux).
- **Python 3.9+** (python.org; no Windows marque "Add Python to PATH").
- Opcional: conta na **ScrapeCreators** (para quando a Meta bloquear; paga por crédito).

## Instalação

1. Descompacte este arquivo. Vai aparecer a pasta `garimpo-ofertas`.
2. Copie a pasta para a pasta de skills do Claude Code:
   - **Windows:** `C:\Users\<seu usuário>\.claude\skills\garimpo-ofertas`
   - **Mac/Linux:** `~/.claude/skills/garimpo-ofertas`
   (Se a pasta `skills` não existir, crie.)
3. Instale o navegador que a skill usa (uma vez só):
   - **Windows (PowerShell):** `powershell -ExecutionPolicy Bypass -File "$HOME\.claude\skills\garimpo-ofertas\scripts\setup.ps1"`
   - **Mac/Linux:** `bash ~/.claude/skills/garimpo-ofertas/scripts/setup.sh`
4. Crie uma pasta de trabalho (ex.: `Documentos/ofertas`), abra o Claude Code nela e digite:
   `/garimpo-ofertas`

Ou simplesmente peça: "minera ofertas escaladas de receitas fit".

### Chave da ScrapeCreators (opcional)

Só se a Meta bloquear o navegador ("Rate limit exceeded"). Crie a conta em scrapecreators.com
(100 créditos grátis), copie a chave e defina a variável **uma vez**:
- **Windows (PowerShell):** `[Environment]::SetEnvironmentVariable("SCRAPECREATORS_API_KEY","SUA_CHAVE","User")` e reabra o Claude Code.
- **Mac/Linux:** acrescente `export SCRAPECREATORS_API_KEY=SUA_CHAVE` no `~/.zshrc` ou `~/.bashrc`.
Cada página de resultado gasta 1 crédito; a skill avisa antes e mostra quanto sobrou.

## O que ela faz

1. **Minera na Meta**: anúncios ativos, dias no ar, criativos novos, contas e domínio rodando a mesma
   oferta (🔥 quente / 🌤️ morna / ❄️ fria). Inclui quem vende pelo WhatsApp (X1).
2. **Espiona um anunciante**: todos os anúncios ativos de uma conta.
3. **Raio-x da página**: funil, preço, parcelas, checkout, VSL, garantia, bônus.
4. **Valida e escolhe**: demanda fora da Meta, Reclame Aqui, Trends.
5. **Modela sua versão**: brief de uma oferta própria e diferente (nunca cópia).
6. **urlscan.io**: páginas novas com UTMify ou checkout de infoproduto (grátis).
7. **Reclame Aqui**: produtos digitais com muitas reclamações recentes, por nicho.
8. **Radar**: quem cresceu desde a última mineração e quais buscas mais rendem.
9. **Favoritos**: guarda as ofertas que você quer olhar de novo (só a referência, nunca o criativo).
10. **Calculadora de funil**: ticket médio, CPA e ROAS de equilíbrio com bump, upsell e downsell.

## Se der problema

- **"Playwright não instalado"** → rode o passo 3 de novo.
- **0 anúncios / pediu login** → peça ao Claude "faz o login do garimpo" (abre o Facebook
  para você entrar uma vez; a sessão fica salva em `garimpo/sessao.json` — não compartilhe esse arquivo).
- **"Rate limit exceeded"** → espere 15–30 min ou use a fonte por API (acima).
- **Reclame Aqui pediu verificação** → a skill para e entrega os links; ou rode com a janela visível
  e resolva a verificação você mesmo.
- **Continua bloqueando** → a skill gera os links das buscas para você abrir no navegador.

## Avisos

- Os números são sinais indiretos de escala, não faturamento. Reclamação e scan também.
- A coleta automatizada da Biblioteca e do Reclame Aqui é limitada pelos termos desses sites: use com
  moderação (a skill já faz pausas entre as buscas).
- Modele a oferta, não copie: texto, criativos, miniaturas, marca e conteúdo de outros são protegidos.
  As miniaturas baixadas servem só para estudar o padrão visual.
