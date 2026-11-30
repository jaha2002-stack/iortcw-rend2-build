# PERF-02B acceptance baseline (2026-11-30)

- Protected Production: PERF-03 Run 46243021766, commit e18d9ea309d87b00b5d07c4035861a6b57d4e1da. No promotion.
- Experimental functional/visual baseline: Audit V2.4 Run 46364022287, commit 76ab00bd79a821e7257e61edf14f1508184f6bcb, archive SHA256 7e76fac73320026ee3368de211debe0cf3b253fd84c16a06071e15ea0b03272d.
- User visual acceptance: 17/17 (coronas, brightness/shape, fade, occlusion, no flicker, lamps, torches, local/sun volumetric, static/dynamic shadows, doors, portals/mirrors, MSAA, no defects/crashes, perceived smoothness).
- Prior A/B/A analysis: first legacy A vs GPU B 81.47 vs 75.38 FPS; 22/6314 vs 1/3857 intervals >33.33 ms. Scene complexity differs; final A changed volumetric fire setting. Not evidence of equal-scene FPS improvement. No promotion.
- PERF-02B.1: retain V2.4 mode 1, mode 0 legacy, introduce mode 2 batched visibility/fade and vertex generation. Re-test visual criteria and comparable routes; preserve original material draw order. No production mutation.