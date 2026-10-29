# bluesky_pilot.py run'ı Windows Görev Zamanlayıcı'ya ekler ve hemen başlatır (plan: docs/plans/2026-10-29-bluesky-pilot.md).
# Pencere açmadan (pythonw) çalışır. Oturum açılınca başlar; ölmüşse saatlik tetikleyici yeniden başlatır
# (çalışıyorsa yenisi açılmaz). Bitiş zamanına gelince kendiliğinden çıkar.
# Kullanım:  powershell -ExecutionPolicy Bypass -File src\register_bluesky_task.ps1 -Until 2026-11-06T00:00
# Durum:     python src\bluesky_pilot.py status
# Kaldırmak: Unregister-ScheduledTask -TaskName "VeriMadenciligi-BlueskyPilot" -Confirm:$false
param([Parameter(Mandatory = $true)][string]$Until)  # UTC, ör. 2026-11-06T00:00

$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command pythonw).Source
$script = Join-Path $root "src\bluesky_pilot.py"

$action = New-ScheduledTaskAction -Execute $py -Argument "-I `"$script`" run $Until" -WorkingDirectory $root
$triggers = @(
    (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME),
    (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1))
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName "VeriMadenciligi-BlueskyPilot" -Action $action -Trigger $triggers -Settings $settings `
    -Description "Bluesky pilotu: Jetstream linkli gonderi toplayici (Veri Madenciligi projesi)" -Force | Out-Null
Start-ScheduledTask -TaskName "VeriMadenciligi-BlueskyPilot"

Get-ScheduledTask -TaskName "VeriMadenciligi-BlueskyPilot" | Get-ScheduledTaskInfo | Select-Object TaskName, LastRunTime, LastTaskResult
