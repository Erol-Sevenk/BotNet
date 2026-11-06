# resolve_shorteners.py daily'yi Windows Görev Zamanlayıcı'ya ekler ve hemen başlatır (plan: docs/plans/2026-11-06-kisaltici-acma.md).
# Pencere açmadan (pythonw) çalışır. Her gün 04:00'te başlar (bilgisayar kapalıysa açılınca); en çok 20 saat açar,
# sonra Parquet'i üretip Drive'a kopyalar. Önceki çalıştırma sürüyorsa yenisi açılmaz.
# Kullanım:  powershell -ExecutionPolicy Bypass -File src\register_shortener_task.ps1
# Durum:     python src\resolve_shorteners.py status   ·   log: data\interim\resolve_shorteners.log
# Kaldırmak: Unregister-ScheduledTask -TaskName "VeriMadenciligi-KisaltmaAcma" -Confirm:$false

$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command pythonw).Source
$script = Join-Path $root "src\resolve_shorteners.py"

$action = New-ScheduledTaskAction -Execute $py -Argument "-I `"$script`" daily" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At 04:00
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 22)

Register-ScheduledTask -TaskName "VeriMadenciligi-KisaltmaAcma" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Kisa link acma: yalniz kisaltici sunucusuna istek (Veri Madenciligi projesi)" -Force | Out-Null
Start-ScheduledTask -TaskName "VeriMadenciligi-KisaltmaAcma"

Get-ScheduledTask -TaskName "VeriMadenciligi-KisaltmaAcma" | Get-ScheduledTaskInfo | Select-Object TaskName, LastRunTime, LastTaskResult
