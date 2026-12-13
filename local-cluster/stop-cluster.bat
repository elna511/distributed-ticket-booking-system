@echo off
echo Stopping HAProxy...

docker stop cockroach-haproxy

echo Stopping CockroachDB Cluster...
docker stop roach1 roach2 roach3

echo.
echo Cluster stopped successfully.
pause