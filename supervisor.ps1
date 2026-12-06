
$root = "F:\Neuron"
Set-Location $root

$python = "$root\.venv\Scripts\python.exe"
$ngrok = (Get-Command ngrok -ErrorAction Stop).Source
$ollama = (Get-Command ollama -ErrorAction Stop).Source

New-Item -ItemType Directory -Path "$root\logs" -Force |
    Out-Null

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

Write-Log "NEURON Supervisor started"

while ($true) {

    try {
        # Ensure Ollama is available.
        if (-not (Test-Listening 11434)) {

            Write-Log "Starting Ollama"

            Start-Process `
                -FilePath $ollama `
                -ArgumentList "serve" `
                -WindowStyle Hidden

            Start-Sleep -Seconds 5
        }

        # Ensure NEURON is running.
        if (-not (Test-Listening 8765)) {

            Write-Log "Starting NEURON backend"

            Start-Process `
                -FilePath $python `
                -ArgumentList "-u", "app.py" `
                -WorkingDirectory $root `
                -WindowStyle Hidden `
                -RedirectStandardOutput "$root\logs\backend.log" `
                -RedirectStandardError "$root\logs\backend-error.log"

            Start-Sleep -Seconds 3
        }

        # Ensure ngrok is running.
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
