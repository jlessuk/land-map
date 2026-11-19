@echo off
setlocal

set PYTHON=scripts\venv\Scripts\python.exe
set LOG=data\pipeline.log

echo === Land Map Pipeline === > %LOG%
echo Started: %DATE% %TIME% >> %LOG%

echo [1/5] Fetching bills from Congress.gov...
%PYTHON% scripts\fetch_bills.py --hours 24 >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at fetch_bills & exit /b 1 )

echo [2/5] Matching bill text to PAD-US units...
%PYTHON% scripts\match_bills.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at match_bills & exit /b 1 )

echo [3/5] Classifying risk levels...
%PYTHON% scripts\classify_risk.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at classify_risk & exit /b 1 )

echo [4/5] Auto-accepting exact matches...
%PYTHON% scripts\auto_accept.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at auto_accept & exit /b 1 )

echo [5/5] Generating at-risk.geojson...
set OGR_GEOJSON_MAX_OBJ_SIZE=0
%PYTHON% scripts\generate_at_risk.py >> %LOG% 2>&1
if errorlevel 1 ( echo FAILED at generate_at_risk & exit /b 1 )

echo.
echo Done. Log: %LOG%
echo Commit public\data\at-risk.geojson and push to deploy.
