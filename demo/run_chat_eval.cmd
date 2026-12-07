@echo off
rem Runs every "<variant> <split> [head]" line of backend\evals\queue.txt through the chatbot eval.
rem "head" = run it on demo\.state\head\backend (a copy of the last commit) for a before/after comparison.
rem Needs llama-server running (START_NYAYMITRA.cmd). Log: demo\.state\eval\run.log
cd /d "%~dp0..\backend"
set PYTHONIOENCODING=utf-8
set "NM_EVAL_OUT=%~dp0.state\eval"
set "PY=%~dp0..\backend\.venv\Scripts\python.exe"
if not exist "%NM_EVAL_OUT%" mkdir "%NM_EVAL_OUT%"
echo started %DATE% %TIME% > "%NM_EVAL_OUT%\run.log"
for /f "usebackq eol=# tokens=1,2,3" %%a in ("evals\queue.txt") do (
  echo === %%a %%b %%c >> "%NM_EVAL_OUT%\run.log"
  if "%%c"=="head" (
    pushd "%~dp0.state\head\backend"
    "%PY%" -m evals.chat_eval --variant %%a --split %%b --label head-%%a >> "%NM_EVAL_OUT%\run.log" 2>&1
    popd
  ) else (
    "%PY%" -m evals.chat_eval --variant %%a --split %%b >> "%NM_EVAL_OUT%\run.log" 2>&1
  )
)
echo finished >> "%NM_EVAL_OUT%\run.log"
