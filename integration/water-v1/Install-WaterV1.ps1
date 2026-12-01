param(
    [string]$GameRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$BaseMain = "",
    [string]$HomeMain = "",
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $code = Join-Path $PSScriptRoot 'DarkWolfWaterV1.cs'
    if ($PSVersionTable.PSEdition -eq 'Desktop') {
        Add-Type -Path $code -ReferencedAssemblies @('System.dll','System.Core.dll','System.IO.Compression.dll','System.IO.Compression.FileSystem.dll')
    } else {
        Add-Type -Path $code
    }
    if (!$BaseMain) {
        $BaseMain = Join-Path $GameRoot 'Main'
        if (Get-Process -Name 'ioWolfSP.x64' -ErrorAction SilentlyContinue) {
            throw 'Close RTCW before applying or removing the Water V1 overlay.'
        }
    }
    if (!$HomeMain) {
        $homeRoot = Join-Path $GameRoot 'DW_IFLC_Clean_Home'
        if (!(Test-Path -LiteralPath $homeRoot)) {
            foreach ($name in @('DW_TM_Fidelity_FINAL_Clean_Home','DW_September_FourWeek_Home')) {
                $candidate = Join-Path $GameRoot $name
                if (Test-Path -LiteralPath $candidate) { $homeRoot=$candidate; break }
            }
        }
        $HomeMain = Join-Path $homeRoot 'Main'
    }
    [DarkWolfWaterV1]::Run([IO.Path]::GetFullPath($BaseMain),[IO.Path]::GetFullPath($HomeMain),[bool]$Remove)
    exit 0
} catch {
    Write-Host ('WATER V1 ERROR: ' + $_.Exception.Message)
    exit 1
}
