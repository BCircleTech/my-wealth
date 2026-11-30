$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

function Invoke-Python {
    param([string[]]$PythonArgs)

    & $script:PythonCommand @script:PythonPrefixArgs @PythonArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Python 命令执行失败，退出代码：$LASTEXITCODE"
    }
}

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
    Write-Error "未检测到可用的 Python 3 环境。请先安装 Python 3，并确保 py 或 python 命令可用。"
    exit 1
}

# Ensure pip is available in the selected Python environment.
& $script:PythonCommand @script:PythonPrefixArgs -m pip --version
if ($LASTEXITCODE -ne 0) {
    Write-Error "当前 Python 环境没有可用的 pip，无法安装 PyInstaller。"
    exit 1
}

# Upgrade runtime dependencies, Windows time-zone data, and the build tool.
Write-Host "正在更新 Flask、Waitress、tzdata 和 PyInstaller..."
Invoke-Python @("-m", "pip", "install", "--upgrade", "Flask", "Waitress", "tzdata", "PyInstaller")

# Build a one-file executable and bundle Flask's templates and static assets.
Invoke-Python @(
    "-m", "PyInstaller",
    "--clean",
    "--noconfirm",
    "--onefile",
    "--name", "MyWealth",
    "--add-data", "templates;templates",
    "--add-data", "static;static",
    "run_server.py"
)

Write-Host "构建完成：$PSScriptRoot\dist\MyWealth.exe"
