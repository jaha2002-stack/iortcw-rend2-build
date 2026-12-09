"""Run the actual error classifier and frame-end polling code against GL error sequences."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(sys.argv[1]) / "SP/code/rend2"
gpu = (root / "tr_gpu_flare.inc").read_text()
batch = (root / "tr_gpu_flare_batch.inc").read_text()
backend = (root / "tr_backend.c").read_text()

classifier = gpu[gpu.index("static qboolean GF_CheckErrors("):gpu.index("static void GF_Restore(")]
frame_check = batch[batch.index("void RB_GPUFlareCheckFrame("):batch.index("static void GF_BatchMode(")]
swap = backend[backend.index("const void\t*RB_SwapBuffers("):backend.index("const void *RB_CapShadowMap(")]
assert swap.index("GLimp_EndFrame();") < swap.index("RB_GPUFlareCheckFrame();") < swap.index("DwPerfRenderEnd();")

stubs = r"""
#include <assert.h>
typedef unsigned int GLenum;
typedef int qboolean, dwPerfScope_t;
enum { qfalse, qtrue, GL_NO_ERROR = 0, GL_INVALID_ENUM = 0x500,
       GL_INVALID_OPERATION = 0x502, GL_OUT_OF_MEMORY = 0x505,
       GL_INVALID_FRAMEBUFFER_OPERATION = 0x506, GL_CONTEXT_LOST = 0x507 };
enum { DW_FLARE_PRIOR_ERROR, DW_PERF_FLARE_GL_ERROR_QUERY, DW_PERF_FLARE_GL_END_CHECK, PRINT_ALL };
typedef enum { GF_ERRORS_PRIOR, GF_ERRORS_CURRENT, GF_ERRORS_FRAME } gfErrorCheck_t;
static unsigned int s_gfPriorErrors;
static qboolean s_gfRecheckBatch, s_batchFrameCheckPending;
static int read_count, failure_count, outstanding_scopes, prior_errors;
static GLenum next_error;
static qboolean repeat;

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
static dwPerfScope_t DwPerfBegin(int stage, qboolean gpu)
{
    assert(!gpu && (stage == DW_PERF_FLARE_GL_ERROR_QUERY || stage == DW_PERF_FLARE_GL_END_CHECK));
    ++outstanding_scopes;
    return stage;
}
static void DwPerfEnd(dwPerfScope_t stage)
{
    assert(stage == DW_PERF_FLARE_GL_ERROR_QUERY || stage == DW_PERF_FLARE_GL_END_CHECK);
    --outstanding_scopes;
}
static void GF_BatchError(const char *reason)
{
    assert(reason);
    ++failure_count;
}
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
    s_batchFrameCheckPending = qtrue;
    RB_GPUFlareCheckFrame();
    assert(!s_batchFrameCheckPending && !s_gfRecheckBatch && failure_count == 0);
    read_count = 0;
    RB_GPUFlareCheckFrame();
    assert(read_count == 0);

    next_error = GL_INVALID_OPERATION;
    s_batchFrameCheckPending = qtrue;
    RB_GPUFlareCheckFrame();
    assert(s_gfRecheckBatch && failure_count == 0);
    next_error = GL_INVALID_OPERATION;
    assert(!GF_Errors(GF_ERRORS_CURRENT));
    next_error = GL_INVALID_OPERATION;
    assert(GF_Errors(GF_ERRORS_PRIOR));

    next_error = GL_OUT_OF_MEMORY;
    assert(!GF_Errors(GF_ERRORS_PRIOR));
    next_error = GL_CONTEXT_LOST;
    s_batchFrameCheckPending = qtrue;
    RB_GPUFlareCheckFrame();
    assert(failure_count == 1 && !s_batchFrameCheckPending);

    next_error = GL_INVALID_ENUM;
    repeat = qtrue;
    read_count = 0;
    s_batchFrameCheckPending = qtrue;
    RB_GPUFlareCheckFrame();
    assert(read_count == 16 && failure_count == 2 && outstanding_scopes == 0);
    return 0;
}
"""

with TemporaryDirectory() as tmp:
    src = Path(tmp) / "flare_errors.c"
    exe = Path(tmp) / "flare_errors"
    src.write_text(stubs + classifier + frame_check + cases)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", src, "-o", exe], check=True)
    subprocess.run([exe], check=True)
print("Flare frame check, known and unknown GL errors, fallback and strict checks verified.")
