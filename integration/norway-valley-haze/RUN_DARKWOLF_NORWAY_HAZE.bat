@echo off
setlocal
pushd "%~dp0"
set "DARKWOLF_PERF_DIR="
set "DARKWOLF_PERF_GPU="
set "DARKWOLF_PERF_SHADOW_POOL="
set "DARKWOLF_PERF_NVX="
"%CD%\ioWolfSP.x64.exe" +set fs_basepath "%CD%" +set fs_homepath "%CD%\DW_Norway_Haze_Home" +set cl_renderer rend2 +set r_renderer rend2 +set r_dwSunRaysGpuQuery 1 +set r_flareGpuVisibility 2 +set r_dwFlareFrameErrors 4 +set r_dwWorldDirectCapture 1 +set r_dwPointDirectCapture 1 +set r_dwNorwayRailingFogFix 1 +set r_dwSunVolTransitionAA 1 +set r_dwNorwayHaze 0
popd
