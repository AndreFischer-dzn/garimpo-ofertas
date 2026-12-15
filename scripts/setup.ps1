# Instala o que o Garimpo de Ofertas precisa no Windows: Playwright + Chromium.
# Uso: powershell -ExecutionPolicy Bypass -File setup.ps1
$py = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $py) { $py = (Get-Command py -ErrorAction SilentlyContinue) }
if (-not $py) {
  Write-Host "Python não encontrado. Instale em https://www.python.org/downloads/ (marque 'Add to PATH') e rode de novo."
  exit 1
}
$exe = $py.Source
& $exe -c "import playwright" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Instalando Playwright..."
  & $exe -m pip install --user playwright
}
Write-Host "Baixando o Chromium do Playwright (uma vez só)..."
& $exe -m playwright install chromium
Write-Host "Pronto."
