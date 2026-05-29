@echo off
REM Tampilkan semua kamera yang tersedia di Windows (DirectShow)
REM Jalankan ini jika nama kamera berbeda atau ingin cek device yang ada

echo.
echo  [CCTV AI] Daftar kamera yang tersedia di sistem:
echo  ================================================
ffmpeg -list_devices true -f dshow -i dummy 2>&1 | findstr /i "video"
echo.
echo  Salin nama kamera (termasuk tanda kutip) ke WEBCAM_NAME di start_webcam_stream.bat
pause
