"""Add explicit native restart/player observations without changing original assertions."""
import hashlib
import shutil
import runtime_startup as current
from runtime_startup import ROOT, require, save

context = current.base()
require(__import__('os').environ['GITHUB_JOB'] == 'runtime', 'Wrong probe receiver')
original = ROOT / 'reinstall-fixture/tests/windows/shell'
source = original / 'UsbAuthorityInstaller.ps1'
text = source.read_text(encoding='utf-8-sig')
anchor = '    # Exercise the uninstall stop path with the service still running.\n'
require(text.count(anchor) == 1, 'Original diagnostic append point changed')
additional = r'''
    if (-not $CardWakeApk -or -not $nativeClient) { throw 'No actual installed private runtime for additional probes' }
    $observedFailures = @()
    $player = $env:GESHER_DIAGNOSTIC_PLAYER_APK
    if (-not $player -or (Get-FileHash -LiteralPath $player -Algorithm SHA256).Hash.ToLowerInvariant() -ne '89e459ee69f2350f5006fb514d7a7e7f2f9b4e590c3b03b1f4e66c0ffc16d1a2') { throw 'Wrong original Player bytes' }
    $installedPlayer = & $nativeClient install $player 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $observedFailures += "Player install failed: $installedPlayer" }
    else {
        $launchedPlayer = & $nativeClient $player --hidden-window --detach 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { $observedFailures += "Player actual APK launch failed: $launchedPlayer" }
        else { Write-Output "OBSERVED Player actual APK launch: $launchedPlayer" }
    }
    $stopped = & $nativeClient shutdown 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $observedFailures += "Persistent shutdown failed: $stopped" }
    $restarted = & $nativeClient start 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { $observedFailures += "Persistent restart failed: $restarted" }
    else {
        $resumed = & $nativeClient launch com.cardwake.otgroot --window --detach 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { $observedFailures += "Installed original APK after restart failed: $resumed" }
        else { Write-Output "OBSERVED persistent restart and original APK launch: $resumed" }
    }
    if ($observedFailures.Count) { throw ($observedFailures -join "`n") }
'''
target = ROOT / 'restart-fixture'
target.mkdir()
shutil.copy2(original / 'UsbAuthorityIdentityProbe.ps1', target)
output = target / source.name
output.write_text(text.replace(anchor, additional + '\n' + anchor), encoding='utf-8', newline='\n')
save('startup-restart-probe.json', dict(consumer=context, source=current.CURRENT,
    scope='Additional original Player launch and persistent restart observations; every original installer assertion remains unchanged; not whole runtime qualification',
    original_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    observed_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
    original_assertions_unchanged=True))
