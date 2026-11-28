<#
.SYNOPSIS
    Hướng dẫn tạo tác vụ tự động chạy Daily FX ETL mỗi sáng trên Windows Task Scheduler.

.DESCRIPTION
    Script này cấu hình hoặc hướng dẫn tạo Task Scheduler trên Windows để chạy
    script Python hàng ngày vào lúc 07:00 sáng.

.EXAMPLE
    Chạy lệnh PowerShell (Run as Administrator) sau để tạo Task:
#>

$TaskName = "DailyFxETL"
$Action = New-ScheduledTaskAction -Execute "python.exe" -Argument "-m fx_etl.cli fetch" -WorkingDirectory "$PSScriptRoot\.."
$Trigger = New-ScheduledTaskTrigger -Daily -At 7:00AM
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Tu dong thu thap ty gia ngoai te hang ngay"

Write-Host "Da dang ky thanh cong Windows Scheduled Task: $TaskName vao luc 07:00 AM moi ngay." -ForegroundColor Green
