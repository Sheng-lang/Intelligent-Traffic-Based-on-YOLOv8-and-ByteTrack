# MySQL Configuration Script
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  MySQL Manual Configuration" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$mysqlBase = "C:\Program Files\MySQL\MySQL Server 8.4"
$mysqlBin = "$mysqlBase\bin"
$mysqlData = "$mysqlBase\data"

Write-Host "Checking MySQL installation..." -ForegroundColor Yellow
Write-Host ""

# Check if data directory has files
if (Test-Path $mysqlData) {
    $dataFiles = Get-ChildItem $mysqlData -ErrorAction SilentlyContinue
    Write-Host "Data directory contents:" -ForegroundColor Gray
    $dataFiles | ForEach-Object { Write-Host "  $($_.Name)" -ForegroundColor Gray }
    Write-Host ""
}

# Check for my.ini
$myIni = "$mysqlBase\my.ini"
$myIniDefault = "$mysqlBase\my-default.ini"
Write-Host "Checking configuration files..." -ForegroundColor Yellow

if (Test-Path $myIni) {
    Write-Host "Found: $myIni" -ForegroundColor Green
} elseif (Test-Path $myIniDefault) {
    Write-Host "Found: $myIniDefault" -ForegroundColor Green
    Write-Host "Copying to my.ini..." -ForegroundColor Yellow
    Copy-Item $myIniDefault $myIni -Force
} else {
    Write-Host "No configuration file found, creating..." -ForegroundColor Yellow
    
    $iniContent = @"
[mysqld]
# MySQL Server Configuration
port=3306
basedir="$mysqlBase"
datadir="$mysqlData"
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci

[client]
port=3306
"@
    Set-Content -Path $myIni -Value $iniContent -Encoding UTF8
    Write-Host "Created: $myIni" -ForegroundColor Green
}

# Try to start MySQL manually
Write-Host ""
Write-Host "Attempting to start MySQL manually..." -ForegroundColor Yellow
$ErrorActionPreference = 'Continue'

$proc = Start-Process -FilePath "$mysqlBin\mysqld.exe" -ArgumentList "--console" -PassThru -WindowStyle Hidden -RedirectStandardOutput "$mysqlData\mysql_out.log" -RedirectStandardError "$mysqlData\mysql_err.log" -ErrorAction SilentlyContinue

if ($proc -and !$proc.HasExited) {
    Write-Host "MySQL process started successfully!" -ForegroundColor Green
    Write-Host "Process ID: $($proc.Id)" -ForegroundColor Gray
    
    Start-Sleep -Seconds 3
    
    $runningProc = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
    if ($runningProc) {
        Write-Host "MySQL is running!" -ForegroundColor Green
        
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "  MySQL Started Successfully!" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
        Write-Host ""
        Write-Host "Connection Info:" -ForegroundColor Cyan
        Write-Host "  - Host: localhost" -ForegroundColor Gray
        Write-Host "  - Port: 3306" -ForegroundColor Gray
        Write-Host "  - User: root" -ForegroundColor Gray
        Write-Host "  - Password: (none)" -ForegroundColor Gray
    }
} else {
    Write-Host "Failed to start MySQL process" -ForegroundColor Red
    
    if (Test-Path "$mysqlData\mysql_err.log") {
        Write-Host ""
        Write-Host "Error log:" -ForegroundColor Red
        Get-Content "$mysqlData\mysql_err.log" -Tail 10 | ForEach-Object { Write-Host $_ -ForegroundColor Red }
    }
}

$ErrorActionPreference = 'Stop'

Write-Host ""
Write-Host "Press any key to exit..."
$host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
