#Requires -Version 5.1
<# OKWW-GB 影子修复 v1.5 安装器（修正中文路径误判 + mklink 三级兜底）
   用法：解压到任意目录 → 双击 安装补丁.cmd → 按提示输入 OKWW-GB 目录（或自动识别）
        安装补丁.cmd -NoLaunch   只修不启动
        安装补丁.cmd -Root "D:\MCWW"  直接指定目录 #>
[CmdletBinding()]
param([string]$Root = "", [switch]$NoLaunch)

$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin -and ([Environment]::GetEnvironmentVariable('OKWWGB_SKIP_ELEVATE') -ne '1')) {
    $self = $MyInvocation.MyCommand.Path
    $line = '/NoProfile /ExecutionPolicy Bypass /File "' + $self + '"'
    foreach ($a in $args) { if ($a) { $line += ' ' + $a } }
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $line
    exit 0
}

function Test-Mcww([string]$path) {
    return (Test-Path (Join-Path $path 'ok-ww\data\apps\ok-ww\working\stealthfw\__init__.py'))
}

# 1) 找 OKWW-GB 根
$mcww = $null
if ($Root -and (Test-Mcww $Root)) { $mcww = (Resolve-Path $Root).Path }
if (-not $mcww) {
    foreach ($c in @($PSScriptRoot, (Split-Path -Parent $PSScriptRoot))) {
        if ($c -and (Test-Mcww $c)) { $mcww = $c; break }
    }
}
if (-not $mcww) {
    Write-Host '没自动认出 OKWW-GB 目录。请输入它的完整路径（含 OKWW-GB 这一层），例如 D:\MCWW' -ForegroundColor Yellow
    $input = Read-Host 'OKWW-GB 目录'
    if ($input) { $input = $input.Trim('"').Trim() }
    if ($input -and (Test-Mcww $input)) { $mcww = (Resolve-Path $input).Path }
}
if (-not $mcww) { Write-Host '[x] 找不到 OKWW-GB 目录（里面应有 ok-ww\data\apps\ok-ww\working\stealthfw）' -ForegroundColor Red; exit 2 }

$work = Join-Path $mcww 'ok-ww\data\apps\ok-ww\working'
$py = Join-Path $mcww 'ok-ww\data\apps\ok-ww\python\python.exe'
Write-Host "OKWW-GB : $mcww"
Write-Host "working: $work"

function Copy-Fix([string]$src, [string]$dst) {
    if (-not (Test-Path $src)) { Write-Host "   [skip] 源不存在: $src" -ForegroundColor DarkYellow; return }
    $s = (Resolve-Path $src).Path
    $d = [IO.Path]::GetFullPath($dst)
    if (Test-Path $d) {
        try { if ((Resolve-Path $d).Path -ieq $s) { Write-Host '   [ok] 已在目标位置，无需复制' -ForegroundColor DarkGray; return } } catch { }
        Copy-Item $d "$d.bak" -Force
    }
    Copy-Item $s $d -Force
    Write-Host '   [ok] 已替换（原文件留 .bak）'
}

Write-Host ''
Write-Host '== 1/4 run.ps1（中文路径修复）=='
Copy-Fix (Join-Path $PSScriptRoot 'stealth\run.ps1') (Join-Path $mcww 'stealth\run.ps1')

Write-Host '== 2/4 shadow.py（junction → 符号链接 → 复制）=='
Copy-Fix (Join-Path $PSScriptRoot 'working\shadow.py') (Join-Path $work 'stealthfw\shadow.py')

Write-Host '== 3/4 复制模式构建器 =='
Copy-Fix (Join-Path $PSScriptRoot 'shadow_copybuild.py') (Join-Path $mcww 'shadow_copybuild.py')

Write-Host '== 4/4 清旧状态并重建影子 =='
Remove-Item (Join-Path $work 'stealth_shadow.txt') -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $work 'stealth_launch.cmd') -Force -ErrorAction SilentlyContinue
Push-Location $work
try { & $py -m stealthfw prepare --force 2>&1 | ForEach-Object { Write-Host "   $_" }; $code = $LASTEXITCODE } finally { Pop-Location }
$state = Join-Path $work 'stealth_shadow.txt'
$hostOk = $false
if (Test-Path $state) {
    $hostPath = (Get-Content -LiteralPath $state -Encoding UTF8)[0]
    $hostOk = Test-Path -LiteralPath $hostPath
    Write-Host "   宿主: $hostPath"
    Write-Host "   存在: $hostOk"
}
if (-not $hostOk) {
    Write-Host '   官方构建没成功，改走复制模式 ...' -ForegroundColor Yellow
    Push-Location $work
    try { & $py (Join-Path $mcww 'shadow_copybuild.py') 2>&1 | ForEach-Object { Write-Host "   $_" } } finally { Pop-Location }
    if (Test-Path $state) {
        $hostPath = (Get-Content -LiteralPath $state -Encoding UTF8)[0]
        $hostOk = Test-Path -LiteralPath $hostPath
        Write-Host "   宿主: $hostPath"
        Write-Host "   存在: $hostOk"
    }
}
Write-Host ''
if ($hostOk) { Write-Host '[ok] 补丁已应用，影子运行时可用' -ForegroundColor Green }
else { Write-Host '[x] 仍未就绪：把 stealth_build.log 或屏幕输出发回' -ForegroundColor Red; exit 1 }
if ($NoLaunch) { exit 0 }
$launcher = Join-Path $mcww 'stealth\Run-OkWW.cmd'
if (Test-Path $launcher) { & $launcher -SkipCheck }