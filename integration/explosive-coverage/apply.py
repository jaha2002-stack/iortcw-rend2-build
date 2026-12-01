"""Apply narrow event-only coverage to the exact Run 46607367037 source.
Retail BSP identity: map, target, origin, and activating brush model/relay.
No new renderer paths, events, save fields, or gameplay changes.
"""
from pathlib import Path
import subprocess
ROOT = Path("source")
ROWS = """baseout t456 1814 2044 366 *30 R
baseout t446 -2422 2292 174 *44 R
baseout t458 1814 2016 366 *29 R
baseout t459 1482 1936 366 *28 R
castle t686 0 698 462 *93 R
castle t685 12 646 462 *94 R
castle t713 4 778 462 *95 R
dam t692 -1226 1478 2542 *126 R
dam t648 -1145 1254 2542 *102 R
dam t338 -1147 1310 2542 *101 R
dam t339 -1145 1350 2542 *103 R
dark t563 3294 -2274 70 *69 R
escape1 t304 334 -99 494 *201 R
escape1 t303 -992 580 -340 *198 R
escape1 t309 278 -97 494 *200 R
escape1 t310 238 -99 494 *202 R
escape1 t311 -988 532 -340 *197 R
escape2 t202 -874 -18 -82 *48 R
escape2 t200 -870 34 -86 *11 R
escape2 t199 -870 -66 -82 *10 R
norway t304 1422 -169 550 *63 R
norway t309 1346 -171 550 *62 R
norway t310 1306 -169 550 *64 R
norway t337 -3225 -3178 534 *66 R
norway t338 -3227 -3122 534 *65 R
norway t339 -3225 -3082 534 *67 R
tram t19 2736 276 946 *21 R
tram t18 3046 -32 717 *24 G
tram t20 3492 1492 1296 *22 R
baseout t492 638 2818 146 t497 S
baseout t528 -2048 -576 44 t128 B
baseout t115 98 2352 546 radarsmoke1 S
dam vent_explode -330 1718 2694 nowexplodevent S
dam t741 -2178 -2450 1158 explode_tank2 D
dam t636 -1634 -2410 1078 t641 D
dark t847 -1738 126 1102 chiminey_break_explosion R
dark t848 1262 -1586 838 house_light_explosion R
end t609 298 450 88 hurtdark2 S
end t610 576 738 88 hurtdark1 S
end t611 860 448 88 hurtdark3 S
sfm t135 -526 470 -114 deadtank D
sfm t103 1410 -1056 -44 tankfire1 S
sfm t101 -558 1378 -106 blowdoor D
sfm t123 -544 798 -120 tankfire2 S
swf t70 2504 -416 526 t69 D"""
MARKERS = {"G": "0x44574547", "R": "0x44574552", "S": "0x44574553", "D": "0x44574544", "B": "0x44574542"}
rows = [r.split() for r in ROWS.splitlines()]
assert len(rows) == 45
assert sum(r[5].startswith("*") for r in rows) == 29
assert len({tuple(r[:5]) for r in rows}) == len(rows)
table = "\n".join(
    '    {"%s", "%s", {%s, %s, %s}, "%s", %s},' %
    (*r[:6], MARKERS[r[6]]) for r in rows
)
helper = """/* DW_EXPLOSIVE_COVERAGE_V1: exact audited event identity. */
typedef struct {
    const char *map, *target;
    float origin[3];
    const char *source;
    int marker;
} dwExplosiveEffect_t;
static const dwExplosiveEffect_t dwExplosiveEffects[] = {
""" + table + """
};
/* Only original EXPLODE without FIRE. Unknown/custom content is unchanged.
 * One selected primary event per audited multi-point scripted chain.
 * Direct physical sources must be non-damaging; relay identity is explicit. */
static int DW_ExplosiveEffectMarker(const char *map, const char *target,
                                  const float *origin, int flags,
                                  const char *sourceClass, const char *sourceModel,
                                  const char *sourceTarget, int sourceDamage) {
    unsigned int i;
    if (!(flags & 2) || (flags & 1) || !map || !target || !sourceClass)
        return 0;
    for (i=0; i<sizeof(dwExplosiveEffects)/sizeof(dwExplosiveEffects[0]); ++i) {
        const dwExplosiveEffect_t *r = &dwExplosiveEffects[i];
        if (Q_stricmp(map,r->map) || Q_stricmp(target,r->target) ||
            origin[0]!=r->origin[0] || origin[1]!=r->origin[1] || origin[2]!=r->origin[2])
            continue;
        if (r->source[0]=='*') {
            if (sourceDamage || Q_stricmp(sourceClass,"func_explosive") ||
                !sourceModel || Q_stricmp(sourceModel,r->source)) return 0;
        } else {
            if (Q_stricmp(sourceClass,"target_relay") ||
                !sourceTarget || Q_stricmp(sourceTarget,r->source)) return 0;
        }
        return r->marker;
    }
    return 0;
}
"""
def replace_once(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old,new)
game = ROOT/"SP/code/game/g_mover.c"
cg = ROOT/"SP/code/cgame/cg_event.c"
g = game.read_bytes()
c = cg.read_bytes()
for marker in MARKERS.values():
    assert marker.encode() not in g and marker.encode() not in c
anchor = b"void use_target_effect( gentity_t *self, gentity_t *other, gentity_t *activator ) {"
g = replace_once(g, anchor, helper.encode()+b"\n"+anchor)
anchor = b"\ttent->s.eventParm       = self->spawnflags;"
g = replace_once(g, anchor, anchor+b"""
    if (other && self->targetname && (self->spawnflags & 2) && !(self->spawnflags & 1)) {
        char dwMapName[MAX_QPATH];
        int dwMarker;
        trap_Cvar_VariableStringBuffer("mapname",dwMapName,sizeof(dwMapName));
        dwMarker = DW_ExplosiveEffectMarker(dwMapName,self->targetname,
            self->r.currentOrigin,self->spawnflags,other->classname,other->model,
            other->targetname,other->damage);
        if (dwMarker) tent->s.time2 = dwMarker;
    }
""")
anchor = b"\t// Runtime-accepted Matrix Mode 2: authored target_effect FIRE receives the same short shadow-capable blast treatment."
c = replace_once(c,anchor,b"""    // DW_EXPLOSIVE_COVERAGE_V1: augment the original event without replacing
    // its sound, particles, marks or damage. Legacy light-only markers above are untouched.
    if ((cent->currentState.eventParm & 2) && !(cent->currentState.eventParm & 1)) {
        switch (cent->currentState.time2) {
        case 0x44574547:
            CG_SpawnDarkWolfPropBlastDlight(origin,DARKWOLF_PROP_BLAST_PROFILE_GAS);
            break;
        case 0x44574552:
            CG_SpawnDarkWolfPropBlastDlight(origin,DARKWOLF_PROP_BLAST_PROFILE_RADIO);
            break;
        case 0x44574553:
            CG_SpawnDarkWolfPropBlastDlight(origin,DARKWOLF_PROP_BLAST_PROFILE_SCRIPT_FIRE);
            break;
        case 0x44574542: { /* Baseout t528 only: one shared flash for paired t527/t528. */
            vec3_t blastOrigin;
            VectorCopy(origin, blastOrigin);
            blastOrigin[0] -= 64.0f;
            blastOrigin[2] += 64.0f;
            CG_SpawnDarkWolfPropBlastDlight(blastOrigin,DARKWOLF_PROP_BLAST_PROFILE_DAMAGE);
            break;
        }
        case 0x44574544:
            CG_SpawnDarkWolfPropBlastDlight(origin,DARKWOLF_PROP_BLAST_PROFILE_DAMAGE);
            break;
        }
    }
\n"""+anchor)
game.write_bytes(g)
cg.write_bytes(c)
# Exercise the actual compiled policy, not a parallel Python implementation.
test = """#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#define Q_stricmp strcasecmp
""" + helper + """
int main(void) {
    unsigned int i;
    for(i=0;i<sizeof(dwExplosiveEffects)/sizeof(dwExplosiveEffects[0]);++i) {
        const dwExplosiveEffect_t *r=&dwExplosiveEffects[i];
        int physical=r->source[0]=='*';
        const char *cls=physical?"func_explosive":"target_relay";
        const char *model=physical?r->source:NULL;
        const char *target=physical?NULL:r->source;
        float wrong[3]={r->origin[0]+1,r->origin[1],r->origin[2]};
        assert(DW_ExplosiveEffectMarker(r->map,r->target,r->origin,2,cls,model,target,0)==r->marker);
        assert(DW_ExplosiveEffectMarker(r->map,r->target,r->origin,6,cls,model,target,0)==r->marker);
        assert(!DW_ExplosiveEffectMarker(r->map,r->target,r->origin,3,cls,model,target,0));
        assert(!DW_ExplosiveEffectMarker(r->map,r->target,r->origin,8,cls,model,target,0));
        assert(!DW_ExplosiveEffectMarker("custom",r->target,r->origin,2,cls,model,target,0));
        assert(!DW_ExplosiveEffectMarker(r->map,r->target,wrong,2,cls,model,target,0));
        assert(!DW_ExplosiveEffectMarker(r->map,r->target,r->origin,2,"props_flamebarrel",model,target,0));
        assert(!DW_ExplosiveEffectMarker(r->map,r->target,r->origin,2,cls,"*999","wrong",0));
        if(physical) assert(!DW_ExplosiveEffectMarker(r->map,r->target,r->origin,2,cls,model,target,20));
    }
    { const float crypt[3]={-800,-384,102}, baseout[3]={-2048,-576,44}, sibling[3]={-2176,-576,44};
      assert(!DW_ExplosiveEffectMarker("crypt1","t456",crypt,2,"target_relay",NULL,"z16effect",0));
      assert(DW_ExplosiveEffectMarker("baseout","t528",baseout,2,"target_relay",NULL,"t128",0)==0x44574542);
      assert(!DW_ExplosiveEffectMarker("baseout","t527",sibling,2,"target_relay",NULL,"t128",0));
    }
    puts("PASS: 45 positive identities; wrong map/origin/source, FIRE, rubble, damaging props and barrels excluded");
    return 0;
}
"""
Path("test-explosive-coverage.c").write_text(test)
subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror","-O2","test-explosive-coverage.c","-o","test-explosive-coverage"],check=True)
subprocess.run(["./test-explosive-coverage"],check=True)

# Verify the exact V1.1 delta against the owner-tested V1 archive, not just the
# production baseline. Every other accepted source byte must remain unchanged.
accepted=Path("accepted-source")
assert accepted.is_dir()
ag=(accepted/"SP/code/game/g_mover.c").read_bytes()
ac=(accepted/"SP/code/cgame/cg_event.c").read_bytes()
ag=replace_once(ag,b'    {"crypt1", "t456", {-800, -384, 102}, "z16effect", 0x44574553},\n',b'')
ag=replace_once(ag,b'    {"baseout", "t528", {-2048, -576, 44}, "t128", 0x44574553},',b'    {"baseout", "t528", {-2048, -576, 44}, "t128", 0x44574542},')
ac=replace_once(ac,b'        case 0x44574544:\n',b"""        case 0x44574542: { /* Baseout t528 only: one shared flash for paired t527/t528. */
            vec3_t blastOrigin;
            VectorCopy(origin, blastOrigin);
            blastOrigin[0] -= 64.0f;
            blastOrigin[2] += 64.0f;
            CG_SpawnDarkWolfPropBlastDlight(blastOrigin,DARKWOLF_PROP_BLAST_PROFILE_DAMAGE);
            break;
        }
        case 0x44574544:
""")
assert game.read_bytes()==ag
assert cg.read_bytes()==ac
prior={p.relative_to(accepted).as_posix():p.read_bytes() for p in (accepted/"SP").rglob("*") if p.is_file()}
current={p.relative_to(ROOT).as_posix():p.read_bytes() for p in (ROOT/"SP").rglob("*") if p.is_file()}
assert prior.keys()==current.keys()
assert {n for n in prior if prior[n]!=current[n]}=={"SP/code/game/g_mover.c","SP/code/cgame/cg_event.c"}
print("PASS: exact accepted V1 source delta is limited to Crypt1 row removal and Baseout row/one client branch.")
