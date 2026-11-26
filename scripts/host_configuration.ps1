# Read-only host resource inventory. Emits only selected, non-sensitive fields.
$ErrorActionPreference = 'Stop'
function Missing($reason) { return @{ value = $null; reason = $reason } }
$result = @{ cpu = (Missing 'CIM unavailable'); memory = (Missing 'CIM unavailable'); os = (Missing 'CIM unavailable'); storage = (Missing 'drive metadata unavailable') }
try {
    $processors = @(Get-CimInstance Win32_Processor)
    if ($processors.Count -gt 0) {
        $result.cpu = @{
            models = @($processors | ForEach-Object { @{ manufacturer = $_.Manufacturer; model = $_.Name } })
            physical_cores = [int](($processors | Measure-Object NumberOfCores -Sum).Sum)
            logical_cores = [int](($processors | Measure-Object NumberOfLogicalProcessors -Sum).Sum)
        }
    }
} catch { $result.cpu = Missing $_.Exception.GetType().Name }
try {
    $system = Get-CimInstance Win32_OperatingSystem
    $result.memory = @{ total_bytes = [int64]$system.TotalVisibleMemorySize * 1024; available_bytes = [int64]$system.FreePhysicalMemory * 1024 }
    $result.os = @{ name = $system.Caption; version = $system.Version; build = $system.BuildNumber }
} catch { $result.memory = Missing $_.Exception.GetType().Name; $result.os = Missing $_.Exception.GetType().Name }
try {
    $drive = (Get-Location).Drive.Name + ':'
    $logical = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$drive'"
    $storage = @{ drive = $drive; total_bytes = [int64]$logical.Size; available_bytes = [int64]$logical.FreeSpace; media_type = (Missing 'physical media type not detectable'); bus_type = (Missing 'physical bus type not detectable') }
    try {
        $disk = Get-Partition -DriveLetter $drive.Substring(0, 1) | Get-Disk | Select-Object -First 1
        if ($disk) {
            if ($disk.MediaType -and [string]$disk.MediaType -ne 'Unspecified') { $storage.media_type = [string]$disk.MediaType }
            if ($disk.BusType -and [string]$disk.BusType -ne 'Unknown') { $storage.bus_type = [string]$disk.BusType }
        }
    } catch { }
    $result.storage = $storage
} catch { $result.storage = Missing $_.Exception.GetType().Name }
$result | ConvertTo-Json -Depth 8 -Compress
