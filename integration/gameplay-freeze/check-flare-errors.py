"""Exercise the actual flare completion queries and GL error classifier."""

from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(sys.argv[1]) / "SP/code/rend2"
gpu = (root / "tr_gpu_flare.inc").read_text()
batch = (root / "tr_gpu_flare_batch.inc").read_text()
backend = (root / "tr_backend.c").read_text()
cmds = (root / "tr_cmds.c").read_text()

classifier = gpu[gpu.index("static qboolean GF_CheckErrors("):gpu.index("static void GF_RestoreWithDepthUnit(")]
invalidate = batch[batch.index("void RB_GPUFlareInvalidateMarker("):batch.index("static void GF_BatchShutdown(")]
frame_check = batch[batch.index("static void GF_BatchCheckCompletedFrame("):batch.index("static void GF_BatchMode(")]
swap = backend[backend.index("const void\t*RB_SwapBuffers("):backend.index("const void *RB_CapShadowMap(")]
execute = backend.split("void RB_ExecuteRenderCommands( const void *data )", 1)[1]
assert swap.index("RB_GPUFlareMarkFrame();") < swap.index("GLimp_EndFrame();")
assert swap.index("GLimp_EndFrame();") < swap.index("RB_GPUFlareCheckFrame();") < swap.index("DwPerfRenderEnd();")
assert cmds.index("RB_GPUFlarePollMarker();") < cmds.index("cmd->commandId = RC_DRAW_BUFFER")
assert execute.index("RB_GPUFlareInvalidateMarker();") < execute.index("case RC_DRAW_SURFS:")

# The cached restore depends on these binding targets remaining private to Flares.
private_targets = re.compile(
    r"\b(?:GL_COPY_READ_BUFFER|GL_COPY_WRITE_BUFFER|GL_TRANSFORM_FEEDBACK_BUFFER|"
    r"GL_RASTERIZER_DISCARD|GL_TEXTURE_BUFFER)\b"
)
for source in root.iterdir():
    if source.suffix not in {".c", ".h", ".inc"} or source.name.startswith("tr_gpu_flare"):
        continue
    assert not private_targets.search(source.read_text(errors="replace")), source.name
assert "depthUnit = GL_TEXTURE0 + NUM_TEXTURE_BUNDLES;" in batch
assert "s_batchCacheValid = !depth && !tex2;" in batch

stubs = r"""
#include <assert.h>
#include <stddef.h>
#include <string.h>

typedef unsigned int GLenum, GLuint;
typedef int GLint, qboolean, dwPerfScope_t;
enum { qfalse, qtrue, GL_FALSE = 0, GL_TRUE = 1, GL_NO_ERROR = 0,
       GL_INVALID_ENUM = 0x500, GL_INVALID_OPERATION = 0x502, GL_OUT_OF_MEMORY = 0x505,
       GL_INVALID_FRAMEBUFFER_OPERATION = 0x506, GL_CONTEXT_LOST = 0x507,
       GL_TIMESTAMP = 0x8e28, GL_QUERY_COUNTER_BITS = 0x8864, GL_QUERY_RESULT_AVAILABLE = 0x8867 };
enum { DW_FLARE_PRIOR_ERROR, DW_PERF_FLARE_GL_ERROR_QUERY, DW_PERF_FLARE_GL_END_CHECK,
       DW_PERF_FLARE_TIMESTAMP_MARK, DW_PERF_FLARE_TIMESTAMP_POLL, DW_PERF_FLARE_TIMESTAMP_PENDING,
       DW_PERF_FLARE_TIMESTAMP_READY, DW_PERF_FLARE_TIMESTAMP_SKIPPED, PRINT_ALL };
typedef enum { GF_ERRORS_PRIOR, GF_ERRORS_CURRENT, GF_ERRORS_FRAME } gfErrorCheck_t;
typedef enum { GF_BATCH_STRICT, GF_BATCH_AFTER_SWAP, GF_BATCH_AFTER_TIMESTAMP } gfBatchCheck_t;
#define GF_MARKER_SLOTS 8
static unsigned int s_gfPriorErrors;
static qboolean s_gfRecheckBatch, s_batchMarkerBusy[GF_MARKER_SLOTS], s_batchMarkerUnsupported;
static gfBatchCheck_t s_batchPendingCheck;
static GLuint s_batchMarkers[GF_MARKER_SLOTS];
static int s_batchNextMarker, s_batchLatestMarker = -1;
static int read_count, failure_count, outstanding_scopes, prior_errors;
static int query_writes, query_reads;
static GLint available;
static unsigned int counts[PRINT_ALL];
static GLenum next_error;
static qboolean repeat;
static struct { int integer; const char *string; } ignore, test_mode, buffer;
#define r_ignoreGLErrors (&ignore)
#define s_gpuFlareFrameErrors (&test_mode)
#define r_drawBuffer (&buffer)
#define Q_stricmp strcmp
#define QGL_VERSION_ATLEAST(major,minor) 1

static qboolean SDL_GL_ExtensionSupported(const char *name) { (void)name; return qfalse; }
static void gen(GLint n, GLuint *ids)
{
    assert(n == GF_MARKER_SLOTS);
    for (int i = 0; i < n; i++) ids[i] = (unsigned int)i + 10;
}
static void destroy(GLint n, const GLuint *ids) { (void)n; (void)ids; }
static void get_bits(GLenum target, GLenum pname, GLint *out)
{
    assert(target == GL_TIMESTAMP && pname == GL_QUERY_COUNTER_BITS);
    *out = 64;
}
static void get_status(GLuint query, GLenum pname, GLint *out)
{
    assert(query >= 10 && query < 10 + GF_MARKER_SLOTS);
    assert(pname == GL_QUERY_RESULT_AVAILABLE);  /* Never fetch a result in this path. */
    *out = available;
    ++query_reads;
}
static void mark(GLuint query, GLenum target)
{
    assert(query >= 10 && query < 10 + GF_MARKER_SLOTS);
    assert(target == GL_TIMESTAMP);
    ++query_writes;
}
static void (*qglGenQueries)(GLint, GLuint *) = gen;
static void (*qglDeleteQueries)(GLint, const GLuint *) = destroy;
static void (*dw_GetQueryiv)(GLenum, GLenum, GLint *) = get_bits;
static void (*qglGetQueryObjectiv)(GLuint, GLenum, GLint *) = get_status;
static void (*dw_QueryCounter)(GLuint, GLenum) = mark;

static GLenum dw_GetError(void)
{
    GLenum error = next_error;
    ++read_count;
    if (!repeat) next_error = GL_NO_ERROR;
    return error;
}
static void print(int level, const char *format, ...) { (void)level; (void)format; }
static struct { void (*Printf)(int, const char *, ...); } ri = { print };
static void DwPerfFlareEvent(int stage, unsigned int count)
{
    assert(stage == DW_FLARE_PRIOR_ERROR && count == 1);
    ++prior_errors;
}
static void DwPerfCount(int kind) { ++counts[kind]; }
static dwPerfScope_t DwPerfBegin(int stage, qboolean on_gpu)
{
    assert(!on_gpu && stage >= DW_PERF_FLARE_GL_ERROR_QUERY && stage <= DW_PERF_FLARE_TIMESTAMP_POLL);
    ++outstanding_scopes;
    return stage;
}
static void DwPerfEnd(dwPerfScope_t stage)
{
    assert(stage >= DW_PERF_FLARE_GL_ERROR_QUERY && stage <= DW_PERF_FLARE_TIMESTAMP_POLL);
    --outstanding_scopes;
}
static void GF_BatchError(const char *reason) { assert(reason); ++failure_count; }
"""
cases = r"""
int main(void)
{
    RB_GPUFlareCheckFrame();
    assert(read_count == 0);

    next_error = GL_INVALID_ENUM;
    assert(GF_Errors(GF_ERRORS_PRIOR));
    assert(prior_errors == 1 && s_gfPriorErrors != 0);
    next_error = GL_INVALID_ENUM;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(s_batchPendingCheck == GF_BATCH_STRICT && !s_gfRecheckBatch && failure_count == 0);

    next_error = GL_INVALID_OPERATION;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(s_gfRecheckBatch && failure_count == 0);
    next_error = GL_INVALID_OPERATION;
    assert(!GF_Errors(GF_ERRORS_CURRENT));
    next_error = GL_OUT_OF_MEMORY;
    assert(!GF_Errors(GF_ERRORS_PRIOR));
    next_error = GL_CONTEXT_LOST;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(failure_count == 1 && s_batchPendingCheck == GF_BATCH_STRICT);

    read_count = 0;
    ignore.integer = 1;
    test_mode.integer = 3;
    buffer.string = "GL_BACK";
    assert(GF_BatchCheckMode() == GF_BATCH_STRICT);
    s_gfRecheckBatch = qfalse;
    qglGetQueryObjectiv = NULL;
    assert(GF_BatchCheckMode() == GF_BATCH_STRICT);
    s_batchMarkerUnsupported = qfalse;
    qglGetQueryObjectiv = get_status;
    assert(GF_BatchCheckMode() == GF_BATCH_AFTER_TIMESTAMP);
    test_mode.integer = 4;
    assert(GF_BatchCheckMode() == GF_BATCH_AFTER_TIMESTAMP);

    s_batchPendingCheck = GF_BATCH_AFTER_TIMESTAMP;
    RB_GPUFlareMarkFrame();
    RB_GPUFlareCheckFrame();
    assert(read_count == 0 && query_reads == 0 && query_writes == 1);
    RB_GPUFlarePollMarker();
    assert(read_count == 0 && query_reads == 1 && s_batchLatestMarker == -1);
    assert(counts[DW_PERF_FLARE_TIMESTAMP_PENDING] == 1);

    for (int i = 1; i < GF_MARKER_SLOTS; ++i)
        RB_GPUFlareMarkFrame();
    RB_GPUFlareMarkFrame();
    assert(counts[DW_PERF_FLARE_TIMESTAMP_SKIPPED] == 1 && query_writes == GF_MARKER_SLOTS);
    assert(s_batchLatestMarker == -1 && read_count == 0);

    available = GL_TRUE;
    RB_GPUFlareMarkFrame();
    assert(query_writes == GF_MARKER_SLOTS + 1);
    RB_GPUFlareInvalidateMarker(); /* an intervening GL batch makes the marker stale */
    RB_GPUFlarePollMarker();
    assert(read_count == 0 && counts[DW_PERF_FLARE_TIMESTAMP_READY] == 0);

    RB_GPUFlareMarkFrame();
    next_error = GL_NO_ERROR;
    RB_GPUFlarePollMarker();
    assert(counts[DW_PERF_FLARE_TIMESTAMP_READY] == 1 && read_count == 1);
    assert(s_batchPendingCheck == GF_BATCH_STRICT && s_batchLatestMarker == -1);
    assert(outstanding_scopes == 0);
    return 0;
}
"""

with TemporaryDirectory() as tmp:
    src = Path(tmp) / "flare_errors.c"
    exe = Path(tmp) / "flare_errors"
    src.write_text(stubs + classifier + invalidate + frame_check + cases)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", src, "-o", exe], check=True)
    subprocess.run([exe], check=True)
print("Flare error handling and timestamp readiness, ring pressure and stale markers verified.")
