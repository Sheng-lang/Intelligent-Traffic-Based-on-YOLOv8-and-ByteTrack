# MySQL Auto Download and Install Script
# Run by right-click -> Run with PowerShell

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  MySQL Auto Download & Install Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if MySQL is already installed
$mysqlService = Get-Service -Name "MySQL*" -ErrorAction SilentlyContinue
if ($mysqlService) {
    Write-Host "MySQL is already installed!" -ForegroundColor Green
    $mysqlService | ForEach-Object { Write-Host "Service: $($_.Name), Status: $($_.Status)" }
    exit 0
}

# Check if winget is available
Write-Host "Checking winget availability..." -ForegroundColor Yellow
try {
    $wingetPath = Get-Command winget -ErrorAction Stop
    Write-Host "winget found" -ForegroundColor Green
} catch {
    Write-Host "winget not found, trying alternative method..." -ForegroundColor Red
    
    # Try to download using Invoke-WebRequest
    $url = "https://dev.mysql.com/get/Downloads/MySQLInstaller/mysql-installer-community-8.0.40.0.msi"
    $outputPath = "$env:USERPROFILE\Downloads\mysql-installer.msi"
    
    Write-Host ""
    Write-Host "Downloading MySQL Installer from official site..." -ForegroundColor Yellow
    Write-Host "Download URL: $url" -ForegroundColor Gray
    
    try {
        Invoke-WebRequest -Uri $url -OutFile $outputPath -UseBasicParsing
        Write-Host "Download completed: $outputPath" -ForegroundColor Green
        Write-Host ""
        Write-Host "Please run the installer manually" -ForegroundColor Cyan
        
        # Try to open the file location
        Start-Process explorer.exe -ArgumentList "/select,`"$outputPath`""
    } catch {
        Write-Host "Download failed: $_" -ForegroundColor Red
        Write-Host "Please manually download from https://dev.mysql.com/downloads/installer/" -ForegroundColor Yellow
    }
    
    exit 1
}

# Use winget to install MySQL
Write-Host ""
Write-Host "Installing MySQL using winget..." -ForegroundColor Yellow
Write-Host "This may take a few minutes, please wait..." -ForegroundColor Gray
Write-Host ""

# Search for MySQL
Write-Host "Searching for available MySQL versions..." -ForegroundColor Yellow
$searchResult = winget search mysql --accept-source-agreements 2>&1

if ($searchResult -match "MySQL") {
    Write-Host "Found MySQL, starting installation..." -ForegroundColor Green
    
    # Install MySQL Community Server
    winget install Oracle.MySQL --accept-package-agreements --accept-source-agreements
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "  MySQL Installation Complete!" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
        Write-Host ""
        Write-Host "Default Configuration:" -ForegroundColor Cyan
        Write-Host "  - Port: 3306" -ForegroundColor Gray
        Write-Host "  - Username: root" -ForegroundColor Gray
        Write-Host "  - Password: (set during installation)" -ForegroundColor Gray
        Write-Host ""
        Write-Host "To start service, run: net start MySQL" -ForegroundColor Yellow
    } else {
        Write-Host "Installation encountered issues" -ForegroundColor Red
    }
} else {
    Write-Host "MySQL not found, trying direct installation..." -ForegroundColor Yellow
    winget install Oracle.MySQL --accept-package-agreements --accept-source-agreements
}

Write-Host ""
Write-Host "Press any key to exit..."
$null = $host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
