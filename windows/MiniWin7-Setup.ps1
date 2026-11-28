#requires -Version 5.1
<#
 MiniWin 7 — інсталятор для Windows (створення завантажувальної флешки з ISO).
 © 2026 Мартинів Д., DMM_Studio Pro, Україна, Львів.
 Запускайте через Setup.bat (потрібні права адміністратора).
#>
[CmdletBinding()] param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

function Test-Admin {
    ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}
if (-not (Test-Admin)) {
    Start-Process powershell -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit
}

function Get-FirmwareInfo {
    try { $sb = Confirm-SecureBootUEFI; return @{ Mode = 'UEFI'; SecureBoot = [bool]$sb } }
    catch [System.PlatformNotSupportedException] { return @{ Mode = 'BIOS'; SecureBoot = $false } }
    catch { return @{ Mode = 'UEFI'; SecureBoot = $false } }
}

function Select-IsoFile {
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title = 'Оберіть образ MiniWin 7 (.iso або перша частина .part00)'
    $dlg.Filter = 'MiniWin 7|*.iso;*.part00|Усі файли|*.*'
    if ($dlg.ShowDialog() -ne 'OK') { return $null }
    return $dlg.FileName
}

function Resolve-Iso([string]$path) {
    if ($path -notmatch '\.part00$') { return $path }
    $dir = Split-Path $path -Parent
    $base = (Split-Path $path -Leaf) -replace '\.part00$', ''
    $parts = Get-ChildItem -LiteralPath $dir -Filter "$base.part*" | Sort-Object Name
    $out = Join-Path $env:TEMP $base
    Write-Host "Склеювання $($parts.Count) частин у $out ..."
    $fs = [IO.File]::Create($out)
    try { foreach ($p in $parts) { $in = [IO.File]::OpenRead($p.FullName); try { $in.CopyTo($fs, 4MB) } finally { $in.Dispose() } } }
    finally { $fs.Dispose() }
    return $out
}

function Test-Checksum([string]$iso) {
    $sumFile = "$iso.sha256"
    if (-not (Test-Path -LiteralPath $sumFile)) { Write-Host 'Файл .sha256 не знайдено — перевірку пропущено.'; return $true }
    $expected = ((Get-Content -LiteralPath $sumFile -TotalCount 1) -split '\s+')[0].ToLower()
    Write-Host 'Обчислення SHA256...'
    $actual = (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $expected) { Write-Host 'Контрольна сума НЕ збігається. Образ пошкоджений.' -ForegroundColor Red; return $false }
    Write-Host 'Контрольна сума збігається.' -ForegroundColor Green; return $true
}

function Write-IsoToDisk([string]$iso, [int]$diskNumber) {
    $size = (Get-Item -LiteralPath $iso).Length
    Write-Host "Очищення диска $diskNumber ..."
    Clear-Disk -Number $diskNumber -RemoveData -RemoveOEM -Confirm:$false
    try { Set-Disk -Number $diskNumber -IsOffline $false -ErrorAction SilentlyContinue; Set-Disk -Number $diskNumber -IsReadOnly $false -ErrorAction SilentlyContinue } catch {}
    $chunk = 1MB
    $buf = New-Object byte[] $chunk
    $src = [IO.File]::OpenRead($iso)
    $dst = New-Object IO.FileStream("\\.\PhysicalDrive$diskNumber", [IO.FileMode]::Open, [IO.FileAccess]::Write, [IO.FileShare]::ReadWrite, $chunk)
    try {
        $done = 0L
        while (($n = $src.Read($buf, 0, $chunk)) -gt 0) {
            if ($n -lt $chunk) { [Array]::Clear($buf, $n, $chunk - $n); }   # доповнення нулями до кратності сектора
            $dst.Write($buf, 0, $chunk)
            $done += $n
            Write-Progress -Activity 'Запис MiniWin 7 на флешку' -Status ('{0:N0} / {1:N0} МБ' -f ($done / 1MB), ($size / 1MB)) -PercentComplete ([int](100 * $done / $size))
        }
        $dst.Flush()
    } finally { $dst.Dispose(); $src.Dispose() }
    Write-Progress -Activity 'Запис MiniWin 7 на флешку' -Completed
    Update-Disk -Number $diskNumber -ErrorAction SilentlyContinue
}

# ---------------- Основний сценарій ----------------
Clear-Host
Write-Host '=== MiniWin 7 — встановлення з Windows ===' -ForegroundColor Cyan
Write-Host 'Автор: Мартинів Д. · DMM_Studio Pro · Україна, Львів · 2026'
$fw = Get-FirmwareInfo
Write-Host ("Режим BIOS: {0}; Secure Boot: {1}" -f $fw.Mode, $(if ($fw.SecureBoot) { 'УВІМКНЕНО (вимкніть у BIOS для завантаження MiniWin)' } else { 'вимкнено' }))
$arch = if ([Environment]::Is64BitOperatingSystem) { 'amd64 (64-біт, Intel/AMD)' } else { 'i386 (32-біт)' }
Write-Host "Рекомендований образ для цього ПК: $arch`n"

$sel = Select-IsoFile
if (-not $sel) { Write-Host 'Скасовано.'; exit }
$iso = Resolve-Iso $sel
if (-not (Test-Checksum $iso)) { Read-Host 'Натисніть Enter для виходу'; exit 1 }
$isoSize = (Get-Item -LiteralPath $iso).Length

$disks = @(Get-Disk | Where-Object { $_.BusType -eq 'USB' -and $_.Size -ge $isoSize -and $_.Size -le 512GB })
if ($disks.Count -eq 0) { Write-Host 'USB-флешок потрібного розміру не знайдено. Вставте флешку і повторіть.' -ForegroundColor Yellow; Read-Host 'Enter'; exit 1 }
Write-Host 'Знайдені USB-накопичувачі:'
$disks | ForEach-Object { Write-Host ("  [{0}] {1}  {2:N1} ГБ" -f $_.Number, $_.FriendlyName, ($_.Size / 1GB)) }
$num = Read-Host 'Введіть НОМЕР флешки (усі дані на ній буде ВИДАЛЕНО)'
$target = $disks | Where-Object { "$($_.Number)" -eq $num.Trim() }
if (-not $target) { Write-Host 'Невірний номер. Вихід.' -ForegroundColor Red; exit 1 }
$confirm = Read-Host ("Для підтвердження запису на [{0}] {1} введіть слово СТЕРТИ" -f $target.Number, $target.FriendlyName)
if ($confirm -ne 'СТЕРТИ') { Write-Host 'Скасовано.'; exit }

Write-IsoToDisk -iso $iso -diskNumber $target.Number
Write-Host "`nГотово! Завантажувальну флешку MiniWin 7 створено." -ForegroundColor Green

if ($fw.Mode -eq 'UEFI') {
    $r = Read-Host 'Перезавантажити зараз у меню завантаження (UEFI) для встановлення? (T/N)'
    if ($r -match '^[TtYy]') { shutdown.exe /r /fw /t 5; exit }
}
Write-Host 'Перезавантажте ПК і виберіть флешку в меню завантаження (F12 / Esc / F9 залежно від ПК), потім натисніть «Встановити MiniWin 7».'
Read-Host 'Натисніть Enter для виходу'
