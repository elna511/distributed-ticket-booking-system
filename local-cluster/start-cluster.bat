@echo off
echo Starting CockroachDB Cluster...

docker start roach1 roach2 roach3

timeout /t 10 /nobreak >nul

echo Starting HAProxy...
cd /d C:\Users\sh138\CockroachDB_HAProxy
docker start cockroach-haproxy

echo.
docker ps
pause