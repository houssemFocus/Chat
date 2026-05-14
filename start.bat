@echo off
echo Starting ChatApp...
docker-compose up -d --build
echo.
echo ChatApp is starting!
echo Open your browser: https://172.26.33.20:11080 (or http://172.26.33.20:11000)
echo.
pause

