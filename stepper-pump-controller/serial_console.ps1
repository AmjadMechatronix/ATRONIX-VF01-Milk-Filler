param(
    [string]$Port = "",
    [int]$Baud = 115200
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

try {
    if ([string]::IsNullOrWhiteSpace($Port)) {
        $unoPnp = Get-CimInstance Win32_PnPEntity -Filter "PNPClass='Ports'" -ErrorAction SilentlyContinue |
            Where-Object { $_.DeviceID -match "VID_2341|VID_1A86|VID_2A03" -and $_.Name -match "\(COM(\d+)\)" } |
            Select-Object -First 1
        if ($unoPnp -and $unoPnp.Name -match "\((COM\d+)\)") {
            $Port = $Matches[1]
        }
    }

    if ([string]::IsNullOrWhiteSpace($Port)) {
        $ports = [System.IO.Ports.SerialPort]::GetPortNames()
        if ($ports.Count -eq 1) {
            $Port = $ports[0]
        } else {
            throw "Could not auto-detect Arduino port. Available: [$($ports -join ', ')]. Pass -Port COM19."
        }
    }

    $sp = New-Object System.IO.Ports.SerialPort($Port, $Baud, [System.IO.Ports.Parity]::None, 8, [System.IO.Ports.StopBits]::One)
    $sp.ReadTimeout = 300
    $sp.WriteTimeout = 1000
    $sp.DtrEnable = $true
    $sp.Open()

    Write-Host "Connected to $Port at $Baud baud." -ForegroundColor Cyan
    Write-Host "Quick keys: [1] TEST (1 rev)  [2] RUN X 60  [3] STOP X  [4] STATUS  [0] EXIT" -ForegroundColor White
    Write-Host "Or type any full command (e.g. MOVE X REV -2 50, HELP)." -ForegroundColor Gray

    Start-Sleep -Milliseconds 1800
    try {
        while ($true) {
            $incoming = $sp.ReadExisting()
            if ($incoming) {
                Write-Host -NoNewline $incoming -ForegroundColor Green
            }
            Write-Host -NoNewline "`n> " -ForegroundColor Yellow
            $raw = Read-Host
            if ($null -eq $raw) {
                break
            }
            $cmd = $raw.Trim()
            if ($cmd -match "^(0|EXIT|QUIT)$") {
                break
            }
            if ($cmd -eq "1") { $cmd = "TEST" }
            elseif ($cmd -eq "2") { $cmd = "RUN X 60" }
            elseif ($cmd -eq "3") { $cmd = "STOP X" }
            elseif ($cmd -eq "4") { $cmd = "STATUS" }

            if (-not [string]::IsNullOrWhiteSpace($cmd)) {
                $sp.WriteLine($cmd)
                Start-Sleep -Milliseconds 300
                $reply = $sp.ReadExisting()
                if ($reply) {
                    Write-Host $reply -ForegroundColor Green
                }
            }
        }
    } finally {
        if ($sp.IsOpen) { $sp.Close() }
    }
} catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
