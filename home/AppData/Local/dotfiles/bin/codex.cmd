@echo off
setlocal DisableDelayedExpansion
rem The installer selects the WinGet package for this machine.
set "opts="
set "mode="
if "%~1"=="" set "NO_PROXY=localhost,127.0.0.1,::1,[::1],%NO_PROXY%"
if defined CODEX_HOME if /i not "%CODEX_HOME%"=="%USERPROFILE%\.codex" goto start
set "cfg=%USERPROFILE%\.codex\config.toml"
if not exist "%cfg%" goto start

rem Desktop updates change the versioned WindowsApps path. Check each helper separately.
rem Token 4 is the package directory for both literal and escaped TOML paths.
for /f "tokens=4 delims=\" %%D in ('%SystemRoot%\System32\findstr.exe /r /b /c:"command *= .*WindowsApps.*OpenAI[.]Codex_.*cua_node.*node_repl[.]exe" "%cfg%"') do (
    if not exist "%ProgramFiles%\WindowsApps\%%D\app\resources\cua_node\bin\node_repl.exe" set "opts=-c mcp_servers.node_repl.enabled=false -c plugins.browser@openai-bundled.enabled=false -c plugins.computer-use@openai-bundled.enabled=false -c plugins.unified-computer-use@openai-bundled.enabled=false"
)
for /f "tokens=4 delims=\" %%D in ('%SystemRoot%\System32\findstr.exe /r /b /c:"notify *= .*WindowsApps.*OpenAI[.]Codex_.*cua_node.*codex-computer-use[.]exe" "%cfg%"') do (
    if not exist "%ProgramFiles%\WindowsApps\%%D\app\resources\cua_node\bin\node_modules\@oai\sky\bin\windows\codex-computer-use.exe" set "opts=%opts% -c notify=[]"
)
rem Let Codex choose the shared server when no Desktop workaround is needed.
if not defined opts goto start
set "opts=-c features.shell_snapshot=false %opts%"
rem These local overrides require embedded mode, including resume and fork.
rem SHIFT leaves the original argument list intact.
set "mode=--no-daemon"
:scan
set item=%1
if not defined item goto start
setlocal EnableDelayedExpansion
set "arg=!item:"=!"
if "!arg!"=="--" (endlocal & goto start)
if "!arg!"=="--remote" (endlocal & goto remote)
if "!arg:~0,9!"=="--remote=" (endlocal & goto remote)
if "!arg!"=="--no-daemon" (endlocal & set "mode=" & goto next)
endlocal
:next
shift /1
goto scan

:remote
set "mode="
set "opts="
:start
rem Chain directly so cmd does not expand the arguments a second time via CALL.
"%~dp0codex-winget.cmd" %mode% %opts% %*
