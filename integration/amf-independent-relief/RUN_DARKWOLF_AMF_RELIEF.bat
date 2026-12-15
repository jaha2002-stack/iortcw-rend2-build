@echo off
setlocal
pushd "%~dp0"
set "DARKWOLF_PERF_DIR="
set "DARKWOLF_PERF_GPU="
set "DARKWOLF_PERF_SHADOW_POOL="
set "DARKWOLF_PERF_NVX="
set "AMF_HOME=%CD%\DW_AMF_RELIEF_Home"
if not exist "%AMF_HOME%\Main\" mkdir "%AMF_HOME%\Main"
copy /Y "AMF_ASSETS\zzzzzzzz_amf_v3a_cathedrale.pk3" "%AMF_HOME%\Main\" >nul
if errorlevel 1 goto copy_failed
"%CD%\ioWolfSP.x64.exe" +set fs_basepath "%CD%" +set fs_homepath "%AMF_HOME%" +set cl_renderer rend2 +set r_renderer rend2 +set r_dwSunRaysGpuQuery 1 +set r_flareGpuVisibility 2 +set r_dwFlareFrameErrors 4 +set r_dwWorldDirectCapture 1 +set r_dwPointDirectCapture 1 +set r_dwAmfReliefMaterial textures/cathedrale_wall/cathedrale_c06dm +set r_dwAmfRelief 0
popd
exit /b
:copy_failed
echo Could not install the AMF relief PK3 into the test profile.
pause
popd
exit /b 1
