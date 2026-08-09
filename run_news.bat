@echo off
setlocal

set PYTHON=scripts\venv\Scripts\python.exe
set LOG=data\news-pipeline.log

echo === News Pipeline === > %LOG%
echo Started: %DATE% %TIME% >> %LOG%

echo [1/3] Fetching articles from RSS feeds...
%PYTHON% scripts\fetch_news.py --days 90 >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at fetch_news & exit /b 1 )

echo [2/3] Tagging articles to land units...
%PYTHON% scripts\tag_stories.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at tag_stories & exit /b 1 )

echo [3/3] Publishing to D1 + rebuilding search index...
%PYTHON% scripts\generate_stories.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at generate_stories & exit /b 1 )

echo.
echo Done. Log: %LOG%
echo New stories are pending approval in D1 — nothing is live until approved.
echo If public\data\search-index.json changed, commit and push it to deploy.
