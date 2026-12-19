param(
  [string]$Version = "1.0.0"
)
$ErrorActionPreference = "Stop"

Write-Host "==> Сборка TL-X1 Ring Remote Windows (.exe) v$Version"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python -m py_compile config.py win_input.py service.py gui.py main.py
python main.py --check

pyinstaller --noconfirm --clean --onefile --windowed `
  --name "TL-X1-RingRemote-Windows" `
  --hidden-import pystray `
  --hidden-import PIL `
  --hidden-import hid `
  --paths . `
  main.py

if (Test-Path "dist/TL-X1-RingRemote-Windows.exe") {
  Write-Host "==> Готово: dist/TL-X1-RingRemote-Windows.exe"
} else {
  throw "Не удалось собрать TL-X1-RingRemote-Windows.exe"
}
