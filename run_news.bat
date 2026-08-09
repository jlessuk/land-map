@echo off
setlocal

set PYTHON=scripts\venv\Scripts\python.exe
set LOG=data\news-pipeline.log

echo === News Pipeline === > %LOG%
echo Started: %DATE% %TIME% >> %LOG%

echo [1/2] Searching GDELT + Google News for candidate articles...
%PYTHON% scripts\fetch_news.py --days 3 >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at fetch_news & exit /b 1 )

echo [2/2] Publishing candidates to D1 + rebuilding search index...
%PYTHON% scripts\generate_stories.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at generate_stories & exit /b 1 )

echo.
echo Done. Log: %LOG%
echo New candidates are pending review at /review.html — nothing is live until you approve them.
echo If public\data\search-index.json changed, commit and push it to deploy.
