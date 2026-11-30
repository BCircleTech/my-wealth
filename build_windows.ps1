$ErrorActionPreference = "Stop"

# Keep Chinese build status and error messages readable in the Windows console.
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

Set-Location -LiteralPath $PSScriptRoot

function Invoke-Python {
    param([string[]]$PythonArgs)

    & $script:PythonCommand @script:PythonPrefixArgs @PythonArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Python 命令执行失败，退出代码：$LASTEXITCODE"
    }
}

Write-Host "=== MyWealth Windows 构建 ==="

# The installer compiler must be available through PATH.
$isccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $isccCommand) {
    throw "找不到 ISCC.exe。请安装 Inno Setup，并将 ISCC.exe 所在目录加入系统 PATH 后重试。"
}
$script:IsccPath = $isccCommand.Source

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
    throw "未检测到可用的 Python 3。请安装 Python 3，并确保 py 或 python 命令可用。"
}

Write-Host "使用 Python：$script:PythonCommand"

# Prepare Python build dependencies.
Write-Host "正在准备 Python 构建依赖..."
& $script:PythonCommand @script:PythonPrefixArgs -m pip --version
if ($LASTEXITCODE -ne 0) {
    throw "当前 Python 环境没有可用的 pip，无法准备构建依赖。"
}

Invoke-Python @(
    "-m", "pip", "install", "--upgrade",
    "Flask", "Waitress", "pystray", "Pillow", "tzdata", "PyInstaller"
)

# Stage 1: package the application as a standalone, windowless executable.
Write-Host ""
Write-Host "=== 阶段 1/2：打包独立程序 ==="
Invoke-Python @(
    "-m", "PyInstaller",
    "--clean",
    "--noconfirm",
    "--onefile",
    "--noconsole",
    "--name", "MyWealth",
    "--add-data", "templates;templates",
    "--add-data", "static;static",
    "run_server.py"
)
Write-Host "独立程序已生成：$(Join-Path $PSScriptRoot 'dist\MyWealth.exe')"

# Stage 2: compile the installer using ISCC.exe from PATH.
Write-Host ""
Write-Host "=== 阶段 2/2：构建安装包 ==="
Write-Host "使用 Inno Setup 编译器：$script:IsccPath"
& $script:IsccPath (Join-Path $PSScriptRoot "MyWealth.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup 安装包构建失败，退出代码：$LASTEXITCODE"
}

Write-Host "安装包已生成：$(Join-Path $PSScriptRoot 'installer-output\MyWealth-Setup.exe')"
Write-Host "=== MyWealth Windows 构建完成 ==="
