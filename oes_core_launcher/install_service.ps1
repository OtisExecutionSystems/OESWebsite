$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$python=(Resolve-Path (Join-Path $root '.venv\Scripts\pythonw.exe')).Path
$name='OES Eyeball Service'
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$action=New-ScheduledTaskAction -Execute $python -Argument '-m oes_core_launcher.service' -WorkingDirectory $root
$trigger=New-ScheduledTaskTrigger -AtLogOn -User $user
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
$task=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($task -and ($task.Actions.Execute -ne $python -or $task.Actions.Arguments -ne $action.Arguments)){throw 'Existing task has a different owner or action'}
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'OES Core per-user production worker. Manage with Start Service and Stop Service.' -Force | Select-Object TaskName,State
Start-ScheduledTask -TaskName $name
