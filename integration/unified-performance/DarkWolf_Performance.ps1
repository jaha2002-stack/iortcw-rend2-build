param([string]$HomePath)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Game = Join-Path $Root 'ioWolfSP_Diagnostics.x64.exe'
$PresentMon = Join-Path $Root 'tools\PresentMon-2.6.1-x64.exe'
$Utf8 = [Text.UTF8Encoding]::new($false)

function Quote-Argument([string]$Value) {
    '"' + ($Value -replace '(\\+)$', '$1$1') + '"'
}

function Write-Line([string]$File, [string]$Text) {
    [IO.File]::AppendAllText($File, $Text + [Environment]::NewLine, $Utf8)
}

function Start-PresentMon([string[]]$Arguments, [string]$LogPrefix) {
    Start-Process -FilePath $PresentMon -ArgumentList ($Arguments -join ' ') -WorkingDirectory $Root `
        -WindowStyle Hidden -RedirectStandardOutput "$LogPrefix-stdout.txt" `
        -RedirectStandardError "$LogPrefix-stderr.txt" -PassThru
}

function Test-EtwAccess {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    $logUsers = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-559')
    $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or $principal.IsInRole($logUsers)
}

function Read-EventFields($Event) {
    $fields = @{}
    $xml = [xml]$Event.ToXml()
    foreach ($item in $xml.Event.EventData.Data) {
        if ($item.Name) { $fields[$item.Name] = [string]$item.'#text' }
    }
    $fields
}

function Write-Events([DateTime]$Start, [DateTime]$Stop, [int]$GameId, [string]$Out) {
    Write-Line $Out "utc`tprovider`tid`tfields"
    $matchingPid = '0x{0:x}' -f $GameId
    $gameName = [IO.Path]::GetFileName($Game)
    $records = Get-WinEvent -FilterHashtable @{
        LogName='Application'; Id=1000,1001,1002; StartTime=$Start; EndTime=$Stop
    } -ErrorAction SilentlyContinue
    foreach ($record in $records) {
        $data = Read-EventFields $record
        if (@($data['AppName'], $data['P1']) -notcontains $gameName) { continue }
        if ($data['ProcessId'] -and $data['ProcessId'] -ne $matchingPid -and
            $data['ProcessId'] -ne [string]$GameId) { continue }
        $names = @('AppName','ModuleName','ExceptionCode','FaultingOffset','ProcessId','EventName')
        $selected = ($names | Where-Object { $data[$_] } | ForEach-Object {
            "$_=" + ($data[$_] -replace '[\r\n\t]', ' ')
        }) -join '|'
        Write-Line $Out ("{0:o}`t{1}`t{2}`t{3}" -f $record.TimeCreated.ToUniversalTime(),
            $record.ProviderName, $record.Id, $selected)
    }
    foreach ($record in (Get-WinEvent -FilterHashtable @{
        LogName='System'; Id=4101; StartTime=$Start; EndTime=$Stop
    } -ErrorAction SilentlyContinue)) {
        if ($record.ProviderName -ne 'Display') { continue }
        Write-Line $Out ("{0:o}`t{1}`t{2}`tdisplay_driver_reset" -f
            $record.TimeCreated.ToUniversalTime(), $record.ProviderName, $record.Id)
    }
}

foreach ($file in @($Game, $PresentMon, (Join-Path $Root 'renderer_sp_rend2_x64.dll'))) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Extract the full test ZIP. Missing $file" }
}
if (!$HomePath) {
    $candidateNames = @('DW_IFLC_Clean_Home','DW_TM_Fidelity_FINAL_Clean_Home','DW_September_FourWeek_Home')
    $candidates = @($candidateNames | ForEach-Object { Join-Path $Root $_ } |
        Where-Object { Test-Path -LiteralPath (Join-Path $_ 'Main') -PathType Container })
    if ($candidates.Count -eq 1) { $HomePath = $candidates[0] }
    else { $HomePath = (Read-Host 'Path to the same fs_homepath used in Clean Production').Trim('"') }
}
if (!$HomePath -or !(Test-Path -LiteralPath $HomePath -PathType Container)) {
    throw 'Select the existing folder that contains your saves and settings.'
}
$SourceMain = Join-Path (Resolve-Path -LiteralPath $HomePath).ProviderPath 'Main'
if (!(Test-Path -LiteralPath $SourceMain -PathType Container)) { throw 'The selected profile has no Main folder.' }

$SessionId = 'capture-unified-{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), [guid]::NewGuid().ToString('N').Substring(0,8)
$LogRoot = Join-Path $Root 'DarkWolf_Performance_Logs'
$Session = Join-Path $LogRoot $SessionId
$Profile = Join-Path (Join-Path $Root 'Local_Test_Profiles') $SessionId
$ProfileMain = Join-Path $Profile 'Main'
New-Item -ItemType Directory -Path $Session, $ProfileMain -Force | Out-Null
Write-Host 'Copying your profile for this test. Test saves stay in the local copy.'
& "$env:SystemRoot\System32\robocopy.exe" $SourceMain $ProfileMain /E /XJ /COPY:DAT /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Profile copy failed (robocopy exit $LASTEXITCODE)." }

$SessionInfo = Join-Path $Session 'session.tsv'
$Memory = Join-Path $Session 'memory.tsv'
$Modules = Join-Path $Session 'modules.tsv'
$Markers = Join-Path $Session 'markers.tsv'
$GpuMemory = Join-Path $Session 'gpu-memory.tsv'
$PresentCsv = Join-Path $Session 'present.csv'
Write-Line $SessionInfo "key`tvalue"
Write-Line $SessionInfo "production_run`t48706968991"
Write-Line $SessionInfo "qpc_frequency`t$([Diagnostics.Stopwatch]::Frequency)"
Write-Line $SessionInfo "renderer_gpu_timestamps`t0"
Write-Line $Memory "qpc`tworking_set_bytes`tprivate_bytes`tprocess_cpu_seconds"
Write-Line $Modules "qpc`tmodule`tbase_hex`tsize_bytes"
Write-Line $Markers "qpc`tutc`tevent"
Write-Line $GpuMemory "qpc`tdedicated_bytes`tshared_bytes`tlocal_bytes`tnonlocal_bytes"

$Hotkey = $false
try {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class DarkWolfMarker {
    [StructLayout(LayoutKind.Sequential)]
    private struct Message {
        public IntPtr Window;
        public uint Number;
        public UIntPtr WParam;
        public IntPtr LParam;
        public uint Time;
        public int X, Y;
        public uint Private;
    }
    [DllImport("user32.dll")]
    private static extern bool RegisterHotKey(IntPtr hwnd, int id, uint modifiers, uint key);
    [DllImport("user32.dll")]
    private static extern bool UnregisterHotKey(IntPtr hwnd, int id);
    [DllImport("user32.dll")]
    private static extern bool PeekMessage(out Message m, IntPtr hwnd, uint first, uint last, uint remove);
    public static bool Register() { return RegisterHotKey(IntPtr.Zero, 1, 0x4006, 0x77); }
    public static bool Read() {
        Message message;
        return PeekMessage(out message, IntPtr.Zero, 0x312, 0x312, 1);
    }
    public static void Close() { UnregisterHotKey(IntPtr.Zero, 1); }
}
'@
    $Hotkey = [DarkWolfMarker]::Register()
} catch { Write-Warning 'Optional marker hotkey is unavailable.' }
Write-Line $SessionInfo "marker_hotkey_registered`t$([int]$Hotkey)"
if ($Hotkey) { Write-Host 'Optional marker for a hitch or a route boundary: Ctrl+Shift+F8.' }

$engineArgs = @(
    '+set fs_basepath', (Quote-Argument $Root), '+set fs_homepath', (Quote-Argument $Profile),
    '+set cl_renderer rend2', '+set r_renderer rend2', '+set com_recommendedSet 1',
    '+set r_dwSunRaysGpuQuery 1', '+set r_flareGpuVisibility 2', '+set r_dwFlareFrameErrors 4',
    '+set r_dwWorldDirectCapture 1', '+set r_dwPointDirectCapture 1', '+set in_nograb 0', '+set r_fullscreen 0'
)
$launch = [Diagnostics.ProcessStartInfo]::new()
$launch.FileName = $Game
$launch.WorkingDirectory = $Root
$launch.Arguments = $engineArgs -join ' '
$launch.UseShellExecute = $false
$launch.EnvironmentVariables['DARKWOLF_PERF_DIR'] = $Session
$launch.EnvironmentVariables['DARKWOLF_PERF_GPU'] = '0'
$launch.EnvironmentVariables['DARKWOLF_PERF_NVX'] = '0'
$launch.EnvironmentVariables['DARKWOLF_PERF_SHADOW_POOL'] = 'budgeted'
$started = Get-Date
Write-Line $SessionInfo "start_utc`t$($started.ToUniversalTime().ToString('o'))"
Write-Line $SessionInfo "launch_qpc`t$([Diagnostics.Stopwatch]::GetTimestamp())"
$trace = $null
$traceElevated = $false
$gameProcess = $null
$traceName = 'DarkWolf-' + $SessionId
try {
    $gameProcess = [Diagnostics.Process]::Start($launch)
    Write-Line $SessionInfo "pid`t$($gameProcess.Id)"
    try {
        $traceArgs = @('--process_id', $gameProcess.Id, '--session_name', $traceName,
            '--v2_metrics','--qpc_time','--no_console_stats','--no_track_input',
            '--terminate_on_proc_exit','--timed','1200','--terminate_after_timed',
            '--output_file', (Quote-Argument $PresentCsv))
        if (Test-EtwAccess) {
            $trace = Start-PresentMon $traceArgs (Join-Path $Session 'presentmon')
        } else {
            Write-Host 'Windows may ask permission to start PresentMon. Only the tracer is elevated.'
            $etwLaunch = @{FilePath=$PresentMon; ArgumentList=($traceArgs -join ' ');
                WorkingDirectory=$Root; WindowStyle='Minimized'; Verb='RunAs'; PassThru=$true}
            $trace = Start-Process @etwLaunch
            $traceElevated = $true
        }
        Write-Line $SessionInfo "presentmon_elevated_launch`t$([int]$traceElevated)"
        Write-Line $SessionInfo "presentmon_pid`t$($trace.Id)"
    } catch {
        Write-Line $SessionInfo "presentmon_launch`tfailed"
        Write-Warning 'PresentMon did not start. The game and local diagnostics can continue.'
    }

    $seen = @{}
    $sample = [Diagnostics.Stopwatch]::StartNew()
    $nextSample = 0
    $nextGpu = 2
    $gpuAvailable = $true
    $pidPrefix = "pid_$($gameProcess.Id)_"
    while (!$gameProcess.WaitForExit(200)) {
        if ($Hotkey) {
            while ([DarkWolfMarker]::Read()) {
                Write-Line $Markers ("{0}`t{1:o}`tmanual" -f [Diagnostics.Stopwatch]::GetTimestamp(), [DateTime]::UtcNow)
            }
        }
        $s = $sample.Elapsed.TotalSeconds
        if ($s -ge $nextSample) {
            $nextSample = $s + 2
            $qpc = [Diagnostics.Stopwatch]::GetTimestamp()
            try {
                $gameProcess.Refresh()
                Write-Line $Memory ("{0}`t{1}`t{2}`t{3}" -f $qpc, $gameProcess.WorkingSet64,
                    $gameProcess.PrivateMemorySize64, [int]$gameProcess.TotalProcessorTime.TotalSeconds)
                foreach ($module in $gameProcess.Modules) {
                    $key = '{0}:{1:X}' -f $module.ModuleName, $module.BaseAddress.ToInt64()
                    if ($seen.ContainsKey($key)) { continue }
                    $seen[$key] = $true
                    Write-Line $Modules ("{0}`t{1}`t{2:X}`t{3}" -f $qpc, $module.ModuleName,
                        $module.BaseAddress.ToInt64(), $module.ModuleMemorySize)
                }
            } catch { if ($gameProcess.HasExited) { break } }
        }
        if ($gpuAvailable -and $s -ge $nextGpu) {
            $nextGpu = $s + 5
            try {
                $entries = Get-CimInstance -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory `
                    -Filter "Name LIKE '${pidPrefix}%'" -OperationTimeoutSec 2
                foreach ($entry in $entries) {
                    if (!$entry.Name.StartsWith($pidPrefix, [StringComparison]::OrdinalIgnoreCase)) { continue }
                    Write-Line $GpuMemory ("{0}`t{1}`t{2}`t{3}`t{4}" -f [Diagnostics.Stopwatch]::GetTimestamp(),
                        $entry.DedicatedUsage, $entry.SharedUsage, $entry.LocalUsage, $entry.NonLocalUsage)
                }
            } catch {
                $gpuAvailable = $false
                Write-Line $SessionInfo "gpu_memory_counters`tunavailable"
            }
        }
    }
    $gameProcess.WaitForExit()
    Write-Line $SessionInfo "exit_hex`t$($gameProcess.ExitCode.ToString('X8'))"
    Write-Line $SessionInfo "stop_qpc`t$([Diagnostics.Stopwatch]::GetTimestamp())"
} finally {
    if ($Hotkey) { [DarkWolfMarker]::Close() }
    try {
        if ($trace -and !$trace.WaitForExit(5000) -and !$traceElevated) {
            $stopTrace = Start-PresentMon @('--session_name', $traceName, '--terminate_existing_session') (Join-Path $Session 'presentmon-stop')
            if (!$stopTrace.WaitForExit(5000)) { $stopTrace.Kill() }
            if (!$trace.WaitForExit(5000)) { $trace.Kill(); $trace.WaitForExit() }
        }
    } catch { Write-Warning 'Could not stop or inspect the associated ETW session.' }
}
if ($trace) {
    try {
        if ($trace.HasExited) { Write-Line $SessionInfo "presentmon_exit`t$($trace.ExitCode)" }
        else { Write-Line $SessionInfo "presentmon_exit`tpending" }
    } catch { Write-Line $SessionInfo "presentmon_exit`tunavailable" }
}
$hasPresent = (Test-Path -LiteralPath $PresentCsv -PathType Leaf) -and
    (@(Get-Content -LiteralPath $PresentCsv -TotalCount 2).Count -eq 2)
Write-Line $SessionInfo "present_csv_has_samples`t$([int]$hasPresent)"
if (!$hasPresent) { Write-Warning 'No PresentMon samples. Check presentmon-stderr.txt. Local diagnostics are still available.' }
Start-Sleep -Seconds 3
Write-Events $started (Get-Date) $gameProcess.Id (Join-Path $Session 'windows-events.tsv')
Write-Line $SessionInfo "finished_utc`t$([DateTime]::UtcNow.ToString('o'))"
$zip = Join-Path $LogRoot ($SessionId + '.zip')
Compress-Archive -LiteralPath $Session -DestinationPath $zip -CompressionLevel Optimal
Write-Host "Send only this ZIP: $zip"
