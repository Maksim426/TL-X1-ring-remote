param(
  [string]$Version = "1.0.0"
)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

function Assert-ExitCode {
  param([string]$Step)
  if ($LASTEXITCODE -ne 0) {
    throw "Ошибка на шаге '$Step' (код выхода: $LASTEXITCODE)"
  }
}

Write-Host "==> Сборка Пульт TL-X1 Windows (.exe + Setup) v$Version"
python -m pip install --upgrade pip
Assert-ExitCode "pip upgrade"

python -m pip install -r requirements.txt
Assert-ExitCode "pip install requirements.txt"

python -m py_compile config.py win_input.py service.py gui.py main.py
Assert-ExitCode "py_compile"

python main.py --version
Assert-ExitCode "main.py --version"

python main.py --check
Assert-ExitCode "main.py --check"

python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name "TL-X1-RingRemote-Windows" `
  --hidden-import pystray `
  --hidden-import pystray._win32 `
  --hidden-import PIL `
  --hidden-import PIL._tkinter_finder `
  --hidden-import hid `
  --hidden-import config `
  --hidden-import win_input `
  --hidden-import service `
  --hidden-import gui `
  --paths . `
  main.py
Assert-ExitCode "PyInstaller"

$exePath = "dist/TL-X1-RingRemote-Windows.exe"
if (-not (Test-Path $exePath)) {
  throw "Не удалось собрать TL-X1-RingRemote-Windows.exe"
}

$isccCandidates = @(
  (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
  "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
  "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) }

$iscc = $isccCandidates | Select-Object -First 1
if (-not $iscc -and (Get-Command "choco" -ErrorAction SilentlyContinue)) {
  Write-Host "==> Установка Inno Setup 6 через Chocolatey..."
  choco install innosetup -y --no-progress
  Assert-ExitCode "choco install innosetup"
  $isccCandidates = @(
    (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
  ) | Where-Object { $_ -and (Test-Path $_) }
  $iscc = $isccCandidates | Select-Object -First 1
}

if (-not $iscc) {
  throw "Не найден компилятор установщика Inno Setup (ISCC.exe)"
}

& $iscc "/DAppVersion=$Version" "installer.iss"
Assert-ExitCode "Inno Setup (ISCC.exe)"

$setupPath = "dist/TL-X1-RingRemote-Setup-Windows.exe"
if (-not (Test-Path $setupPath)) {
  throw "Не удалось собрать TL-X1-RingRemote-Setup-Windows.exe"
}

$sums = @(
  "$((Get-FileHash $exePath -Algorithm SHA256).Hash.ToLower())  TL-X1-RingRemote-Windows.exe",
  "$((Get-FileHash $setupPath -Algorithm SHA256).Hash.ToLower())  TL-X1-RingRemote-Setup-Windows.exe"
)
$sums | Out-File -Encoding ascii "dist/SHA256SUMS-windows.txt"
Write-Host "==> Готово: $exePath и $setupPath"
