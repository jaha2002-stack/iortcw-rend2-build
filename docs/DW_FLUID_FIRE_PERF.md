# Performance gate

Windows CPU/GPU and frame pacing pending. Target 13.333 ms per frame at 75 FPS, provisional active GPU target 0.35 ms. Four optional programs at startup. One vec3 update per affected stage via uniform cache. Same texture fetch count. Measure startup separately.

Use the same saved position and profile, warm up, record 3–5 equal runs OFF/OFF/ON each at 75 and uncapped. Include idle, close torch, candle group and rotation. Record resolution, MSAA, GPU, driver and settings. Compare median, P95/P99, 1% low, spike counts above 13.33/16.67/20 ms, draws and resolves using the existing profiler and repeat without logging. Reject any consistent regression beyond A/A variation.
