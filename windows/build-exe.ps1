param(
  [string]$Version = "1.0.0"
)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

Write-Host "==> Сборка Пульт TL-X1 Windows (.exe) v$Version"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -m py_compile config.py win_input.py service.py gui.py main.py
python main.py --version
python main.py --check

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

$exePath = "dist/TL-X1-RingRemote-Windows.exe"
if (Test-Path $exePath) {
  $hash = (Get-FileHash $exePath -Algorithm SHA256).Hash.ToLower()
  "$hash  TL-X1-RingRemote-Windows.exe" | Out-File -Encoding ascii "dist/SHA256SUMS-windows.txt"
  Write-Host "==> Готово: $exePath"
} else {
  throw "Не удалось собрать TL-X1-RingRemote-Windows.exe"
}
