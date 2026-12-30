# Instalador do Organizador de Fotos. Pergunta antes de cada item e usa só fontes oficiais (winget e PyPI).
# -Verificar mostra o que falta, sem instalar nada.
param([switch]$Verificar)
$ErrorActionPreference = 'Continue'  # no PowerShell 5.1, 'Stop' trataria avisos dos programas como falha
$app = $PSScriptRoot
$venv = Join-Path $app '.venv'
$pyVenv = Join-Path $venv 'Scripts\python.exe'
$requisitos = Join-Path $app 'requisitos.txt'

function Perguntar($texto) {
    if ($Verificar) { Write-Host "  (verificação: não vou instalar) $texto"; return $false }
    do { $r = Read-Host "$texto [S/N]" } until ($r -match '^\s*[sSnN]')
    return $r -match '^\s*[sS]'
}
function Atualizar-Caminho {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Achar-Python {
    # O "python" da loja da Microsoft pode ser só um atalho vazio: por isso cada candidato é executado de verdade.
    $lista = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $lista += , @('py', '-3') }
    foreach ($c in @(Get-Command python -All -ErrorAction SilentlyContinue)) { $lista += , @($c.Source) }
    foreach ($p in @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue)) { $lista += , @($p.FullName) }
    foreach ($c in $lista) {
        try {
            $extra = @($c | Select-Object -Skip 1)
            $r = & $c[0] @extra -I -c "import sys,tkinter;print(sys.executable if (3,12)<=sys.version_info<(3,16) and sys.maxsize>2**32 else '')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $r) { return "$r".Trim() }
        } catch { }
    }
    return $null
}
function Instalar($id, $nome, $site) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host "  Este Windows não tem o winget. Baixe o $nome em $site, instale e abra este instalador de novo." -ForegroundColor Yellow
        return
    }
    # Sem aceitar termos em nome da pessoa: se houver algum, o próprio winget pergunta.
    winget install --id $id --exact --source winget | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "  A instalação do $nome não terminou. Tente de novo ou baixe em $site." -ForegroundColor Yellow }
    Atualizar-Caminho
}
function Tem-Bibliotecas {
    # Exige exatamente as versões de requisitos.txt; uma instalação antiga é atualizada.
    if (-not (Test-Path $pyVenv)) { return $false }
    & $pyVenv -I -c "import re,sys,importlib.metadata as m;import PIL,pillow_heif;sys.exit(any(m.version(a)!=b for a,b in re.findall(r'(?m)^([\w-]+)==([\d.]+)',open(sys.argv[1]).read())))" $requisitos 2>$null
    return $LASTEXITCODE -eq 0
}
function Ollama-Ligado {
    try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 } catch { $null }
}

Write-Host "`nORGANIZADOR DE FOTOS - instalação" -ForegroundColor Cyan
Write-Host "Vou conferir o que falta e perguntar antes de instalar cada item.`n"
Atualizar-Caminho

Write-Host '1. Python (obrigatório): executa o programa.'
$py = Achar-Python
if ($py) { Write-Host '  Já instalado.' -ForegroundColor Green }
elseif (Perguntar '  Instalar o Python 3.13? Fonte: python.org, pelo winget.') { Instalar 'Python.Python.3.13' 'Python' 'https://www.python.org/downloads/'; $py = Achar-Python }

Write-Host "`
2. Pillow e pillow-heif (obrigatório): leem as fotos, inclusive as HEIC do iPhone."
$temBib = Tem-Bibliotecas
if ($temBib) { Write-Host '  Já instalados.' -ForegroundColor Green }
elseif (-not $py) { Write-Host '  Precisam do Python. Instale-o e abra este instalador de novo.' -ForegroundColor Yellow }
elseif (Perguntar '  Instalar? Fonte: pypi.org. Ficam só dentro da pasta deste programa.') {
    & $py -I -m venv $venv
    if ($LASTEXITCODE -eq 0) { & $pyVenv -I -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --only-binary :all: --require-hashes -r $requisitos | Out-Host }  # o pip recusa qualquer arquivo diferente do conferido
    $temBib = Tem-Bibliotecas
}

Write-Host "`
3. FFmpeg (recomendado): lê a data dos vídeos e mostra as miniaturas."
if ((Get-Command ffprobe -ErrorAction SilentlyContinue) -and (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Write-Host '  Já instalado.' -ForegroundColor Green }
elseif (Perguntar '  Instalar o FFmpeg? Fonte: gyan.dev, pelo winget.') { Instalar 'Gyan.FFmpeg' 'FFmpeg' 'https://ffmpeg.org/download.html' }

Write-Host "`
4. Ollama (opcional): IA que roda neste computador e reconhece capturas, memes e documentos."
Write-Host '  Sem ele, tudo funciona, mas esses casos dependem do nome do arquivo e da sua revisão.'
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) { Write-Host '  Já instalado.' -ForegroundColor Green }
elseif (Perguntar '  Instalar o Ollama? Fonte: ollama.com, pelo winget. O download é grande.') { Instalar 'Ollama.Ollama' 'Ollama' 'https://ollama.com/download'; $ollama = Get-Command ollama -ErrorAction SilentlyContinue }

if ($ollama) {
    Write-Host "`
5. Modelo de IA (opcional): o arquivo que o Ollama usa para ver as fotos."
    $r = Ollama-Ligado
    if (-not $r) { Write-Host '  O Ollama está fechado. Abra-o pelo menu Iniciar e rode este instalador de novo para baixar um modelo.' -ForegroundColor Yellow }
    else {
        $tem = @($r.models | ForEach-Object { $_.name })
        foreach ($m in @(@('qwen3-vl:4b-instruct', '3,3 GB', 'menor e mais rápido, para placas de vídeo com 6 GB ou mais'), @('qwen3-vl:8b-instruct', '6,2 GB', 'maior e mais cuidadoso, para placas com 10 GB ou mais'))) {
            if ($tem -contains $m[0]) { Write-Host "  $($m[0]): já baixado." -ForegroundColor Green }
            elseif (Perguntar "  Baixar $($m[0]) ($($m[1]))? É o $($m[2]).") { ollama pull $m[0] | Out-Host }
        }
    }
}

Write-Host ''
if ($temBib) { Write-Host 'Pronto. Abra o arquivo 2_Organizar para começar.' -ForegroundColor Green }
elseif ($Verificar) { Write-Host 'Verificação concluída. Nada foi instalado.' }
else { Write-Host 'Ainda falta um item obrigatório. Veja as mensagens acima.' -ForegroundColor Yellow; exit 1 }
