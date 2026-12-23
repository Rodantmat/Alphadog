# Copies every guest photo and video from the wedding page to this computer.
# When the cloud passes LimitGB, frees it down to KeepGB, oldest first, and only files already here with the exact same size.
param([string]$Site = "https://jessi-rodo.rodolfoaamattos.workers.dev", [string]$Dest = (Split-Path $PSScriptRoot -Parent), [double]$LimitGB = 80, [double]$KeepGB = 40)
$ErrorActionPreference = "Stop"
$head = Join-Path $PSScriptRoot "header.txt"; $log = Join-Path $PSScriptRoot "log.txt"; $tmp = Join-Path $PSScriptRoot "tmp"
function Log($m) { $l = (Get-Date -Format "yyyy-MM-dd HH:mm:ss") + "  " + $m; Add-Content -LiteralPath $log -Value $l -Encoding UTF8; Write-Output $l }
$mutex = New-Object Threading.Mutex($false, "WeddingBackup"); if (-not $mutex.WaitOne(0)) { exit 0 }
try {
  New-Item -ItemType Directory -Force -Path $tmp | Out-Null
  $lj = Join-Path $tmp "list.json"
  & curl.exe -sS --fail --retry 5 -H "@$head" -o $lj "$Site/mover/list"
  if ($LASTEXITCODE -ne 0) { Log "Could not reach the wedding page (code $LASTEXITCODE). Will try again next time."; exit 1 }
  $list = [IO.File]::ReadAllText($lj, [Text.Encoding]::UTF8) | ConvertFrom-Json
  $files = @($list.files | Sort-Object at); $new = 0; $bad = 0; $here = @{}
  foreach ($f in $files) {
    $p = $f.key.Split("/"); $who = $p[1].TrimEnd(". "); if (-not $who) { $who = "Guest" }; if ($who -match '^(con|prn|aux|nul|com\d|lpt\d)$') { $who += "_" }
    $dir = Join-Path $Dest $who; $path = Join-Path $dir (($p[2..($p.Length - 1)] -join "_").TrimEnd(". "))
    if ((Test-Path -LiteralPath $path) -and (Get-Item -LiteralPath $path).Length -eq $f.size) { $here[$f.key] = $path; continue }
    $free = (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Dest))).AvailableFreeSpace
    if ($free -lt $f.size + 2GB) { Log "NOT ENOUGH SPACE on this disk for $($f.key). Nothing was deleted from the cloud."; $bad++; continue }
    $md5 = [BitConverter]::ToString([Security.Cryptography.MD5]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($f.key))).Replace("-", "")
    $part = Join-Path $tmp "$md5.part"
    for ($i = 0; $i -lt 6; $i++) {
      $have = 0; if (Test-Path -LiteralPath $part) { $have = (Get-Item -LiteralPath $part).Length }
      if ($have -eq $f.size) { break }; if ($have -gt $f.size) { Remove-Item -LiteralPath $part -Force }
      & curl.exe -sS --fail --speed-limit 1000 --speed-time 60 -C - -H "@$head" -o $part ("$Site/mover/file?key=" + [uri]::EscapeDataString($f.key))
      if ($LASTEXITCODE -ne 0) { Start-Sleep -Seconds 5 }
    }
    if ((Test-Path -LiteralPath $part) -and (Get-Item -LiteralPath $part).Length -eq $f.size) {
      New-Item -ItemType Directory -Force -Path $dir | Out-Null; Move-Item -LiteralPath $part -Destination $path -Force; $here[$f.key] = $path; $new++
    } else { Log "Could not finish $($f.key), will continue next time."; $bad++ }
  }
  $total = [double]$list.total; $freed = 0
  if ($total -ge $LimitGB * 1GB) {
    foreach ($f in $files) {
      if ($total -le $KeepGB * 1GB) { break }
      $path = $here[$f.key]; if (-not $path -or (Get-Item -LiteralPath $path).Length -ne $f.size) { continue }
      $b = Join-Path $tmp "del.json"; [IO.File]::WriteAllText($b, (@{ key = $f.key; size = $f.size } | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding($false)))
      & curl.exe -sS --fail --retry 3 -o NUL -X POST -H "@$head" -H "content-type: application/json" --data-binary "@$b" "$Site/mover/delete"
      if ($LASTEXITCODE -eq 0) { $total -= $f.size; $freed++ }
    }
  }
  Log ("OK. {0} files known, {1} new copied, {2} not finished, {3} removed from the cloud. Cloud now {4:N1} GB." -f $files.Count, $new, $bad, $freed, ($total / 1GB))
} catch { Log "Problem: $($_.Exception.Message)"; exit 1 } finally { $mutex.ReleaseMutex() }
