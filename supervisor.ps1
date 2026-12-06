$root = "F:\Neuron"
Set-Location $root

$python = "$root\.venv\Scripts\python.exe"
$ngrok = (Get-Command ngrok -ErrorAction Stop).Source
$ollama = (Get-Command ollama -ErrorAction Stop).Source

New-Item -ItemType Directory -Path "$root\logs" -Force | Out-Null

function Write-Log($message) {
    $entry = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $message"
    Add-Content "$root\logs\supervisor.log" $entry
}

function Test-Listening($port) {
    return [bool](Get-NetTCPConnection `
        -LocalPort $port `
        -State Listen `
        -ErrorAction SilentlyContinue)
}

function Get-BackendWorkers {
    # Exclude the ~5 MB venv launcher stub by targeting processes actually holding port 8765 or using >15 MB RAM
    $procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -eq "python.exe" -and $_.CommandLine -match "app\.py"
    })
    $childIds = @($procs | Select-Object -ExpandProperty ProcessId)
    return @($procs | Where-Object { $_.ParentProcessId -in $childIds -or $_.WorkingSetSize -gt 15MB })
}

Write-Log "NEURON Supervisor started"

while ($true) {
    try {
        # 1. Ensure Ollama is available
        if (-not (Test-Listening 11434)) {
            Write-Log "Starting Ollama"
            Start-Process `
                -FilePath $ollama `
                -ArgumentList "serve" `
                -WindowStyle Hidden
            Start-Sleep -Seconds 5
        }

        # 2. Ensure a single NEURON backend worker is running
        $listening = Test-Listening 8765
        $workers = Get-BackendWorkers

        if (-not $listening) {
            if ($workers.Count -gt 0) {
                $oldestStart = ($workers | Sort-Object CreationDate | Select-Object -First 1).CreationDate
                $ageSeconds = ((Get-Date) - $oldestStart).TotalSeconds

                if ($ageSeconds -lt 25) {
                    Write-Log "NEURON backend still initializing ($([math]::Round($ageSeconds, 1))s); skipping duplicate launch"
                }
                else {
                    Write-Log "Terminating hung NEURON backend process(es) before restart"
                    $workers | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
                    Start-Sleep -Seconds 2
                    $workers = @()
                }
            }

            if ($workers.Count -eq 0) {
                Write-Log "Starting NEURON backend"
                Start-Process `
                    -FilePath $python `
                    -ArgumentList "-u", "app.py" `
                    -WorkingDirectory $root `
                    -WindowStyle Hidden `
                    -RedirectStandardOutput "$root\logs\backend.log" `
                    -RedirectStandardError "$root\logs\backend-error.log"
                Start-Sleep -Seconds 8
            }
        }
        elseif ($workers.Count -gt 1) {
            $listenerPid = (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue).OwningProcess
            $workers | Where-Object { $_.ProcessId -ne $listenerPid } | ForEach-Object {
                Write-Log "Cleaning duplicate NEURON backend worker PID $($_.ProcessId)"
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            }
        }

        # 3. Ensure ngrok is running
        if (-not (Get-Process ngrok -ErrorAction SilentlyContinue)) {
            Write-Log "Starting ngrok tunnel"
            Start-Process `
                -FilePath $ngrok `
                -ArgumentList "http", "8765" `
                -WindowStyle Hidden
            Start-Sleep -Seconds 3
        }
    }
    catch {
        Write-Log "ERROR: $_"
    }

    Start-Sleep -Seconds 15
}
