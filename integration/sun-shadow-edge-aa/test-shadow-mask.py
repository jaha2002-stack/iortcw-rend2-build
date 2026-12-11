"""Exercise the real sunlight mask with the two depth comparison samplers on Mesa."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

source = Path(sys.argv[1]) / 'SP/code/rend2/glsl/shadowmask_fp.glsl'
map_size, width, height = 24, 192, 192
display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
major, minor, count = EGL.EGLint(), EGL.EGLint(), EGL.EGLint()
attrs = (EGL.EGLint * 9)(EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
                         EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT,
                         EGL.EGL_RED_SIZE, 8, EGL.EGL_BLUE_SIZE, 8, EGL.EGL_NONE)
configs = (EGL.EGLConfig * 1)()
assert EGL.eglInitialize(display, major, minor)
assert EGL.eglBindAPI(EGL.EGL_OPENGL_API)
assert EGL.eglChooseConfig(display, attrs, configs, 1, count) and count.value
size = (EGL.EGLint * 5)(EGL.EGL_WIDTH, width, EGL.EGL_HEIGHT, height, EGL.EGL_NONE)
surface = EGL.eglCreatePbufferSurface(display, configs[0], size)
context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
assert EGL.eglMakeCurrent(display, surface, surface, context)
GL.glDisable(GL.GL_DITHER)
GL.glViewport(0, 0, width, height)

vertex = """#version 150
in vec2 attr_Position;
out vec2 var_DepthTex;
out vec3 var_ViewDir;
void main()
{
    gl_Position = vec4(attr_Position, 0.0, 1.0);
    var_DepthTex = attr_Position * 0.5 + vec2(0.5);
    var_ViewDir = vec3(attr_Position * 2.0, 0.0);
}
"""
header = '#version 150\n#define varying in\nout vec4 out_Color;\n#define gl_FragColor out_Color\n'
header += '#define texture2D texture\n#define shadow2D texture\n'
header += f'#define r_shadowMapSize {map_size}.0\n'
fragment = source.read_text()
pos = np.array([[-1,-1], [1,-1], [-1,1], [1,1]], dtype='f4')
identity = np.eye(4, dtype='f4')

y, x = np.mgrid[:map_size,:map_size] + 0.5
caster = np.where(y < 10 + (x - 12) * 0.43, 0.25, 0.75).astype('f4')
receiver = np.full((height, width), 0.60, dtype='f4')
def depth_texture(unit, values, compare=False):
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    GL.glBindTexture(GL.GL_TEXTURE_2D, GL.glGenTextures(1))
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
    if compare:
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_MODE, GL.GL_COMPARE_REF_TO_TEXTURE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_FUNC, GL.GL_LEQUAL)
    rows, cols = values.shape
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_DEPTH_COMPONENT24,
                    cols, rows, 0, GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT, values)

depth_texture(0, receiver)
for unit in range(1, 5):
    depth_texture(unit, caster, compare=True)
sampler = GL.glGenSamplers(1)
for param, value in {
    GL.GL_TEXTURE_MIN_FILTER: GL.GL_LINEAR, GL.GL_TEXTURE_MAG_FILTER: GL.GL_LINEAR,
    GL.GL_TEXTURE_WRAP_S: GL.GL_CLAMP_TO_EDGE, GL.GL_TEXTURE_WRAP_T: GL.GL_CLAMP_TO_EDGE,
    GL.GL_TEXTURE_COMPARE_MODE: GL.GL_COMPARE_REF_TO_TEXTURE, GL.GL_TEXTURE_COMPARE_FUNC: GL.GL_LEQUAL,
}.items():
    GL.glSamplerParameteri(sampler, param, value)


def draw(program, phase, linear, matrices, units):
    matrix = identity.copy()
    matrix[3, 0] = 2 * phase / map_size
    for uniform in matrices:
        GL.glUniformMatrix4fv(uniform, 1, False, matrix)
    if linear:
        for unit in units:
            GL.glBindSampler(unit, sampler)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    if linear:
        for unit in units:
            GL.glBindSampler(unit, 0)
    rgba = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    return np.frombuffer(rgba, dtype='u1').reshape(height, width, 4)[..., 0]


for quality in (0, 1, 4):
    for cascades in (False, True):
        defines = ''
        if quality >= 1:
            defines += '#define USE_SHADOW_FILTER\n'
        if quality >= 2:
            defines += '#define USE_SHADOW_FILTER2\n'
        if cascades:
            defines += '#define USE_SHADOW_CASCADE\n'
        program = compileProgram(
            compileShader(vertex, GL.GL_VERTEX_SHADER),
            compileShader(header + defines + fragment, GL.GL_FRAGMENT_SHADER), validate=False)
        GL.glUseProgram(program)
        index = GL.glGetAttribLocation(program, 'attr_Position')
        GL.glEnableVertexAttribArray(index)
        GL.glVertexAttribPointer(index, 2, GL.GL_FLOAT, False, 0, pos)
        origin = GL.glGetUniformLocation(program, 'u_ViewOrigin')
        view = GL.glGetUniformLocation(program, 'u_ViewInfo')
        GL.glUniform3f(origin, 0, 0, 0)
        GL.glUniform4f(view, 1, 1, 0, 0)
        GL.glUniform1i(GL.glGetUniformLocation(program, 'u_ScreenDepthMap'), 0)
        units = range(1, 5 if cascades else 2)
        matrices = []
        for u in units:
            suffix = '' if u == 1 else str(u)
            GL.glUniform1i(GL.glGetUniformLocation(program, 'u_ShadowMap' + suffix), u)
            matrices.append(GL.glGetUniformLocation(program, 'u_ShadowMvp' + suffix))

        off = [draw(program, phase, False, matrices, units) for phase in (0.0, 0.13, 0.26)]
        on = [draw(program, phase, True, matrices, units) for phase in (0.0, 0.13, 0.26)]
        assert np.array_equal(draw(program, 0.0, False, matrices, units), off[0])
        assert np.all(on[0][16, 20:-20] == 0) and np.all(on[0][-16, 20:-20] == 255)
        region = np.s_[..., 24:-24, 24:-24]
        peak_off = np.max(np.abs(np.diff(np.asarray(off, dtype='i2')[region], axis=0)))
        peak_on = np.max(np.abs(np.diff(np.asarray(on, dtype='i2')[region], axis=0)))
        assert peak_on < 0.8 * peak_off, (quality, cascades, peak_off, peak_on)
        assert len(np.unique(on[0])) > len(np.unique(off[0]))
        print(f'filter {quality}, cascades {cascades}: peak sample jump {peak_off} -> {peak_on}')
        GL.glDisableVertexAttribArray(index)
        GL.glDeleteProgram(program)
assert GL.glGetError() == GL.GL_NO_ERROR
