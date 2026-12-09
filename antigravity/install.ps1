# Đồng bộ plan-tracker từ thư mục gốc này sang plugin cấp user của Antigravity.
# Chạy lại sau mỗi lần sửa SKILL.md, PLAN.template.md, hooks/*.py hoặc antigravity/*.
# Dùng: .\antigravity\install.ps1
param([string]$Dest = (Join-Path $env:USERPROFILE '.gemini\config\plugins\plan-tracker'))

$src = Split-Path $PSScriptRoot -Parent
foreach ($sub in 'skills', 'hooks') {
  if (Test-Path "$Dest\$sub") { Remove-Item "$Dest\$sub" -Recurse -Force }
}
New-Item -ItemType Directory -Force "$Dest\skills\plan-tracker", "$Dest\hooks" | Out-Null

Copy-Item "$src\SKILL.md", "$src\PLAN.template.md" "$Dest\skills\plan-tracker\"
Copy-Item "$src\hooks\*.py" "$Dest\hooks\"          # không copy tests/ và __pycache__
Copy-Item "$PSScriptRoot\hooks.json", "$PSScriptRoot\plugin.json" $Dest
Copy-Item "$src\README.md", "$src\LICENSE" $Dest

Write-Host "Đã đồng bộ -> $Dest"
Get-ChildItem $Dest -Recurse -File | ForEach-Object { '  ' + $_.FullName.Substring($Dest.Length) }
