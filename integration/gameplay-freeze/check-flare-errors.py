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
invalidate = batch[batch.index("void RB_GPUFlareInvalidateFence("):batch.index("static void GF_BatchShutdown(")]
frame_check = batch[batch.index("static void GF_BatchCheckCompletedFrame("):batch.index("static void GF_BatchMode(")]
cmds = (root / "tr_cmds.c").read_text()
swap = backend[backend.index("const void\t*RB_SwapBuffers("):backend.index("const void *RB_CapShadowMap(")]
assert swap.index("RB_GPUFlareFenceFrame();") < swap.index("GLimp_EndFrame();")
assert swap.index("GLimp_EndFrame();") < swap.index("RB_GPUFlareCheckFrame();") < swap.index("DwPerfRenderEnd();")
assert cmds.index("RB_GPUFlarePollFence();") < cmds.index("cmd->commandId = RC_DRAW_BUFFER")
execute = backend.split("void RB_ExecuteRenderCommands( const void *data )", 1)[1]
assert execute.index("RB_GPUFlareInvalidateFence();") < execute.index("case RC_DRAW_SURFS:")

stubs = r"""
#include <assert.h>
#include <stddef.h>
#include <string.h>
typedef unsigned int GLenum;
typedef unsigned int GLbitfield;
typedef unsigned long long GLuint64;
typedef int *GLsync;
typedef int qboolean, dwPerfScope_t;
enum { qfalse, qtrue, GL_NO_ERROR = 0, GL_INVALID_ENUM = 0x500,
       GL_INVALID_OPERATION = 0x502, GL_OUT_OF_MEMORY = 0x505,
       GL_INVALID_FRAMEBUFFER_OPERATION = 0x506, GL_CONTEXT_LOST = 0x507 };
enum { DW_FLARE_PRIOR_ERROR, DW_PERF_FLARE_GL_ERROR_QUERY, DW_PERF_FLARE_GL_END_CHECK,
       DW_PERF_FLARE_FENCE_MARK, DW_PERF_FLARE_FENCE_POLL, DW_PERF_FLARE_FENCE_PENDING,
       DW_PERF_FLARE_FENCE_READY, DW_PERF_FLARE_FENCE_FAILURE, PRINT_ALL };
enum { GL_SYNC_GPU_COMMANDS_COMPLETE = 0x9117, GL_ALREADY_SIGNALED = 0x911a,
       GL_TIMEOUT_EXPIRED, GL_CONDITION_SATISFIED, GL_WAIT_FAILED };
typedef enum { GF_BATCH_STRICT, GF_BATCH_AFTER_SWAP, GF_BATCH_AFTER_FENCE } gfBatchCheck_t;
static gfBatchCheck_t s_batchPendingCheck;
static GLsync s_batchFence;
static unsigned int counts[PRINT_ALL];
static int fence_handle, fence_creations, fence_deletions, fence_polls;
static GLenum fence_status;
static qboolean no_fence;
static struct { int integer; const char *string; } ignore, mode, buffer;
#define r_ignoreGLErrors (&ignore)
#define s_gpuFlareFrameErrors (&mode)
#define r_drawBuffer (&buffer)
#define Q_stricmp strcmp

static GLsync fence_create(GLenum condition, GLbitfield flags)
{
    assert(condition == GL_SYNC_GPU_COMMANDS_COMPLETE && flags == 0);
    ++fence_creations;
    return no_fence ? NULL : &fence_handle;
}
static GLenum fence_poll(GLsync fence, GLbitfield flags, GLuint64 timeout)
{
    assert(fence == &fence_handle && flags == 0 && timeout == 0);
    ++fence_polls;
    return fence_status;
}
static void fence_delete(GLsync fence)
{
    assert(fence == &fence_handle);
    ++fence_deletions;
}
static GLsync (*dw_FenceSync)(GLenum, GLbitfield) = fence_create;
static GLenum (*dw_ClientWaitSync)(GLsync, GLbitfield, GLuint64) = fence_poll;
static void (*dw_DeleteSync)(GLsync) = fence_delete;
static void DwPerfCount(int kind) { ++counts[kind]; }
typedef enum { GF_ERRORS_PRIOR, GF_ERRORS_CURRENT, GF_ERRORS_FRAME } gfErrorCheck_t;
static unsigned int s_gfPriorErrors;
static qboolean s_gfRecheckBatch;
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
    assert(!gpu && stage >= DW_PERF_FLARE_GL_ERROR_QUERY && stage <= DW_PERF_FLARE_FENCE_POLL);
    ++outstanding_scopes;
    return stage;
}
static void DwPerfEnd(dwPerfScope_t stage)
{
    assert(stage >= DW_PERF_FLARE_GL_ERROR_QUERY && stage <= DW_PERF_FLARE_FENCE_POLL);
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
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(s_batchPendingCheck == GF_BATCH_STRICT && !s_gfRecheckBatch && failure_count == 0);
    read_count = 0;
    RB_GPUFlareCheckFrame();
    assert(read_count == 0);

    next_error = GL_INVALID_OPERATION;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(s_gfRecheckBatch && failure_count == 0);
    next_error = GL_INVALID_OPERATION;
    assert(!GF_Errors(GF_ERRORS_CURRENT));
    next_error = GL_INVALID_OPERATION;
    assert(GF_Errors(GF_ERRORS_PRIOR));

    next_error = GL_OUT_OF_MEMORY;
    assert(!GF_Errors(GF_ERRORS_PRIOR));
    next_error = GL_CONTEXT_LOST;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(failure_count == 1 && s_batchPendingCheck == GF_BATCH_STRICT);

    next_error = GL_INVALID_ENUM;
    repeat = qtrue;
    read_count = 0;
    s_batchPendingCheck = GF_BATCH_AFTER_SWAP;
    RB_GPUFlareCheckFrame();
    assert(read_count == 16 && failure_count == 2 && outstanding_scopes == 0);

    repeat = qfalse;
    read_count = 0;
    ignore.integer = 1;
    mode.integer = 2;
    buffer.string = "GL_BACK";
    assert(GF_BatchCheckMode() == GF_BATCH_STRICT); /* recheck from unknown error */
    s_gfRecheckBatch = qfalse;
    assert(GF_BatchCheckMode() == GF_BATCH_AFTER_FENCE);
    dw_ClientWaitSync = NULL;
    assert(GF_BatchCheckMode() == GF_BATCH_STRICT);
    dw_ClientWaitSync = fence_poll;

    s_batchPendingCheck = GF_BATCH_AFTER_FENCE;
    RB_GPUFlareFenceFrame();
    assert(fence_creations == 1);
    fence_status = GL_TIMEOUT_EXPIRED;
    RB_GPUFlareCheckFrame();
    assert(read_count == 0 && fence_polls == 1 && fence_deletions == 0);
    assert(counts[DW_PERF_FLARE_FENCE_PENDING] == 1);

    RB_GPUFlareInvalidateFence(); /* newer commands invalidate an older checkpoint */
    assert(fence_deletions == 1 && s_batchPendingCheck == GF_BATCH_AFTER_FENCE);
    RB_GPUFlarePollFence();
    assert(fence_polls == 1 && read_count == 0);
    RB_GPUFlareFenceFrame();
    assert(fence_creations == 2);
    fence_status = GL_ALREADY_SIGNALED;
    next_error = GL_NO_ERROR;
    RB_GPUFlareCheckFrame();
    assert(counts[DW_PERF_FLARE_FENCE_READY] == 1 && read_count == 1 && fence_deletions == 2);
    assert(s_batchPendingCheck == GF_BATCH_STRICT && !s_batchFence);

    s_batchPendingCheck = GF_BATCH_AFTER_FENCE;
    RB_GPUFlareFenceFrame();
    fence_status = GL_WAIT_FAILED;
    RB_GPUFlarePollFence();
    assert(failure_count == 3 && read_count == 1 && !s_batchFence);
    no_fence = qtrue;
    s_batchPendingCheck = GF_BATCH_AFTER_FENCE;
    RB_GPUFlareFenceFrame();
    assert(failure_count == 4 && counts[DW_PERF_FLARE_FENCE_FAILURE] == 2);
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
print("Flare error handling and zero-timeout fence polling verified.")
