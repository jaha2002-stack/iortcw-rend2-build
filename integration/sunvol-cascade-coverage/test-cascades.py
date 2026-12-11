"""Exercise the actual Sun Volumetric shader with controlled cascade coverage in Mesa."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

width, height, shadow_size = 512, 8, 32
display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
major, minor, count = EGL.EGLint(), EGL.EGLint(), EGL.EGLint()
attrs = (EGL.EGLint * 9)(EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
                         EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT,
                         EGL.EGL_RED_SIZE, 8, EGL.EGL_BLUE_SIZE, 8, EGL.EGL_NONE)
configs = (EGL.EGLConfig * 1)()
assert EGL.eglInitialize(display, major, minor) and EGL.eglBindAPI(EGL.EGL_OPENGL_API)
assert EGL.eglChooseConfig(display, attrs, configs, 1, count) and count.value
dimensions = (EGL.EGLint * 5)(EGL.EGL_WIDTH, width, EGL.EGL_HEIGHT, height, EGL.EGL_NONE)
surface = EGL.eglCreatePbufferSurface(display, configs[0], dimensions)
context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
assert EGL.eglMakeCurrent(display, surface, surface, context)
GL.glViewport(0, 0, width, height)

source = Path(sys.argv[1]) / 'SP/code/rend2/glsl/volumetricsun_fp.glsl'
baseline = Path(sys.argv[2]).read_text()
vertex = """#version 150
in vec2 attr_Position;
out vec2 var_DepthTex;
out vec3 var_ViewDir;
void main() {
    gl_Position = vec4(attr_Position, 0, 1);
    var_DepthTex = attr_Position * 0.5 + 0.5;
    var_ViewDir = vec3(0.09 + 0.04 * var_DepthTex.x, 0.0, 0.0);
}
"""
header = f"""#version 150
#define varying in
#define texture2D texture
#define shadow2D texture
#define gl_FragColor out_Color
out vec4 out_Color;
#define M_PI 3.14159265358979323846
#define r_shadowMapSize {shadow_size}.0
#define main stockMain
"""
probe = """#undef main
uniform int u_Probe;
void main() {
    float value = u_Probe == 0
        ? sunVisibility(vec3(0.93 + 0.10 * var_DepthTex.x, 0.0, 0.0), int(u_EnableTextures.y))
        : sunRadiance(1.0, gl_FragCoord.xy).r;
    out_Color = vec4(value, value, value, 1);
}
"""


def program(fragment, cascaded=True):
    variant = '#define USE_SHADOW_CASCADE\n' if cascaded else ''
    return compileProgram(compileShader(vertex, GL.GL_VERTEX_SHADER),
                          compileShader(header + variant + fragment + probe, GL.GL_FRAGMENT_SHADER),
                          validate=False)


original = program(baseline)
test = program(source.read_text())
single = program(source.read_text(), cascaded=False)
quad = np.array([[-1,-1], [1,-1], [-1,1], [1,1]], dtype='f4')


def texture(unit, storage, pixels):
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
    if storage == GL.GL_DEPTH_COMPONENT24:
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_MODE, GL.GL_COMPARE_REF_TO_TEXTURE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_FUNC, GL.GL_LEQUAL)
        format_, w, h = GL.GL_DEPTH_COMPONENT, shadow_size, shadow_size
    else:
        format_, w, h = GL.GL_RGBA, width, height
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, storage, w, h, 0, format_, GL.GL_FLOAT, pixels)
    return tex


lit, blocked = [np.full((shadow_size, shadow_size), level, dtype='f4') for level in (0.75, 0.25)]
maps = [texture(unit, GL.GL_DEPTH_COMPONENT24, lit) for unit in range(1, 5)]
target = texture(7, GL.GL_RGBA32F, None)
fbo = GL.glGenFramebuffers(1)
GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, target, 0)
assert GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) == GL.GL_FRAMEBUFFER_COMPLETE

identity = np.eye(4, dtype='f4')
outside = identity.copy()
outside[3, 0] = 2.0
wide = np.diag([0.4, 0.4, 0.4, 1.0]).astype('f4')
fringe = identity.copy()
fringe[0, 0] = 0.5
fringe[3, 0] = 0.48


def render(shader, matrices, fix, pcf=2, ray=False, steps=32):
    GL.glUseProgram(shader)

    def loc(name):
        return GL.glGetUniformLocation(shader, name)

    for i, matrix in enumerate(matrices, 1):
        suffix = str(i) if i > 1 else ''
        GL.glUniformMatrix4fv(loc('u_ShadowMvp' + suffix), 1, False, matrix)
        GL.glUniform1i(loc('u_ShadowMap' + suffix), i)

    GL.glUniform1i(loc('u_Probe'), int(ray))
    GL.glUniform4f(loc('u_Color'), .72, .001, .45, 1792)
    GL.glUniform3f(loc('u_ViewOrigin'), .93, 0, 0)
    GL.glUniform3f(loc('u_PrimaryLightColor'), 1, 1, 1)
    GL.glUniform4f(loc('u_PrimaryLightOrigin'), 1, 0, 0, 0)
    GL.glUniform4f(loc('u_BaseColor'), 8, 1.6, float(fix), 0)
    GL.glUniform4f(loc('u_EnableTextures'), steps, pcf, .08, 0)
    index = GL.glGetAttribLocation(shader, 'attr_Position')
    GL.glEnableVertexAttribArray(index)
    GL.glVertexAttribPointer(index, 2, GL.GL_FLOAT, False, 0, quad)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    GL.glDisableVertexAttribArray(index)
    data = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_FLOAT)
    return np.frombuffer(data, dtype='f4').reshape(height, width, 4)[..., 0]


gaps = [
    (identity, outside, wide, wide),
    (identity, outside, outside, wide),
    (outside, identity, outside, wide),
]
unaffected = [
    (identity, wide, wide, wide),
    (identity, outside, outside, outside),
    (outside, outside, outside, outside),
]
for pcf in (0, 1, 2):
    for geometry in gaps + unaffected:
        assert np.array_equal(render(test, geometry, False, pcf), render(original, geometry, False, pcf))
    for geometry in unaffected:
        assert np.array_equal(render(test, geometry, True, pcf), render(original, geometry, False, pcf))
    for geometry in gaps:
        old = render(original, geometry, False, pcf)
        new = render(test, geometry, True, pcf)
        assert old.min() < 0.001
        assert np.allclose(new, 1)

assert np.array_equal(render(single, [identity], True), render(single, [identity], False))

# The skipped cascade can land near the last map's boundary. Follow its usual fade.
result = render(test, (identity, outside, outside, fringe), True)
far_only = render(test, (outside, outside, outside, fringe), True)
ray_x = .93 + .10 * (np.arange(width) + .5) / width
exit_edge = np.flatnonzero(ray_x < 1)[-1]
assert 0.1 < far_only[0, exit_edge] < 0.6
assert abs(result[0, exit_edge] - far_only[0, exit_edge]) < .001
assert np.array_equal(result[:, exit_edge+1:], far_only[:, exit_edge+1:])

# Full SunVol integration also recovers the directly sampled farther-cascade result.
for steps in (32, 64):
    stock = render(original, gaps[0], False, ray=True, steps=steps)
    repaired = render(test, gaps[0], True, ray=True, steps=steps)
    full = render(test, unaffected[0], True, ray=True, steps=steps)
    assert np.max(np.abs(stock - full)) > 1e-6
    assert np.allclose(repaired, full, rtol=0, atol=1e-9)

# A farther map that contains a real occluder still returns real shadow.
for unit, tex in enumerate(maps[2:], start=3):
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, shadow_size, shadow_size,
                       GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT, blocked)
assert np.all(render(test, gaps[0], True)[:, exit_edge+1:] == 0)
assert GL.glGetError() == GL.GL_NO_ERROR
print('SunVol: verified skipped cascades, last-map fade, occluders, PCF modes and 32/64-step integration.')
