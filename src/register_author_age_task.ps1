# reddit_author_age.py run'i Windows Görev Zamanlayıcı'ya ekler ve hemen başlatır
# (plan: docs/plans/2026-11-06-reddit-hesap-yasi-tum.md). Pencere açmadan (pythonw) çalışır. Oturum açılınca başlar;
# ölmüşse saatlik tetikleyici yeniden başlatır (çalışıyorsa yenisi açılmaz). İş bitince ya da yeni ham veri yoksa
# hemen çıkar; aylık Reddit yenilemesinden sonra yeni yazarları kendiliğinden sorgular.
# Kullanım:  powershell -ExecutionPolicy Bypass -File src\register_author_age_task.ps1
# Durum:     python src\reddit_author_age.py status   ·   log: data\interim\reddit_author_age.log
# Kaldırmak: Unregister-ScheduledTask -TaskName "VeriMadenciligi-HesapYasi" -Confirm:$false

$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command pythonw).Source
$script = Join-Path $root "src\reddit_author_age.py"

$action = New-ScheduledTaskAction -Execute $py -Argument "-I `"$script`" run" -WorkingDirectory $root
$triggers = @(
    (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME),
    (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1))
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName "VeriMadenciligi-HesapYasi" -Action $action -Trigger $triggers -Settings $settings `
    -Description "Reddit hesap yasi vekili: Arctic Shift ilk yorum/gonderi (Veri Madenciligi projesi)" -Force | Out-Null
Start-ScheduledTask -TaskName "VeriMadenciligi-HesapYasi"

Get-ScheduledTask -TaskName "VeriMadenciligi-HesapYasi" | Get-ScheduledTaskInfo | Select-Object TaskName, LastRunTime, LastTaskResult
