$ErrorActionPreference = "Stop"

# Use UTF-8 output for build messages.
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$script:ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $script:ProjectRoot
$script:AppVersion = (Get-Content -LiteralPath (Join-Path $script:ProjectRoot "VERSION") -Raw).Trim()

function Invoke-Python {
    param([string[]]$PythonArgs)

    & $script:PythonCommand @script:PythonPrefixArgs @PythonArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed with exit code $LASTEXITCODE"
    }
}

function Get-InnoSetupVersion {
    $isccDirectory = [System.IO.Path]::GetFullPath((Split-Path -Parent $script:IsccPath)).TrimEnd('\')
    $uninstallRoots = @(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    )

    foreach ($root in $uninstallRoots) {
        foreach ($entry in Get-ChildItem -LiteralPath $root -ErrorAction SilentlyContinue) {
            $application = Get-ItemProperty -LiteralPath $entry.PSPath -ErrorAction SilentlyContinue
            if ($application.DisplayName -notlike "Inno Setup*" -or
                [string]::IsNullOrWhiteSpace($application.DisplayVersion) -or
                [string]::IsNullOrWhiteSpace($application.InstallLocation)) {
                continue
            }

            $installDirectory = [System.IO.Path]::GetFullPath($application.InstallLocation).TrimEnd('\')
            if ([string]::Equals($isccDirectory, $installDirectory, [System.StringComparison]::OrdinalIgnoreCase)) {
                return $application.DisplayVersion
            }
        }
    }

    throw "Could not determine the Inno Setup version for '$script:IsccPath' from the Windows uninstall registry."
}

Write-Host "=== MyWealth Windows build ==="

# The installer compiler must be available through PATH.
$isccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $isccCommand) {
    throw "ISCC.exe was not found. Install Inno Setup and add its directory to PATH."
}
$script:IsccPath = $isccCommand.Source
$script:InnoSetupVersion = Get-InnoSetupVersion
Write-Host "Using Inno Setup version: $script:InnoSetupVersion"

# Prefer the Windows Python launcher so the script can use its default Python.
$script:PythonCommand = $null
$script:PythonPrefixArgs = @()

if (Get-Command py -ErrorAction SilentlyContinue) {
    $script:PythonCommand = (Get-Command py).Source
    $script:PythonPrefixArgs = @("-3")
    & $script:PythonCommand @script:PythonPrefixArgs --version
    if ($LASTEXITCODE -ne 0) {
        $script:PythonCommand = $null
    }
}

if (-not $script:PythonCommand -and (Get-Command python -ErrorAction SilentlyContinue)) {
    $script:PythonCommand = (Get-Command python).Source
    $script:PythonPrefixArgs = @()
    & $script:PythonCommand --version
    if ($LASTEXITCODE -ne 0) {
        $script:PythonCommand = $null
    }
}

if (-not $script:PythonCommand) {
    throw "Python 3.11 or newer was not found. Install a supported Python version and make py or python available on PATH."
}

$script:PythonVersion = & $script:PythonCommand @script:PythonPrefixArgs -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
if ($LASTEXITCODE -ne 0) {
    throw "Could not determine the selected Python version."
}
if ([version]$script:PythonVersion -lt [version]"3.11") {
    throw "Python 3.11 or newer is required. The selected interpreter is Python $script:PythonVersion."
}

Write-Host "Using Python: $script:PythonCommand"

# Prepare Python build dependencies.
Write-Host "Preparing Python build dependencies..."
& $script:PythonCommand @script:PythonPrefixArgs -m pip --version
if ($LASTEXITCODE -ne 0) {
    throw "pip is not available in the selected Python environment."
}

Invoke-Python @(
    "-m", "pip", "install", "--upgrade",
    "Flask", "Waitress", "pystray", "Pillow", "tzdata", "litellm", "PyInstaller"
)

# PyInstaller needs ICO files for the Windows executable icons.
$script:MyWealthIconPath = Join-Path $script:ProjectRoot "build\MyWealth.ico"
Invoke-Python @(
    (Join-Path $PSScriptRoot "prepare_icon.py"),
    "--source", (Join-Path $PSScriptRoot "app_icon.png"),
    "--destination", $script:MyWealthIconPath
)
$script:MigrateIconPath = Join-Path $script:ProjectRoot "build\migrate.ico"
Invoke-Python @(
    (Join-Path $PSScriptRoot "prepare_icon.py"),
    "--source", (Join-Path $PSScriptRoot "migrate_icon.png"),
    "--destination", $script:MigrateIconPath
)

# Stage 1: package the application as a standalone, windowless executable.
Write-Host ""
Write-Host "=== Stage 1/2: package the executables ==="
Invoke-Python @(
    "-m", "PyInstaller",
    "--clean",
    "--noconfirm",
    "--onefile",
    "--noconsole",
    "--name", "MyWealth",
    "--icon", $script:MyWealthIconPath,
    "--manifest", "scripts\windows-manifest.xml",
    "--add-data", "app\templates;templates",
    "--add-data", "app\static;static",
    "--collect-data", "litellm",
    "--collect-submodules", "litellm.rust_bridge.host",
    "--collect-submodules", "tiktoken_ext",
    "app\run_server.py"
)
Write-Host "Executable created: $(Join-Path $script:ProjectRoot 'dist\MyWealth.exe')"

Invoke-Python @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--onefile",
    "--name", "Migrate",
    "--icon", $script:MigrateIconPath,
    "app\migrate.py"
)
Write-Host "Migration executable created: $(Join-Path $script:ProjectRoot 'dist\Migrate.exe')"

# Stage 2: compile the installer using ISCC.exe from PATH.
Write-Host ""
Write-Host "=== Stage 2/2: build the installer ==="
Write-Host "Using Inno Setup compiler: $script:IsccPath"
& $script:IsccPath (Join-Path $PSScriptRoot "MyWealth.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE"
}

Write-Host "Installer created: $(Join-Path $script:ProjectRoot "installer-output\MyWealth-Setup-$script:AppVersion.exe")"
Write-Host "Writing build environment report..."
Invoke-Python @(
    (Join-Path $PSScriptRoot "write_build_environment.py"),
    "--inno-setup-version", $script:InnoSetupVersion,
    "--powershell-version", $PSVersionTable.PSVersion.ToString()
)
Write-Host "Build environment report created: $(Join-Path $script:ProjectRoot 'installer-output\BUILD-ENVIRONMENT.md')"
Write-Host "=== MyWealth Windows build complete ==="
