# ==============================================================================
# verificar-y-encender.ps1
# Verifica la estación de trabajo (Herdr Core, Go, Gentle AI, Engram, Python)
# y enciende el daemon de memoria persistente Engram antes de abrir Herdr.
# ==============================================================================

$ErrorActionPreference = "Continue"

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  VERIFICACION Y ARRANQUE DE ENTORNO — AGENCY PLATFORM" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host ""

$faltantes = @()

function Mostrar-OK($nombre, $detalle) {
    Write-Host "[OK]   $nombre -> $detalle" -ForegroundColor Green
}

function Mostrar-WARN($nombre, $detalle) {
    Write-Host "[WARN] $nombre -> $detalle" -ForegroundColor Yellow
}

function Mostrar-FAIL($nombre, $detalle) {
    Write-Host "[FAIL] $nombre -> $detalle" -ForegroundColor Red
    $script:faltantes += $nombre
}

# 1. Verificar Git
$gitCmd = Get-Command git -ErrorAction SilentlyContinue
if ($gitCmd) {
    $gitVer = (git --version) -join " "
    Mostrar-OK "Git" $gitVer
} else {
    Mostrar-FAIL "Git" "No instalado. Instalalo antes de usar Worktrees."
}

# 2. Verificar Herdr Core (hc.exe)
$hcCmd = Get-Command hc -ErrorAction SilentlyContinue
$hcPath = $null
if ($hcCmd) {
    $hcPath = $hcCmd.Source
    Mostrar-OK "Herdr Core (hc)" "En PATH: $hcPath"
} else {
    $rutasCandidatas = @(
        "$env:LOCALAPPDATA\Programs\herdr-core\hc.exe",
        "$env:LOCALAPPDATA\Programs\herdr\hc.exe"
    )
    foreach ($ruta in $rutasCandidatas) {
        if (Test-Path $ruta) {
            $hcPath = $ruta
            break
        }
    }
    if (-not $hcPath) {
        $encontrado = Get-ChildItem -Path $env:LOCALAPPDATA, $env:USERPROFILE -Filter "hc.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($encontrado) { $hcPath = $encontrado.FullName }
    }
    if ($hcPath) {
        Mostrar-WARN "Herdr Core (hc)" "No esta en PATH, pero existe en: $hcPath"
    } else {
        Mostrar-FAIL "Herdr Core (hc)" "No encontrado. Revisa guia-trabajo/1-PC-NUEVA-INSTALAR-DESDE-CERO/INSTALAR_HERRAMIENTAS.md"
    }
}

# 3. Verificar Go y Gentle AI
$goCmd = Get-Command go -ErrorAction SilentlyContinue
if ($goCmd) {
    $goVer = (go version) -join " "
    Mostrar-OK "Go" $goVer
} else {
    Mostrar-WARN "Go" "No detectado en PATH (necesario para instalar o actualizar gentle-ai)."
}

$gentleCmd = Get-Command gentle-ai -ErrorAction SilentlyContinue
if ($gentleCmd) {
    $gentleVer = (gentle-ai version 2>$null) -join " "
    Mostrar-OK "Gentle AI" $gentleVer
} else {
    Mostrar-FAIL "Gentle AI" "No detectado. Instala con: go install github.com/gentleman-programming/gentle-ai/cmd/gentle-ai@latest"
}

# 4. Verificar Python
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if ($pyCmd) {
    $pyVer = (python --version 2>&1) -join " "
    Mostrar-OK "Python" $pyVer
} else {
    Mostrar-WARN "Python" "No detectado en PATH (requerido para Backend FastAPI y pytest)."
}

# 5. Verificar y encender Engram v3.x
$engramCmd = Get-Command engram -ErrorAction SilentlyContinue
if ($engramCmd) {
    $engramVer = (engram version 2>$null) -join " "
    Mostrar-OK "Engram CLI" $engramVer

    if (Test-Path ".engram\config.json") {
        Mostrar-OK "Proyecto Engram" "Vinculado (.engram\config.json existe)"
    } else {
        Mostrar-WARN "Proyecto Engram" "Falta .engram\config.json en esta carpeta. Si es proyecto nuevo, corre: engram init agency-platform"
    }

    $psOut = (engram ps 2>&1) -join " "
    if ($psOut -match "running") {
        Mostrar-OK "Engram Daemon" $psOut
    } else {
        Write-Host "[INFO] Encendiendo daemon de Engram (engram run -d)..." -ForegroundColor Cyan
        engram run -d | Out-Null
        Start-Sleep -Seconds 1
        $psOut2 = (engram ps 2>&1) -join " "
        if ($psOut2 -match "running") {
            Mostrar-OK "Engram Daemon" $psOut2
        } else {
            Mostrar-FAIL "Engram Daemon" "No pudo iniciar. Salida: $psOut2"
        }
    }
} else {
    Mostrar-FAIL "Engram CLI" "No instalado o no esta en PATH."
}

# 6. Verificar archivos clave del repositorio (sin imprimir secretos)
if (Test-Path "AGENTS.md") {
    Mostrar-OK "AGENTS.md" "Presente en raiz"
} else {
    Mostrar-WARN "AGENTS.md" "No encontrado en la raiz actual."
}

if (Test-Path ".env") {
    Mostrar-OK ".env" "Archivo local detectado (contenido protegido, no se imprime)"
} else {
    Mostrar-WARN ".env" "No existe todavia. Copia .env.example a .env y coloca tus credenciales antes de correr la app."
}

Write-Host ""
Write-Host "----------------------------------------------------------" -ForegroundColor Cyan
if ($faltantes.Count -eq 0) {
    Write-Host "ENTORNO LISTO." -ForegroundColor Green
    Write-Host "Siguiente paso:" -ForegroundColor White
    Write-Host "  1. Abre Herdr Desktop en esta carpeta con 2 ventanas:" -ForegroundColor Gray
    Write-Host "     - Ventana 1: Panel 1 (Antigravity Orquestador) | Panel 2 (Antigravity Worker) | Panel 3 (OpenCode)" -ForegroundColor Gray
    Write-Host "     - Ventana 2: Terminal libre (pytest/uvicorn) | engram tui" -ForegroundColor Gray
    Write-Host "  2. Pega en Panel 1 el prompt de arranque de: guia-trabajo/3-REANUDAR-PROYECTO-EXISTENTE/REANUDAR_TRABAJO_DIARIO.md" -ForegroundColor Gray
} else {
    Write-Host "FALTAN HERRAMIENTAS: $($faltantes -join ', ')" -ForegroundColor Red
    Write-Host "Sigue primero: guia-trabajo/1-PC-NUEVA-INSTALAR-DESDE-CERO/INSTALAR_HERRAMIENTAS.md" -ForegroundColor Yellow
}
Write-Host "----------------------------------------------------------" -ForegroundColor Cyan
Write-Host ""
