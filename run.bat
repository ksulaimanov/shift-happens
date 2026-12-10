@echo off
rem Запуск демо одной командой: бэкенд (uvicorn) + собранный фронт (vite preview).
rem Переменные: BACKEND_PORT (8000), FRONT_PORT (5173), RESET=1 (сбросить БД к исходному состоянию).
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
if not defined BACKEND_PORT set "BACKEND_PORT=8000"
if not defined FRONT_PORT set "FRONT_PORT=5173"
set "VENV=%ROOT%\backend\.venv"

rem --- проверки окружения ---
rem PY ищется в порядке: py -3, python, python3; заглушка Microsoft Store
rem (python.exe из WindowsApps, которая просто открывает Store) отбрасывается
rem проверкой "-c import sys" — у неё это не выполняется, идём к следующему варианту.
set "PY="

where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys" >nul 2>nul
  if not errorlevel 1 set "PY=py -3"
)

if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=python"
  )
)

if not defined PY (
  where python3 >nul 2>nul
  if not errorlevel 1 (
    python3 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=python3"
  )
)

if not defined PY ( echo ОШИБКА: не найден Python. Установите Python 3.11+ и повторите запуск. & goto :fail )
where node >nul 2>nul || ( echo ОШИБКА: не найден Node.js. Установите Node.js 20+ и повторите запуск. & goto :fail )

%PY% -c "import sys; sys.exit(0 if sys.version_info ^>= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 (
  for /f "usebackq delims=" %%v in (`%PY% --version 2^>^&1`) do set "PYVER=%%v"
  echo ОШИБКА: нужен Python 3.11 или новее, у вас обнаружен %PYVER%. Обновите Python и запустите снова.
  goto :fail
)

for /f "usebackq delims=" %%v in (`node --version`) do set "NODEVER=%%v"
node -e "process.exit(parseInt(process.versions.node) ^>= 20 ? 0 : 1)" >nul 2>nul
if errorlevel 1 ( echo ОШИБКА: нужен Node.js 20 или новее, у вас обнаружен %NODEVER%. Обновите Node.js и запустите снова. & goto :fail )

for %%P in (%BACKEND_PORT% %FRONT_PORT%) do (
  netstat -ano | findstr /R /C:":%%P .*LISTENING" >nul && ( echo ОШИБКА: порт %%P уже занят. Закройте программу, которая его использует, или задайте другой: set BACKEND_PORT=... ^& set FRONT_PORT=... & goto :fail )
)
if not "%BACKEND_PORT%"=="8000" echo ПРЕДУПРЕЖДЕНИЕ: фронт проксирует /api и /auth на порт 8000 ^(frontend\vite.config.ts^); при другом BACKEND_PORT вход с фронта работать не будет.

rem --- бэкенд: окружение и зависимости ---
set "VENVPY=%VENV%\Scripts\python.exe"
if not exist "%VENVPY%" (
  echo =^> Создаю виртуальное окружение backend\.venv...
  %PY% -m venv "%VENV%" || ( echo ОШИБКА: не удалось создать backend\.venv. & goto :fail )
)
rem Дальше везде используем %PY% — теперь это python.exe из venv, а не системный.
set "PY=%VENVPY%"
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, openpyxl, multipart" 2>nul
if errorlevel 1 (
  echo =^> Устанавливаю зависимости бэкенда ^(нужен интернет^)...
  "%PY%" -m pip install -q -r "%ROOT%\backend\requirements.txt" || echo ПРЕДУПРЕЖДЕНИЕ: pip install завершился с ошибкой.
  "%PY%" -c "import fastapi, uvicorn, sqlalchemy, openpyxl, multipart" 2>nul || ( echo ОШИБКА: зависимости бэкенда не установлены. Подключитесь к интернету и повторите запуск. & goto :fail )
) else (
  echo =^> Зависимости бэкенда уже установлены.
)

rem --- БД ---
if "%RESET%"=="1" (
  echo =^> RESET=1: сбрасываю БД к исходному состоянию...
  "%PY%" "%ROOT%\scripts\reset_demo.py" || ( echo ОШИБКА: не удалось сбросить БД. & goto :fail )
) else (
  echo =^> Загружаю исходные данные в БД ^(повторный запуск безопасен^)...
  pushd "%ROOT%\backend"
  "%PY%" seed.py
  if errorlevel 1 (
    if exist shift_happens.db ( echo ПРЕДУПРЕЖДЕНИЕ: seed не выполнен, продолжаю с существующей БД. ) else ( echo ОШИБКА: не удалось создать БД ^(seed.py^). & popd & goto :fail )
  )
  popd
)

rem --- запуск бэкенда (в этом же окне, вывод в лог; закрытие окна останавливает процессы) ---
echo =^> Запускаю бэкенд на 0.0.0.0:%BACKEND_PORT% ^(лог: backend.log^)...
pushd "%ROOT%\backend"
start "" /b "%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port %BACKEND_PORT% >"%ROOT%\backend.log" 2>&1
popd
call :wait_http http://127.0.0.1:%BACKEND_PORT%/health 30 || ( echo ОШИБКА: бэкенд не запустился за 30 секунд, см. backend.log & goto :stop_fail )

rem --- фронтенд ---
cd /d "%ROOT%\frontend" || ( echo ОШИБКА: нет каталога frontend. & goto :stop_fail )

rem Офлайн-путь: node_modules нет (например, принесли только папку dist без
rem интернета), но готовая сборка уже есть — раздаём её через встроенный
rem сервер Python без Node вообще. Запасной путь, основной — dev/build ниже.
set "FRONT_MODE=dev"
if not exist node_modules if exist dist\index.html set "FRONT_MODE=static"
set "STATICPY=%TEMP%\shift_happens_static_server.py"
set "STATICPY_B64=aW1wb3J0IGh0dHAuc2VydmVyLCBzb2NrZXRzZXJ2ZXIsIHVybGxpYi5yZXF1ZXN0LCB1cmxsaWIuZXJyb3IsIHN5cywgb3MKCnBvcnQgPSBpbnQoc3lzLmFyZ3ZbMV0pCmJhY2tlbmQgPSBzeXMuYXJndlsyXQpvcy5jaGRpcihzeXMuYXJndlszXSkKCmNsYXNzIEhhbmRsZXIoaHR0cC5zZXJ2ZXIuU2ltcGxlSFRUUFJlcXVlc3RIYW5kbGVyKToKICAgIGRlZiBfcHJveHkoc2VsZiwgbWV0aG9kKToKICAgICAgICBsZW5ndGggPSBpbnQoc2VsZi5oZWFkZXJzLmdldCgiQ29udGVudC1MZW5ndGgiKSBvciAwKQogICAgICAgIGJvZHkgPSBzZWxmLnJmaWxlLnJlYWQobGVuZ3RoKSBpZiBsZW5ndGggZWxzZSBOb25lCiAgICAgICAgcmVxID0gdXJsbGliLnJlcXVlc3QuUmVxdWVzdChiYWNrZW5kICsgc2VsZi5wYXRoLCBkYXRhPWJvZHksIG1ldGhvZD1tZXRob2QpCiAgICAgICAgZm9yIGggaW4gKCJBdXRob3JpemF0aW9uIiwgIkNvbnRlbnQtVHlwZSIpOgogICAgICAgICAgICBpZiBoIGluIHNlbGYuaGVhZGVyczoKICAgICAgICAgICAgICAgIHJlcS5hZGRfaGVhZGVyKGgsIHNlbGYuaGVhZGVyc1toXSkKICAgICAgICB0cnk6CiAgICAgICAgICAgIHJlc3AgPSB1cmxsaWIucmVxdWVzdC51cmxvcGVuKHJlcSkKICAgICAgICAgICAgc3RhdHVzID0gcmVzcC5zdGF0dXMKICAgICAgICBleGNlcHQgdXJsbGliLmVycm9yLkhUVFBFcnJvciBhcyBlOgogICAgICAgICAgICByZXNwID0gZQogICAgICAgICAgICBzdGF0dXMgPSBlLmNvZGUKICAgICAgICBzZWxmLnNlbmRfcmVzcG9uc2Uoc3RhdHVzKQogICAgICAgIGZvciBrLCB2IGluIHJlc3AuaGVhZGVycy5pdGVtcygpOgogICAgICAgICAgICBpZiBrLmxvd2VyKCkgbm90IGluICgidHJhbnNmZXItZW5jb2RpbmciLCAiY29ubmVjdGlvbiIpOgogICAgICAgICAgICAgICAgc2VsZi5zZW5kX2hlYWRlcihrLCB2KQogICAgICAgIHNlbGYuZW5kX2hlYWRlcnMoKQogICAgICAgIHNlbGYud2ZpbGUud3JpdGUocmVzcC5yZWFkKCkpCgogICAgZGVmIGRvX0dFVChzZWxmKToKICAgICAgICBpZiBzZWxmLnBhdGguc3RhcnRzd2l0aCgiL2FwaSIpIG9yIHNlbGYucGF0aC5zdGFydHN3aXRoKCIvYXV0aCIpOgogICAgICAgICAgICBzZWxmLl9wcm94eSgiR0VUIikKICAgICAgICBlbHNlOgogICAgICAgICAgICBzdXBlcigpLmRvX0dFVCgpCgogICAgZGVmIGRvX1BPU1Qoc2VsZik6CiAgICAgICAgc2VsZi5fcHJveHkoIlBPU1QiKQoKICAgIGRlZiBkb19QQVRDSChzZWxmKToKICAgICAgICBzZWxmLl9wcm94eSgiUEFUQ0giKQoKICAgIGRlZiBkb19ERUxFVEUoc2VsZik6CiAgICAgICAgc2VsZi5fcHJveHkoIkRFTEVURSIpCgogICAgZGVmIGxvZ19tZXNzYWdlKHNlbGYsIGZtdCwgKmFyZ3MpOgogICAgICAgIHBhc3MKCmNsYXNzIFNlcnZlcihzb2NrZXRzZXJ2ZXIuVGhyZWFkaW5nTWl4SW4sIHNvY2tldHNlcnZlci5UQ1BTZXJ2ZXIpOgogICAgIyDQntC00LjQvSDQutC70LjQtdC90YIg0YEg0LfQsNCy0LjRgdGI0LjQvCDQv9C+0YLQvtC60L7QstGL0LwgL2FwaS3Qt9Cw0L/RgNC+0YHQvtC8INC90LUg0LTQvtC70LbQtdC9INCx0LvQvtC60LjRgNC+0LLQsNGC0YwKICAgICMg0L7RgdGC0LDQu9GM0L3Ri9GFIOKAlCDQvtC00L3QvtC/0L7RgtC+0YfQvdGL0LkgVENQU2VydmVyINC40LzQtdC90L3QviDRgtCw0Log0Lgg0LTQtdC70LDQuy4KICAgIGFsbG93X3JldXNlX2FkZHJlc3MgPSBUcnVlCiAgICBkYWVtb25fdGhyZWFkcyA9IFRydWUKCndpdGggU2VydmVyKCgiMC4wLjAuMCIsIHBvcnQpLCBIYW5kbGVyKSBhcyBodHRwZDoKICAgIGh0dHBkLnNlcnZlX2ZvcmV2ZXIoKQo="

if "%FRONT_MODE%"=="static" (
  echo =^> node_modules нет, но frontend\dist уже собран — раздаю готовую сборку без npm ^(офлайн-режим^)...
  powershell -NoProfile -Command "[IO.File]::WriteAllText('%STATICPY%', [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%STATICPY_B64%')))" || ( echo ОШИБКА: не удалось подготовить статический сервер фронта. & goto :stop_fail )
  echo =^> Запускаю фронт на 0.0.0.0:%FRONT_PORT% статическим сервером Python ^(лог: frontend.log^)...
  start "" /b cmd /c ""%PY%" "%STATICPY%" %FRONT_PORT% http://127.0.0.1:%BACKEND_PORT% "%ROOT%\frontend\dist" >"%ROOT%\frontend.log" 2>&1"
) else (
  if not exist node_modules (
    echo =^> Устанавливаю npm-зависимости ^(нужен интернет^)...
    call npm install || echo ПРЕДУПРЕЖДЕНИЕ: npm install завершился с ошибкой.
    if not exist node_modules ( echo ОШИБКА: node_modules не установлены. Подключитесь к интернету и повторите запуск. & goto :stop_fail )
  ) else (
    echo =^> npm-зависимости уже установлены.
  )
  echo =^> Собираю фронт ^(npm run build^)...
  call npm run build >"%ROOT%\frontend-build.log" 2>&1
  if errorlevel 1 (
    if exist dist ( echo ПРЕДУПРЕЖДЕНИЕ: сборка фронта не удалась ^(frontend-build.log^), использую предыдущую сборку dist. ) else ( echo ОШИБКА: сборка фронта не удалась и готовой сборки dist нет, см. frontend-build.log & goto :stop_fail )
  )
  echo =^> Запускаю фронт на 0.0.0.0:%FRONT_PORT% ^(лог: frontend.log^)...
  start "" /b cmd /c "node_modules\.bin\vite.cmd preview --host 0.0.0.0 --port %FRONT_PORT% --strictPort >"%ROOT%\frontend.log" 2>&1"
)
call :wait_http http://127.0.0.1:%FRONT_PORT%/ 30 || ( echo ОШИБКА: фронт не запустился за 30 секунд, см. frontend.log & goto :stop_fail )

rem --- адрес для телефонов ---
echo.
echo Демо запущено.
echo   На ноутбуке:  http://localhost:%FRONT_PORT%
set "FOUND="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '169.254*' -and $_.IPAddress -ne '127.0.0.1' -and $_.InterfaceAlias -notmatch 'vEthernet|Loopback|VirtualBox|VMware|Bluetooth' } | Select-Object -ExpandProperty IPAddress"`) do (
  echo   С телефонов:  http://%%i:%FRONT_PORT%  ^(телефон в той же Wi-Fi сети^)
  set "FOUND=1"
)
if not defined FOUND echo ПРЕДУПРЕЖДЕНИЕ: IP ноутбука определить не удалось: подключитесь к Wi-Fi и узнайте IP командой ipconfig ^(см. docs\demo.md^).
echo.
echo Для остановки нажмите любую клавишу в этом окне ^(или закройте окно^).
pause >nul
goto :stop

:stop_fail
call :kill_ports
goto :fail

:stop
echo =^> Останавливаю сервисы...
call :kill_ports
echo =^> Остановлено.
endlocal
exit /b 0

:kill_ports
powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -LocalPort %BACKEND_PORT%,%FRONT_PORT% -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
exit /b 0

:wait_http
powershell -NoProfile -Command "for($i=0;$i -lt %2;$i++){ try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 '%1' | Out-Null; exit 0 } catch { Start-Sleep 1 } }; exit 1"
exit /b %errorlevel%

:fail
echo.
pause
endlocal
exit /b 1
