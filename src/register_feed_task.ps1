# collect_feeds.py'yi Windows Görev Zamanlayıcı'ya ekler: her gün 09:00 ve 21:00.
# Bilgisayar o saatte kapalıysa açılınca çalışır (StartWhenAvailable).
# Kaldırmak için: Unregister-ScheduledTask -TaskName "VeriMadenciligi-FeedCollector" -Confirm:$false

$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python).Source
$script = Join-Path $root "src\collect_feeds.py"

$action = New-ScheduledTaskAction -Execute $py -Argument "-I `"$script`"" -WorkingDirectory $root
$triggers = @(
    (New-ScheduledTaskTrigger -Daily -At 09:00),
    (New-ScheduledTaskTrigger -Daily -At 21:00)
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)

Register-ScheduledTask -TaskName "VeriMadenciligi-FeedCollector" -Action $action -Trigger $triggers -Settings $settings `
    -Description "URLhaus/OpenPhish/PhishTank zararli URL arsivi (Veri Madenciligi projesi)" -Force | Out-Null

Get-ScheduledTask -TaskName "VeriMadenciligi-FeedCollector" | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
