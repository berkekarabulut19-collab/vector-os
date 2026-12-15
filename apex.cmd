@echo off
setlocal
python "%~dp0backend\apex_codex_operator.py" --cwd "%CD%" %*
