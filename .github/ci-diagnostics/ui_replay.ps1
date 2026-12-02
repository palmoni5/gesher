# Fork-only old/native + fresh/Java UI experiment. Does not update canonical receipts.
param()
$ErrorActionPreference = 'Stop'
function NoDrive([string] $path) { ($path -replace '\\', '/') -replace '^[A-Za-z]:', '' }
$workspace = (Get-Location).Path
$dist = Join-Path $workspace 'dist'
$fresh = Join-Path $workspace 'ui-fresh'
function FileProof([string] $path) {
  @{ sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant(); size = (Get-Item -LiteralPath $path).Length }
}
function BootProof([string] $directory) {
  $answer = [ordered]@{}
  foreach ($file in Get-ChildItem -LiteralPath $directory -File | Sort-Object Name) { $answer[$file.Name] = FileProof $file.FullName }
  return $answer
}
function DeclaredClasses([string] $stage, [string] $jar) {
  $dump = Join-Path $workspace "ui-dex-$stage.dump"
  $process = Start-Process "$dist/dexdump.exe" -ArgumentList @('-n', '-o', (NoDrive $dump), (NoDrive $jar)) `
    -PassThru -WindowStyle Hidden -RedirectStandardOutput "ui-dex-$stage.out" -RedirectStandardError "ui-dex-$stage.err"
  try {
    $null = $process.Handle
    if (-not $process.WaitForExit(120000)) { $process.Kill($true); $process.WaitForExit(); throw "DEX declaration witness $stage timed out" }
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $dump -PathType Leaf)) {
      Get-Content "ui-dex-$stage.out", "ui-dex-$stage.err" | Write-Host
      throw "DEX declaration witness $stage failed"
    }
  } finally { $process.Dispose() }
  $classes = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach ($line in [IO.File]::ReadLines($dump)) {
    if ($line -match "^\s*Class descriptor\s*:\s*'(L[^']+;)'" -and -not $classes.Add($Matches[1])) {
      throw "Duplicate declared DEX class: $($Matches[1])"
    }
  }
  if ($classes.Count -lt 1000) { throw "Incomplete actual DEX class inventory: $stage" }
  $ordered = @($classes | Sort-Object -CaseSensitive)
  $ordered | Set-Content "ui-dex-$stage.classes.txt" -Encoding utf8
  return $ordered
}
function Witness([string] $stage) {
  $witnessRoot = Join-Path $env:RUNNER_TEMP "ui-compat-$stage"
  foreach ($directory in 'system/framework', 'art', 'data', 'i18n/etc/icu', 'tzdata') {
    New-Item -ItemType Directory -Force (Join-Path $witnessRoot $directory) | Out-Null
  }
  Copy-Item "$dist/icudt*l.dat" "$witnessRoot/i18n/etc/icu"
  $env:ANDROID_ROOT = NoDrive "$witnessRoot/system"
  $env:ANDROID_ART_ROOT = NoDrive "$witnessRoot/art"
  $env:ANDROID_DATA = NoDrive "$witnessRoot/data"
  $env:ANDROID_I18N_ROOT = NoDrive "$witnessRoot/i18n"
  $env:ANDROID_TZDATA_ROOT = NoDrive "$witnessRoot/tzdata"
  $env:GESHER_REQUIRE_BOOT_IMAGE = '1'
  $classpath = (('core-oj', 'core-libart', 'core-icu4j', 'framework', 'gesher-app') | ForEach-Object { NoDrive "$dist/$_.jar" }) -join ':'
  $arguments = @("-Xbootclasspath:$classpath", "-Ximage:$(NoDrive "$dist/framework/boot.art")", '-Xint', '-Xusejit:false', '-cp', (NoDrive "$fresh/ui-replay-compat.dex"), 'UiReplayCompat')
  $process = Start-Process "$dist/dalvikvm.exe" -ArgumentList $arguments -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput "ui-compat-$stage.out" -RedirectStandardError "ui-compat-$stage.err"
  $null = $process.Handle
  if (-not $process.WaitForExit(120000)) { $process.Kill($true); $process.WaitForExit(); throw "Compatibility witness $stage timed out" }
  if ($process.ExitCode -ne 0) {
    Get-Content "ui-compat-$stage.out", "ui-compat-$stage.err" | Write-Host
    throw "Compatibility witness $stage failed: $($process.ExitCode)"
  }
  $rows = @(Get-Content "ui-compat-$stage.out" | Where-Object { $_.StartsWith('UI_REPLAY_COMPAT ') })
  if ($rows.Count -ne 1 -or $rows[0].Length -lt 30) { throw "Missing actual compatibility table: $stage" }
  return $rows[0]
}
$oldBoot = BootProof "$dist/framework/x86_64"
$oldApp = FileProof "$dist/gesher-app.jar"
$oldPopup = FileProof "$dist/popupapp.apk"
$oldClasses = @(DeclaredClasses 'old' "$dist/gesher-app.jar")
$newClasses = @(DeclaredClasses 'fresh' "$fresh/gesher-app.jar")
$classDifferences = @(Compare-Object -ReferenceObject $oldClasses -DifferenceObject $newClasses -CaseSensitive)
if ($classDifferences.Count) {
  $classDifferences | Format-Table | Out-Host
  throw 'Rebuilt app DEX declared class set differs from the older app; UI replay is not equivalent'
}
$before = Witness 'old'
foreach ($file in 'gesher-app.jar', 'popupapp.apk', 'build.prop') { Copy-Item -LiteralPath "$fresh/$file" -Destination "$dist/$file" -Force }
# Use the real compiler, profiles and filters from production. Out is separate:
# the old image can never silently coexist with only a new app JAR.
& pwsh -NoProfile -File tools/boot-image/fetch-profiles.ps1 -Out ui-boot/profiles
if ($LASTEXITCODE -ne 0) { throw 'Pinned boot profile fetch failed' }
& pwsh -NoProfile -File tools/boot-image/compile.ps1 -Dist dist -Out ui-boot `
  -Filter speed-profile -ExtensionFilter speed-profile -AppFilter speed `
  -BootProfiles 'ui-boot/profiles/art-boot-image-profile.txt,ui-boot/profiles/framework-boot-image-profile.txt,tools/boot-image/gesher-startup-profile.txt' `
  -TimeoutMinutes 15
if ($LASTEXITCODE -ne 0) { throw 'Fresh matching boot compilation failed' }
$newBoot = BootProof 'ui-boot/framework/x86_64'
if (($oldBoot.Keys -join ',') -ne ($newBoot.Keys -join ',') -or $newBoot.Count -ne 15) { throw 'Boot image member set differs from production' }
Copy-Item 'ui-boot/framework/x86_64/*' "$dist/framework/x86_64/" -Force
$after = Witness 'fresh'
if ($before -cne $after) { throw 'Rebuilt compatibility table differs from the real older app; UI replay is not equivalent' }
$receipt = [ordered]@{
  scope = 'UI component only; older native/core/framework suppliers, new diagnostic Java and consistently recompiled boot image'
  oldSupplierContext = (Get-Content ui-old-context.json -Raw | ConvertFrom-Json)
  newJavaContext = (Get-Content ui-fresh-context.json -Raw | ConvertFrom-Json)
  oldApp = $oldApp; oldPopup = $oldPopup; oldBoot = $oldBoot
  newApp = (FileProof "$dist/gesher-app.jar"); newPopup = (FileProof "$dist/popupapp.apk"); newBoot = $newBoot
  actualCompatibilityTableEqual = $true
  actualCompatibilityTable = $before
  actualDeclaredClassSetEqual = $true
  actualDeclaredClassCount = $oldClasses.Count
  actualDeclaredClassInventory = (FileProof 'ui-dex-old.classes.txt')
}
$receipt | ConvertTo-Json -Depth 100 | Set-Content ui-runtime-provenance.json -Encoding utf8
Write-Host 'UI_REPLAY_BOOT consistent freshly compiled image; actual old/new compatibility tables and declared DEX class sets equal'
