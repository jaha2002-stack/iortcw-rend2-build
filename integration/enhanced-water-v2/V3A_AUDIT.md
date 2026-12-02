# Advanced Water V3 — milestone A

Protected production: Run 46628727827. Experimental reference: V2.2 Run 46713225653. V3A is a test, never a promotion.

## Audit findings
- tr_scene.c supplies simulation time; tr_shade.c builds shaderTime and authored affine texmods. V2.2 used its own world UV motion rather than the material transform.
- tr_main.c R_MirrorViewBySurface/R_RenderView can enqueue extra views; portal projection clips with oblique near plane. Normal RB_DrawSurfs also executes depth prepass, SSGI, sun rays and flares. A reflected view must not use that shared path unchanged.
- tr_fbo.c existing MSAA render depth uses D24, with renderbuffer or multisample texture; same-size single-sample HDR/D24 snapshot is needed. Never sample the active attachment.
- Norway's exact name is in audited BSP inventory (226 candidates); runtime sort/deform and view gates still need diagnosis.
- Static campaign inventory: 32 maps, 11 with candidate water, 8 distinct materials. Not evidence of runtime coverage.

## Milestones
C01 audit complete for V3A scope; C02 explicit aliases and safe underwater sort + diagnostics, runtime pending; C03 authored affine scrolling implemented, runtime pending; C04 visible horizontal-plane inventory only; C05-C07 NOT IMPLEMENTED; C08 capture prior to first eligible transparent water (not guaranteed opaque-only); C09-C11 experimental screen-space distortion, approximate view-depth attenuation and shore fade; C12 not implemented; C13 one capture per eligible view, no planar budget yet; C14 static build/hash tests, game regression pending; C15 V3A prerelease only. Full V3 remains open.

## Acceptance
Forest/Dam compare Flow 0/1; Norway mode 3 and console log; transparent Forest/Xlabs compare Optics 0/1/2. No refraction on opaque Dam, underwater camera, partial viewport or portal. Save condump and screenshots. Compare FPS/frame time in same scene; verify shadows, volumetrics, flares, MSAA, portals and original mode 0. Do not promote until owner acceptance.
