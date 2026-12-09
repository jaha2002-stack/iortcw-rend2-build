"""Exercise the actual Sun Rays visibility decision and check its composite scope."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

post = (Path(sys.argv[1]) / "SP/code/rend2/tr_postprocess.c").read_text()
start = post.index("static qboolean RB_UpdateSunFlareVis(GLuint *pendingQuery)")
end = post.index("void RB_SunRays(", start)
sun_rays = post[end:post.index("static void RB_BlurAxis", end)]
begin = sun_rays.index("qglBeginConditionalRender(pendingQuery, GL_QUERY_WAIT);")
composite = sun_rays.rindex("FBO_Blit(tr.quarterFbo[0]")
close = sun_rays.index("qglEndConditionalRender();")
assert begin < composite < close
assert "return" not in sun_rays[begin:close]
assert sun_rays.count("qglBeginConditionalRender(") == 1
assert sun_rays.count("qglEndConditionalRender(") == 1

stubs = r"""
#include <assert.h>
#include <stddef.h>

typedef unsigned int GLuint;
typedef int GLint, qboolean, dwPerfScope_t;
enum { qfalse, qtrue, GL_FALSE = 0, GL_QUERY_RESULT_AVAILABLE = 0x8867,
       GL_QUERY_RESULT = 0x8866 };
enum { DW_PERF_SUN_QUERY, DW_PERF_SUN_QUERY_POLL, DW_PERF_SUN_QUERY_PENDING };

static struct { int occlusionQuery; } glRefConfig;
static struct {
    int sunFlareQueryIndex, sunFlareQueryActive[2];
    GLuint sunFlareQuery[2];
} tr = {0, {1, 1}, {19, 31}};
static struct { int integer; } setting, *r_dwSunRaysGpuQuery = &setting;
static int polls, reads, deferred, available;
static unsigned int samples;

static void poll(GLuint id, int pname, GLint *ready)
{
    assert(id == 31 && pname == GL_QUERY_RESULT_AVAILABLE);
    ++polls;
    *ready = available;
}

static void read_result(GLuint id, int pname, GLuint *count)
{
    assert(id == 31 && pname == GL_QUERY_RESULT);
    ++reads;
    *count = samples;
}

static void (*qglGetQueryObjectiv)(GLuint, int, GLint *) = poll;
static void (*qglGetQueryObjectuiv)(GLuint, int, GLuint *) = read_result;
static void noop(void) {}
static void (*qglBeginConditionalRender)(void) = noop;
static void (*qglEndConditionalRender)(void) = noop;

static dwPerfScope_t DwPerfBegin(int stage, qboolean gpu)
{
    assert(!gpu && (stage == DW_PERF_SUN_QUERY || stage == DW_PERF_SUN_QUERY_POLL));
    return stage;
}
static void DwPerfEnd(dwPerfScope_t scope)
{
    assert(scope == DW_PERF_SUN_QUERY || scope == DW_PERF_SUN_QUERY_POLL);
}
static void DwPerfCount(int kind)
{
    assert(kind == DW_PERF_SUN_QUERY_PENDING);
    ++deferred;
}
"""

cases = r"""
static void expect(int visible, unsigned int query, int p, int r, int d, int index)
{
    GLuint pendingQuery = 100;
    tr.sunFlareQueryIndex = 0;
    polls = reads = deferred = 0;
    assert(RB_UpdateSunFlareVis(&pendingQuery) == visible);
    assert(pendingQuery == query && polls == p && reads == r && deferred == d);
    assert(tr.sunFlareQueryIndex == index);
}

int main(void)
{
    expect(1, 0, 0, 0, 0, 0);   /* Occlusion queries unavailable. */
    glRefConfig.occlusionQuery = 1;
    tr.sunFlareQueryActive[1] = 0;
    expect(1, 0, 0, 0, 0, 1);   /* No query was issued for this slot. */
    tr.sunFlareQueryActive[1] = 1;

    samples = 0;
    expect(0, 0, 0, 1, 0, 1);   /* Control retains the legacy read. */
    samples = 27;
    expect(1, 0, 0, 1, 0, 1);

    setting.integer = 1;
    expect(1, 31, 1, 0, 1, 1);  /* Pending: preserve query ID and skip the read. */
    available = 1;
    expect(1, 0, 1, 1, 0, 1);   /* Ready and visible. */
    samples = 0;
    expect(0, 0, 1, 1, 0, 1);   /* Ready and hidden. */
    qglEndConditionalRender = NULL;
    expect(0, 0, 0, 1, 0, 1);   /* Conditional rendering unavailable. */
    qglEndConditionalRender = noop;
    qglGetQueryObjectiv = NULL;
    expect(0, 0, 0, 1, 0, 1);   /* Availability entry point unavailable. */
    return 0;
}
"""

with TemporaryDirectory() as tmp:
    src = Path(tmp) / "visibility.c"
    exe = Path(tmp) / "visibility"
    src.write_text(stubs + post[start:end] + cases)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", src, "-o", exe], check=True)
    subprocess.run([exe], check=True)
print("Sun Rays legacy, ready, pending and fallback paths checked.")
