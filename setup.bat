@echo off
REM ============================================================================
REM  OpenCode Setup Script for Windows
REM  Zero-cost Claude Code Wrapper + OpenRouter Redirect
REM  "Heman" Maintenance Daemon Integration
REM ============================================================================
title OpenCode Setup — Claude Code + OpenRouter

setlocal enabledelayedexpansion

echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║       OpenCode v1.0 — Windows Setup          ║
echo  ╚══════════════════════════════════════════════╝
echo.
echo  This script will:
echo   1. Check prerequisites (Node.js, npm, Python)
echo   2. Install Claude Code CLI globally
echo   3. Configure OpenRouter proxy in ~/.claude/settings.json
echo   4. Optionally set up the Heman maintenance daemon
echo.

REM ---- Check Node.js ----
echo [1/4] Checking prerequisites...
where node >nul 2>&1
if %errorlevel% neq 0 (
    echo  ✗ Node.js is not installed.
    echo  Please install Node.js v18+ from https://nodejs.org/
    pause
    exit /b 1
)
for /f "tokens=*" %%a in ('node --version') do set NODE_VER=%%a
echo  ✓ Node.js detected: %NODE_VER%

where npm >nul 2>&1
if %errorlevel% neq 0 (
    echo  ✗ npm is not installed.
    pause
    exit /b 1
)
for /f "tokens=*" %%a in ('npm --version') do set NPM_VER=%%a
echo  ✓ npm detected: %NPM_VER%

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo  ✗ Python is not installed or not on PATH.
    echo  Please install Python 3.8+ from https://python.org/
    pause
    exit /b 1
)
for /f "tokens=*" %%a in ('python --version') do set PY_VER=%%a
echo  ✓ %PY_VER%
echo.

REM ---- Get OpenRouter API Key ----
echo [2/4] OpenRouter API Key (optional but recommended)
echo  Get a free key at: https://openrouter.ai/keys
set /p OPENROUTER_KEY="  Enter your key (or press Enter to skip): "
echo.

REM ---- Install Claude Code ----
echo [3/4] Installing Claude Code CLI...
call npm install -g @anthropic-ai/claude-code
if %errorlevel% equ 0 (
    echo  ✓ Claude Code installed globally
) else (
    echo  ⚠ npm install encountered issues. Check output above.
)
echo.

REM ---- Configure OpenRouter Proxy ----
echo [4/4] Writing OpenRouter proxy configuration...

REM Create ~/.claude directory if needed
if not exist "%USERPROFILE%\.claude" mkdir "%USERPROFILE%\.claude"

REM Write settings.json
if "%OPENROUTER_KEY%"=="" (
    set "AUTH_LINE="
) else (
    set "AUTH_LINE=    \"ANTHROPIC_AUTH_TOKEN\": \"%OPENROUTER_KEY%\","
)

(
echo {
echo   "env": {
echo     "ANTHROPIC_BASE_URL": "https://openrouter.ai/api",
%AUTH_LINE%
echo     "ANTHROPIC_API_KEY": "",
echo     "CLAUDE_CODE_SKIP_FAST_MODE_ORG_CHECK": "1",
echo     "CLAUDE_CODE_MODEL": "qwen/qwen-2.5-coder-32b:free"
echo   }
echo }
) > "%USERPROFILE%\.claude\settings.json"

if exist "%USERPROFILE%\.claude\settings.json" (
    echo  ✓ Configuration written to %%USERPROFILE%%\.claude\settings.json
) else (
    echo  ✗ Failed to write configuration
    pause
    exit /b 1
)
echo.

REM ---- Clear old cache ----
echo  Cleaning previous Claude cache...
if exist "%USERPROFILE%\.claude.json" (
    del "%USERPROFILE%\.claude.json"
    echo  ✓ Cache cleared
) else (
    echo  ℹ No cache to clear
)
echo.

REM ---- Summary ----
echo  ╔══════════════════════════════════════════════╗
echo  ║       OpenCode Setup Complete!               ║
echo  ╚══════════════════════════════════════════════╝
echo.
echo  Configuration Summary:
echo    Base URL:  https://openrouter.ai/api
echo    Model:     qwen/qwen-2.5-coder-32b:free
echo    API Key:   %OPENROUTER_KEY:~0,12%... (masked)
echo.
echo  Next Steps:
echo    1. Run 'claude' to start using Claude Code via OpenRouter
echo    2. Run 'python opencode.py daemon start' for daily maintenance
echo    3. Or run 'python opencode.py run-once' for a one-time health check
echo.
echo  Quick test:
echo    python opencode.py status
echo.

pause