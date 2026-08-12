# 运维综合管理平台 —— 源码环境一键安装与启动（Windows PowerShell）
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

Write-Host "==> [1/4] 检查并安装工具链"

function Test-Command {
  param([string]$Name)
  return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Refresh-Path {
  # 让刚安装的工具在当前会话可用（读注册表的系统/用户 PATH 并合并）
  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
  $env:Path = "$machinePath;$userPath"
}

# --- uv ---
if (Test-Command uv) {
  Write-Host "  uv 已安装: $(uv --version)"
}
else {
  Write-Host "  未检测到 uv，正在安装..."
  try {
    Invoke-RestMethod -Uri "https://astral.sh/uv/install.ps1" -OutFile "$env:TEMP\install-uv.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$env:TEMP\install-uv.ps1"
  }
  catch {
    Write-Host "  uv 自动安装失败：$($_.Exception.Message)" -ForegroundColor Red
    Write-Host "  请手动安装：https://docs.astral.sh/uv/ 后重新运行本脚本" -ForegroundColor Red
    exit 1
  }
  Remove-Item "$env:TEMP\install-uv.ps1" -ErrorAction SilentlyContinue
  Refresh-Path
  Test-Command uv | Out-Null
  if (-not (Test-Command uv)) {
    Write-Host "  uv 安装后仍不可用，请重开终端后重新运行本脚本" -ForegroundColor Red
    exit 1
  }
  Write-Host "  uv 安装完成: $(uv --version)"
}

# uv 需要 Python 3.12（backend/.python-version）来创建虚拟环境；缺失时自动安装
if (-not (uv python find 3.12 2>$null)) {
  Write-Host "  未检测到 Python 3.12，正在通过 uv 安装..."
  uv python install 3.12
}

# --- Node.js / npm ---
$NodeOK = $false
if (Test-Command node) {
  try {
    $major = [int]((node -v).TrimStart("v").Split(".")[0])
    if ($major -ge 22 -and (Test-Command npm)) { $NodeOK = $true }
  }
  catch { $NodeOK = $false }
}

if ($NodeOK) {
  Write-Host "  Node.js/npm 已安装: node $(node -v)"
}
else {
  Write-Host "  未检测到 Node.js >= 22.12，正在安装..."
  if (Test-Command winget) {
    winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements
    Refresh-Path
  }
  else {
    Write-Host "  未检测到 winget，请手动安装 Node.js：https://nodejs.org/（>= 22.12）" -ForegroundColor Red
    exit 1
  }
  if (-not (Test-Command node) -or -not (Test-Command npm)) {
    Write-Host "  Node.js 安装后需重开终端才能生效，请重新运行本脚本" -ForegroundColor Red
    exit 1
  }
  Write-Host "  Node.js 安装完成: node $(node -v)"
}

Write-Host "==> [2/4] 安装依赖"
if (Test-Path (Join-Path $Backend ".venv")) {
  Write-Host "  backend\.venv 已存在，跳过 uv sync"
}
else {
  Push-Location $Backend
  try { uv sync } finally { Pop-Location }
}

if (Test-Path (Join-Path $Frontend "node_modules")) {
  Write-Host "  frontend\node_modules 已存在，跳过 npm install"
}
else {
  Push-Location $Frontend
  try { npm install } finally { Pop-Location }
}

Write-Host "==> [3/4] 启动开发服务（监听 0.0.0.0，局域网可访问）"
Write-Host "  后端 API: http://localhost:8000/docs"
Write-Host "  前端页面: http://localhost:8001"
Write-Host "  默认账号: admin / admin123"
Write-Host "  Ctrl+C 停止"

$BackendProc = Start-Process -FilePath "uv" -ArgumentList "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload" -WorkingDirectory $Backend -NoNewWindow -PassThru
$FrontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory $Frontend -NoNewWindow -PassThru

# 递归终止整个进程树：uv run → uvicorn --reload → worker、npm → node/vite
function Stop-ProcessTree {
  param([Parameter(Mandatory)][int]$ProcessId)
  Get-CimInstance Win32_Process -Filter "ParentProcessId=$ProcessId" -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-ProcessTree -ProcessId $_.ProcessId }
  Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

try {
  Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
}
finally {
  Stop-ProcessTree -ProcessId $BackendProc.Id
  Stop-ProcessTree -ProcessId $FrontendProc.Id
}
