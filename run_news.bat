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

echo [3/3] Generating stories.json + stories.geojson...
%PYTHON% scripts\generate_stories.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at generate_stories & exit /b 1 )

echo.
echo Done. Log: %LOG%
echo Commit public\data\stories.json, stories-by-unit.json, stories.geojson and push to deploy.
