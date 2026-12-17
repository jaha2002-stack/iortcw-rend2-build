"""Exercise the exact cascade shader with fixed depth maps on Mesa."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader


source = Path(sys.argv[1]) / 'SP/code/rend2/glsl/shadowmask_fp.glsl'
map_size = 32
display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
major, minor, count = EGL.EGLint(), EGL.EGLint(), EGL.EGLint()
attributes = (EGL.EGLint * 5)(EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
                             EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT, EGL.EGL_NONE)
configs = (EGL.EGLConfig * 1)()
assert EGL.eglInitialize(display, major, minor)
assert EGL.eglBindAPI(EGL.EGL_OPENGL_API)
assert EGL.eglChooseConfig(display, attributes, configs, 1, count) and count.value
size = (EGL.EGLint * 5)(EGL.EGL_WIDTH, 1, EGL.EGL_HEIGHT, 1, EGL.EGL_NONE)
surface = EGL.eglCreatePbufferSurface(display, configs[0], size)
context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
assert EGL.eglMakeCurrent(display, surface, surface, context)
GL.glDisable(GL.GL_DITHER)
GL.glViewport(0, 0, 1, 1)

vertex = '''#version 150
out vec2 var_DepthTex;
out vec3 var_ViewDir;
void main() {
    vec2 point[3] = vec2[3](vec2(-1,-1), vec2(3,-1), vec2(-1,3));
    gl_Position = vec4(point[gl_VertexID], 0, 1);
    var_DepthTex = vec2(.5);
    var_ViewDir = vec3(0);
}
'''
header = '''#version 150
#define varying in
#define texture2D texture
#define shadow2D texture
out vec4 out_Color;
#define gl_FragColor out_Color
#define USE_SHADOW_FILTER
#define USE_SHADOW_FILTER2
'''
header += f'#define r_shadowMapSize {map_size}.0\n'


def depth_texture(unit, depth):
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    GL.glBindTexture(GL.GL_TEXTURE_2D, GL.glGenTextures(1))
    for key, value in {GL.GL_TEXTURE_MIN_FILTER: GL.GL_LINEAR, GL.GL_TEXTURE_MAG_FILTER: GL.GL_LINEAR,
                       GL.GL_TEXTURE_WRAP_S: GL.GL_CLAMP_TO_EDGE,
                       GL.GL_TEXTURE_WRAP_T: GL.GL_CLAMP_TO_EDGE}.items():
        GL.glTexParameteri(GL.GL_TEXTURE_2D, key, value)
    if unit:
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_MODE, GL.GL_COMPARE_REF_TO_TEXTURE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_FUNC, GL.GL_LEQUAL)
    values = np.full((map_size, map_size), depth, dtype='f4')
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_DEPTH_COMPONENT24, map_size, map_size,
                    0, GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT, values)


for unit, depth in enumerate((.6, .0, .0, 1., 1.)):
    depth_texture(unit, depth)


def configure(cascaded):
    defines = '#define USE_SHADOW_CASCADE\n' if cascaded else ''
    program = compileProgram(compileShader(vertex, GL.GL_VERTEX_SHADER),
                             compileShader(header + defines + source.read_text(), GL.GL_FRAGMENT_SHADER),
                             validate=False)
    GL.glUseProgram(program)
    GL.glUniform1i(GL.glGetUniformLocation(program, 'u_ScreenDepthMap'), 0)
    matrices = []
    for unit in range(1, 5 if cascaded else 2):
        suffix = '' if unit == 1 else str(unit)
        GL.glUniform1i(GL.glGetUniformLocation(program, 'u_ShadowMap' + suffix), unit)
        matrices.append(GL.glGetUniformLocation(program, 'u_ShadowMvp' + suffix))
    return GL.glGetUniformLocation(program, 'u_ViewInfo'), matrices


def mask(uniforms, enabled, *positions):
    view, matrices = uniforms
    GL.glUniform4f(view, 1, 1, 0, float(enabled))
    for uniform, position in zip(matrices, positions):
        transform = np.eye(4, dtype='f4')
        transform[3, :3] = position
        GL.glUniformMatrix4fv(uniform, 1, False, transform)
    GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
    return int(np.frombuffer(GL.glReadPixels(0, 0, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE), 'u1')[0])


outside = (0, 0, 1.02)
center = (0, 0, 0)
cascades = configure(True)
# Use the logged first eligible cascade 1 near the depth cut, with cascade 2 available.
z_positions = [(0, 0, z) for z in (.80, .87, .92, .98, .9999, 1.0001)]
legacy = [mask(cascades, False, outside, z, center, center) for z in z_positions]
fixed = [mask(cascades, True, outside, z, center, center) for z in z_positions]
assert legacy == [0, 0, 0, 0, 0, 255], legacy
assert fixed == sorted(fixed) and fixed[0] == 0 and 0 < fixed[1] < fixed[2] < 255, fixed
assert fixed[-3:] == [255, 255, 255], fixed
print('Depth edge: legacy', legacy, 'Forest transition', fixed)

# A farther valid map can supply the blend when the immediate neighbor is missing.
assert mask(cascades, False, outside, (0, 0, .9999), outside, center) == 0
assert mask(cascades, True, outside, (0, 0, .9999), outside, center) == 255
# If no coarser map covers the receiver, keep the best available visibility.
assert mask(cascades, True, outside, (0, 0, .9999), outside, outside) == 0
# Preserve an interior occluder and the fully uncovered output.
assert mask(cascades, True, outside, center, center, center) == 0
assert mask(cascades, True, outside, outside, outside, outside) == 255
single = configure(False)
assert mask(single, False, (0, 0, .9999)) == mask(single, True, (0, 0, .9999)) == 0
assert GL.glGetError() == GL.GL_NO_ERROR
print('PASS skipped neighbor, missing coverage, interior and single-map path.')
