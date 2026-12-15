#!/usr/bin/env bash
# Instala o que o Garimpo de Ofertas precisa: Playwright + Chromium.
# Uso: bash setup.sh            (verifica e instala)
#      bash setup.sh --checar   (só verifica)
set -e
PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then
  echo "Python 3 não encontrado. Instale em https://www.python.org/downloads/ e rode de novo."; exit 1
fi
if "$PY" -c "import playwright" 2>/dev/null; then
  echo "Playwright: ok"
  [ "$1" = "--checar" ] && exit 0
else
  [ "$1" = "--checar" ] && { echo "Playwright: falta instalar"; exit 1; }
  echo "Instalando Playwright..."
  "$PY" -m pip install --user playwright 2>/dev/null || "$PY" -m pip install --user --break-system-packages playwright
fi
echo "Baixando o Chromium do Playwright (uma vez só)..."
"$PY" -m playwright install chromium
echo "Pronto."
