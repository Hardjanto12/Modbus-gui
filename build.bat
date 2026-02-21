@echo off
echo Building Waveshare Relay Controller...
pyinstaller --clean -y RelayController.spec
echo.
echo Build complete. You can find your executable in the dist folder!
pause
