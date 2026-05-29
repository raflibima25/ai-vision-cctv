@echo off
REM ============================================================
REM  start_webcam_stream.bat
REM  Push webcam USB ke MediaMTX sebagai RTSP stream
REM  sehingga Frigate (Docker) bisa baca via host.docker.internal
REM
REM  PRASYARAT:
REM    1. ffmpeg.exe harus ada di PATH atau di folder yang sama
REM    2. mediamtx.exe harus sudah running (jalankan mediamtx.exe dulu)
REM
REM  CARA PAKAI:
REM    - Double-click file ini, ATAU
REM    - Jalankan di CMD: start_webcam_stream.bat
REM    - Untuk stop: tekan Ctrl+C
REM ============================================================

SET WEBCAM_NAME=Logi C270 HD WebCam
SET RTSP_TARGET=rtsp://localhost:8554/webcam
SET WIDTH=640
SET HEIGHT=480
SET FPS=15

echo.
echo  [CCTV AI] Memulai stream webcam ke MediaMTX...
echo  Kamera  : %WEBCAM_NAME%
echo  Target  : %RTSP_TARGET%
echo  Resolusi: %WIDTH%x%HEIGHT% @ %FPS%fps
echo.

REM Tutup ffplay/ffmpeg lain yang mungkin masih memegang kamera
echo  Menutup proses ffplay/ffmpeg lain yang mungkin masih pakai kamera...
taskkill /F /IM ffplay.exe >nul 2>&1
taskkill /F /IM ffmpeg.exe >nul 2>&1
timeout /t 1 /nobreak >nul

echo  Pastikan mediamtx.exe sudah berjalan!
echo  Tekan Ctrl+C untuk menghentikan stream.
echo.

:retry
ffmpeg ^
  -f dshow ^
  -framerate %FPS% ^
  -rtbufsize 100M ^
  -i "video=%WEBCAM_NAME%" ^
  -vf "scale=%WIDTH%:%HEIGHT%,format=yuv420p" ^
  -r %FPS% ^
  -c:v libx264 ^
  -preset ultrafast ^
  -tune zerolatency ^
  -b:v 1500k ^
  -maxrate 2000k ^
  -bufsize 3000k ^
  -g 30 ^
  -f rtsp ^
  -rtsp_transport tcp ^
  %RTSP_TARGET%

echo.
echo  [WARN] Stream terputus. Mencoba ulang dalam 3 detik...
timeout /t 3 /nobreak >nul
goto retry
