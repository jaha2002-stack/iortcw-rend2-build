/* Only after collapse and authored normal resolution. No global image mutation. */
static float DW_R01Material(const char *path)
{
    static const char *const skip[] = {"glass","water","slime","lava","sky","fog","fire","flame","light","glow","beam","decal","mirror","portal","grate","fence","tree","leaf","grass","plant","banner","flag","cloth","screen","window","effect","fx/","anim","flare","smoke","sprite","spark","alpha","liquid",NULL};
    char name[MAX_QPATH];
    int i;
    Q_strncpyz(name,path,sizeof(name));
    Q_strlwr(name);
    if (strncmp(name,"textures/",9)) return 0;
    for (i=0;skip[i];++i) if (strstr(name,skip[i])) return 0;
    if (strstr(name,"metal") || strstr(name,"steel") || strstr(name,"iron")) return .065f;
    if (strstr(name,"wood") || strstr(name,"plank") || strstr(name,"timber")) return .14f;
    if (strstr(name,"brick") || strstr(name,"rock") || strstr(name,"stone") || strstr(name,"cobble")) return .22f;
    if (strstr(name,"concrete") || strstr(name,"wall") || strstr(name,"floor") || strstr(name,"ground") || strstr(name,"tile") || strstr(name,"plaster")) return .11f;
    return 0;
}

static void DW_R01Stage(int count, shaderStage_t *s)
{
    textureBundle_t *b=&s->bundle[0];
    image_t *im=b->image[0];
    float cap;
    if (!r_dwSurfaceRelief->integer || !r_normalMapping->integer || count!=1 || !s->active ||
        shader.lightmapIndex<0 || shader.sort!=SS_OPAQUE || shader.isSky || shader.isPortal ||
        shader.polygonOffset || shader.numDeforms || shader.cullType==CT_TWO_SIDED ||
        (shader.contentFlags & (CONTENTS_TRANSLUCENT|CONTENTS_WATER|CONTENTS_FOG|CONTENTS_LAVA|CONTENTS_SLIME)) ||
        s->glslShaderGroup!=tr.lightallShader || (s->glslShaderIndex & LIGHTDEF_LIGHTTYPE_MASK)!=LIGHTDEF_USE_LIGHTMAP ||
        (s->glslShaderIndex & LIGHTDEF_USE_PARALLAXMAP) || s->bundle[TB_NORMALMAP].image[0] ||
        (s->stateBits & (GLS_ATEST_BITS|GLS_SRCBLEND_BITS|GLS_DSTBLEND_BITS|GLS_DEPTHTEST_DISABLE|GLS_DEPTHFUNC_EQUAL)) ||
        !(s->stateBits & GLS_DEPTHMASK_TRUE) || b->tcGen!=TCGEN_TEXTURE || b->numTexMods || b->isVideoMap ||
        b->numImageAnimations || !im || im->uploadWidth<32 || im->uploadHeight<32 || !(im->flags & IMGFLAG_MIPMAP) ||
        (im->flags & (IMGFLAG_CLAMPTOEDGE|IMGFLAG_CUBEMAP))) return;
    cap=DW_R01Material(im->imgName);
    if (cap>0 && DW_R01Material(shader.name)>0) {
        /* Negative unused z tags fallback; xy are texel size, never authored scale. */
        VectorSet4(s->normalScale,1.0f/im->uploadWidth,1.0f/im->uploadHeight,-cap,0.0f);
    }
}
