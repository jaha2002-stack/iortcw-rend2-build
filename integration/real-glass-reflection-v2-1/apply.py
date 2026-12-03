from pathlib import Path
r=Path('source/SP/code/rend2')
def edit(name,a,b):
    p=r/name; d=p.read_bytes(); a=a.encode(); b=b.encode()
    assert d.count(a)==1,(name,a,d.count(a))
    p.write_bytes(d.replace(a,b,1))
edit('tr_local.h','    FBO_t *dwGlassFbo;','    FBO_t *dwGlassFbo,*dwGlassMsaaFbo;')
edit('tr_local.h','extern cvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;','extern cvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;\nextern cvar_t *r_dwGlassQuality;')
edit('tr_init.c','cvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;','cvar_t *r_dwGlassEntityVisibility, *r_dwGlassStable;\ncvar_t *r_dwGlassQuality;')
edit('tr_init.c','    ri.Cvar_CheckRange(r_dwGlassStable,0,1,qtrue);','''    ri.Cvar_CheckRange(r_dwGlassStable,0,1,qtrue);
    r_dwGlassQuality=ri.Cvar_Get("r_dwGlassQuality","1",CVAR_ARCHIVE|CVAR_LATCH);
    ri.Cvar_CheckRange(r_dwGlassQuality,0,3,qtrue);''')
edit('tr_image.c','''        /* Independent half-resolution glass capture; no water aliasing. */
        if (r_dwGlassReflection->integer) {
            int gw=MAX(1,width/2),gh=MAX(1,height/2);''','''        /* V2.1 glass only: 0=legacy half, 1=75%, 2/3=native.
           Keep the original projection and separate water targets. */
        if (r_dwGlassReflection->integer) {
            int quality=r_dwGlassQuality->integer;
            int gw=MAX(1,quality==0?width/2:quality==1?width*3/4:width);
            int gh=MAX(1,quality==0?height/2:quality==1?height*3/4:height);''')
edit('tr_fbo.c','''        if (R_CheckFBO(f)) tr.dwGlassFbo=f;
        ri.Printf(PRINT_ALL,"DW Glass V1 FBO=%d size=%dx%d\\n",!!tr.dwGlassFbo,f->width,f->height);''','''        if (R_CheckFBO(f)) tr.dwGlassFbo=f;
        /* Dedicated same-size two-sample capture, resolved into original
           sampleable textures. Never modify main or water MSAA resources. */
        tr.dwGlassMsaaFbo=NULL;
        if (tr.dwGlassFbo && (r_dwGlassQuality->integer==1 || r_dwGlassQuality->integer==2) &&
            multisample>=2 && glRefConfig.framebufferBlit && tr.numFBOs<MAX_FBOS) {
            FBO_t *aa=FBO_Create("_dwGlassMSAA",f->width,f->height);
            FBO_CreateBuffer(aa,hdrFormat,0,2);
            FBO_CreateBuffer(aa,GL_DEPTH_COMPONENT24,0,2);
            if(R_CheckFBO(aa)) tr.dwGlassMsaaFbo=aa;
        }
        {
            GLint samples=0;
            if(tr.dwGlassMsaaFbo) {
                FBO_t *previous=glState.currentFBO;
                FBO_Bind(tr.dwGlassMsaaFbo);
                qglGetIntegerv(GL_SAMPLES,&samples);
                FBO_Bind(previous);
                if(samples<2) tr.dwGlassMsaaFbo=NULL;
            }
            ri.Printf(PRINT_ALL,"DW Glass V2.1 FBO=%d quality=%d size=%dx%d samples=%d\\n",
                !!tr.dwGlassFbo,r_dwGlassQuality->integer,f->width,f->height,tr.dwGlassMsaaFbo?samples:1);
        }''')
edit('tr_backend.c','''    FBO_Bind(tr.dwGlassFbo);
    backEnd.projection2D=qfalse;''','''    FBO_Bind(tr.dwGlassMsaaFbo?tr.dwGlassMsaaFbo:tr.dwGlassFbo);
    backEnd.projection2D=qfalse;''')
edit('tr_backend.c','''    RB_RenderDrawSurfList(cmd->drawSurfs,cmd->numDrawSurfs);
    FBO_Bind(previous);qglColorMask(!backEnd.colorMask[0],!backEnd.colorMask[1],!backEnd.colorMask[2],!backEnd.colorMask[3]);''','''    RB_RenderDrawSurfList(cmd->drawSurfs,cmd->numDrawSurfs);
    if(tr.dwGlassMsaaFbo)
        FBO_FastBlit(tr.dwGlassMsaaFbo,NULL,tr.dwGlassFbo,NULL,
            GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT,GL_NEAREST);
    FBO_Bind(previous);qglColorMask(!backEnd.colorMask[0],!backEnd.colorMask[1],!backEnd.colorMask[2],!backEnd.colorMask[3]);''')
print('PASS V2.1 glass-only quality and isolated MSAA resolve; no shader or entity selection changes')
