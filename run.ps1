# Start MoonGen from any directory. -Check only reports a running instance.
[CmdletBinding()]
param(
    [Alias('-check')][switch] $Check,
    [switch] $Cpu,
    # PowerShell passes --check as a positional string when called interactively.
    [Parameter(Position=0, DontShow)][ValidateSet('--check')][string] $BashCheck
)

$ErrorActionPreference = 'Stop'
if ($BashCheck) { $Check = $true }
$previousCpu = $env:MOONGEN_CPU
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Cpu) { $env:MOONGEN_CPU = '1' }

    # On Linux, share the Bash launcher's /proc checks and interpreter selection.
    if ($env:OS -ne 'Windows_NT') {
        $options = @()
        if ($Check) { $options += '--check' }
        & bash ./run.sh @options
        exit $LASTEXITCODE
    }

    # Always pass the full script path. A different app can also be called server.py.
    $server = Join-Path $PSScriptRoot 'server.py'
    $escaped = [regex]::Escape($server)
    $command = '^(?:"[^"]+"|\S+)\s+(?:"{0}"|{0})\s*$' -f $escaped
    $running = @(Get-CimInstance -ClassName Win32_Process -Filter "Name='python.exe' OR Name='python3.exe'" |
        Where-Object { $_.CommandLine -match $command })

    if ($Check) {
        if ($running.Count -eq 0) { Write-Output 'MoonGen is not running.' }
        foreach ($instance in $running) {
            Write-Output "(check only: would stop $($instance.ProcessId))"
        }
        exit 0
    }

    $data = if ($env:MOONGEN_HOME) { $env:MOONGEN_HOME } else { $PSScriptRoot }
    $candidates = @(Join-Path $data '.venv\Scripts\python.exe')
    if ($env:VIRTUAL_ENV) {
        $candidates += Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe'
    }
    $candidates += '..\..\t3\music-ttranscribe\sidecar\.venv\Scripts\python.exe'
    $python = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    $options = @()
    if (-not $python) {
        $python = (Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
        if ($python) {
            $options += '-3'
        } else {
            $python = (Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
        }
    }
    if (-not $python) { throw 'Install Python and follow the Windows setup in README.md.' }
    if (-not (Test-Path -LiteralPath $server -PathType Leaf)) { throw "Missing $server" }

    foreach ($instance in $running) {
        $process = Get-Process -Id $instance.ProcessId -ErrorAction SilentlyContinue
        # Guard against PID reuse. CIM can round the start time to microseconds.
        if ($process -and ($process.StartTime - $instance.CreationDate).Duration().TotalMilliseconds -lt 1) {
            Write-Output 'Replacing the running MoonGen server.'
            Stop-Process -InputObject $process
            if (-not $process.WaitForExit(5000)) { throw 'The previous MoonGen server did not stop.' }
        }
    }
    & $python @options $server
    exit $LASTEXITCODE
} finally {
    if ($Cpu) { $env:MOONGEN_CPU = $previousCpu }
    Pop-Location
}
