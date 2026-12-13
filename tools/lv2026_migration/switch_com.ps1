# 切换 LabVIEW COM 自动化服务器到指定版本（改写 CLSID 下 LocalServer / LocalServer32 子键的默认值）
param([Parameter(Mandatory=$true)][string]$Version)
$exe = "C:\Program Files (x86)\National Instruments\LabVIEW $Version\LabVIEW.exe"
if (-not (Test-Path $exe)) { throw "not found: $exe" }
$cmd = '"' + $exe + '" /Automation'
$clsid = '{9A872070-0A06-11D1-90B7-00A024CE2744}'
$roots = @(
  "HKLM:\SOFTWARE\Classes\Wow6432Node\CLSID\$clsid",
  "HKLM:\SOFTWARE\Wow6432Node\Classes\CLSID\$clsid",
  "HKCU:\Software\Classes\Wow6432Node\CLSID\$clsid",
  "HKCU:\Software\Classes\CLSID\$clsid"
)
foreach ($root in $roots) {
  if (-not (Test-Path $root)) { continue }
  foreach ($sub in 'LocalServer', 'LocalServer32') {
    $path = Join-Path $root $sub
    if (-not (Test-Path $path)) { New-Item -Path $path -Force | Out-Null }
    Set-ItemProperty -Path $path -Name '(default)' -Value $cmd
  }
  # 清掉可能误建的同名值，避免混淆
  foreach ($val in 'LocalServer', 'LocalServer32') {
    $p = Get-ItemProperty -Path $root -Name $val -ErrorAction SilentlyContinue
    if ($p) { Remove-ItemProperty -Path $root -Name $val -ErrorAction SilentlyContinue }
  }
  Write-Host "patched $root -> $cmd"
}
taskkill /F /IM LabVIEW.exe 2>$null | Out-Null
Start-Sleep -Seconds 2
reg query "HKCR\Wow6432Node\CLSID\$clsid\LocalServer32" 2>&1
