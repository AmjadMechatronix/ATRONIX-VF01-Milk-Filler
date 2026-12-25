param(
    [string]$SketchDir = (Join-Path $PSScriptRoot "StepperPumpController"),
    [string]$Port = "",
    [switch]$CompileOnly
)

$ErrorActionPreference = "Stop"

$avrPkg = Join-Path $env:LOCALAPPDATA "Arduino15\packages\arduino\hardware\avr\1.8.8"
$avrGccBin = Join-Path $env:LOCALAPPDATA "Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin"
$avrdudeDir = Join-Path $env:LOCALAPPDATA "Arduino15\packages\arduino\tools\avrdude\8.0.0-arduino1"

$avrGcc = Join-Path $avrGccBin "avr-gcc.exe"
$avrGpp = Join-Path $avrGccBin "avr-g++.exe"
$avrAr = Join-Path $avrGccBin "avr-gcc-ar.exe"
$avrObjcopy = Join-Path $avrGccBin "avr-objcopy.exe"
$avrSize = Join-Path $avrGccBin "avr-size.exe"
$avrdude = Join-Path $avrdudeDir "bin\avrdude.exe"
$avrdudeConf = Join-Path $avrdudeDir "etc\avrdude.conf"

foreach ($tool in @($avrGcc, $avrGpp, $avrAr, $avrObjcopy, $avrSize, $avrdude, $avrdudeConf)) {
    if (-not (Test-Path -LiteralPath $tool)) {
        throw "Required AVR tool not found: $tool"
    }
}

if (-not (Test-Path -LiteralPath $SketchDir)) {
    throw "Sketch folder not found: $SketchDir"
}

$coreDir = Join-Path $avrPkg "cores\arduino"
$variantDir = Join-Path $avrPkg "variants\standard"
$buildDir = Join-Path $PSScriptRoot ".build_uno"
$coreBuildDir = Join-Path $buildDir "core"
New-Item -ItemType Directory -Force -Path $buildDir, $coreBuildDir | Out-Null

$commonDefs = @(
    "-mmcu=atmega328p",
    "-DF_CPU=16000000L",
    "-DARDUINO=10819",
    "-DARDUINO_AVR_UNO",
    "-DARDUINO_ARCH_AVR",
    "-I$coreDir",
    "-I$variantDir",
    "-I$SketchDir"
)
$cFlags = @("-c", "-g", "-Os", "-w", "-std=gnu11", "-ffunction-sections", "-fdata-sections", "-flto", "-fno-fat-lto-objects") + $commonDefs
$cppFlags = @("-c", "-g", "-Os", "-Wall", "-Wextra", "-std=gnu++11", "-fpermissive", "-fno-exceptions", "-ffunction-sections", "-fdata-sections", "-fno-threadsafe-statics", "-flto") + $commonDefs

function Invoke-Tool {
    param([string]$Exe, [string[]]$ToolArgs)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $Exe @ToolArgs
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($code -ne 0) {
        throw "Command failed ($code): $Exe $($ToolArgs -join ' ')"
    }
}

# Build cached Arduino core archive once
$coreArchive = Join-Path $coreBuildDir "core.a"
if (-not (Test-Path -LiteralPath $coreArchive)) {
    Write-Host "[1/4] Building Arduino UNO core cache..." -ForegroundColor Cyan
    $coreObjs = @()
    Get-ChildItem -LiteralPath $coreDir -Recurse -File | ForEach-Object {
        $obj = Join-Path $coreBuildDir ($_.Name + ".o")
        if ($_.Extension -eq ".c") {
            Invoke-Tool $avrGcc ($cFlags + @($_.FullName, "-o", $obj))
            $coreObjs += $obj
        } elseif ($_.Extension -eq ".cpp") {
            Invoke-Tool $avrGpp ($cppFlags + @($_.FullName, "-o", $obj))
            $coreObjs += $obj
        } elseif ($_.Extension -eq ".S") {
            Invoke-Tool $avrGcc (@("-c", "-g", "-x", "assembler-with-cpp", "-flto") + $commonDefs + @($_.FullName, "-o", $obj))
            $coreObjs += $obj
        }
    }
    foreach ($obj in $coreObjs) {
        Invoke-Tool $avrAr @("rcs", $coreArchive, $obj)
    }
}

# Compile sketch sources (.c, .cpp, .ino)
Write-Host "[2/4] Compiling sketch in $SketchDir..." -ForegroundColor Cyan
$sketchObjs = @()
Get-ChildItem -LiteralPath $SketchDir -File | ForEach-Object {
    $obj = Join-Path $buildDir ($_.Name + ".o")
    if ($_.Extension -eq ".c") {
        Invoke-Tool $avrGcc ($cFlags + @($_.FullName, "-o", $obj))
        $sketchObjs += $obj
    } elseif ($_.Extension -eq ".cpp") {
        Invoke-Tool $avrGpp ($cppFlags + @($_.FullName, "-o", $obj))
        $sketchObjs += $obj
    } elseif ($_.Extension -eq ".ino") {
        Invoke-Tool $avrGpp (@("-x", "c++") + $cppFlags + @($_.FullName, "-o", $obj))
        $sketchObjs += $obj
    }
}

if ($sketchObjs.Count -eq 0) {
    throw "No .ino/.cpp/.c source files found in $SketchDir"
}

$elfPath = Join-Path $buildDir "firmware.elf"
$hexPath = Join-Path $buildDir "firmware.hex"

Write-Host "[3/4] Linking firmware.hex..." -ForegroundColor Cyan
Invoke-Tool $avrGcc (@("-Os", "-g", "-flto", "-fuse-linker-plugin", "-Wl,--gc-sections", "-mmcu=atmega328p", "-o", $elfPath) + $sketchObjs + @($coreArchive, "-lm"))
Invoke-Tool $avrObjcopy @("-O", "ihex", "-R", ".eeprom", $elfPath, $hexPath)
& $avrSize -C --mcu=atmega328p $elfPath

if ($CompileOnly) {
    Write-Host "Compile-only check succeeded: $hexPath" -ForegroundColor Green
    exit 0
}

# Resolve COM port (fast Ports-class lookup)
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
        throw "No Arduino COM port auto-detected. Available ports: [$($ports -join ', ')]. Pass -Port COM19."
    }
}

Write-Host "[4/4] Uploading to $Port via avrdude..." -ForegroundColor Yellow
$prevErr = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $avrdude "-C$avrdudeConf" -v -patmega328p -carduino "-P$Port" -b115200 -D "-Uflash:w:${hexPath}:i"
$uploadCode = $LASTEXITCODE
$ErrorActionPreference = $prevErr
if ($uploadCode -ne 0) {
    throw "Upload failed on $Port (ensure no Serial Monitor is holding the port open)."
}

Write-Host "SUCCESS: Firmware compiled and uploaded to $Port!" -ForegroundColor Green
