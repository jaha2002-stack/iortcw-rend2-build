"""Measure the production SunVol ray integrator against an analytic shadow crossing."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

width, height = 512, 8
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

shader = Path(sys.argv[1]) / 'SP/code/rend2/glsl/volumetricsun_fp.glsl'
baseline = Path(sys.argv[2]).read_text()
vertex = """#version 150
in vec2 attr_Position;
out vec2 var_DepthTex;
out vec3 var_ViewDir;
void main() {
    gl_Position = vec4(attr_Position, 0, 1);
    var_DepthTex = attr_Position * 0.5 + 0.5;
    var_ViewDir = vec3(attr_Position.x * 125.0, 0.0, 1792.0);
}
"""
header = """#version 150
#define varying in
#define texture2D texture
#define shadow2D texture
#define gl_FragColor out_Color
out vec4 out_Color;
#define M_PI 3.14159265358979323846
#define r_shadowMapSize 16.0
#define main stockMain
"""
probe = """#undef main
void main() { out_Color = vec4(sunRadiance(1.0, gl_FragCoord.xy), 1.0); }
"""


def program(fragment):
    return compileProgram(compileShader(vertex, GL.GL_VERTEX_SHADER),
                          compileShader(header + fragment + probe, GL.GL_FRAGMENT_SHADER),
                          validate=False)


stock, revised = program(baseline), program(shader.read_text())
quad = np.array([[-1,-1], [1,-1], [-1,1], [1,1]], dtype='f4')
GL.glActiveTexture(GL.GL_TEXTURE1)
shadow = GL.glGenTextures(1)
GL.glBindTexture(GL.GL_TEXTURE_2D, shadow)
GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)
GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_MODE, GL.GL_COMPARE_REF_TO_TEXTURE)
GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_COMPARE_FUNC, GL.GL_LEQUAL)
GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_DEPTH_COMPONENT24, 16, 16, 0,
                GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT, np.full((16,16), .5, dtype='f4'))
GL.glActiveTexture(GL.GL_TEXTURE7)
output = GL.glGenTextures(1)
GL.glBindTexture(GL.GL_TEXTURE_2D, output)
GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA32F, width, height, 0, GL.GL_RGBA, GL.GL_FLOAT, None)
fbo = GL.glGenFramebuffers(1)
GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, output, 0)
assert GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) == GL.GL_FRAMEBUFFER_COMPLETE


def render(shader, matrix, refine, steps, jitter):
    GL.glUseProgram(shader)

    def loc(name):
        return GL.glGetUniformLocation(shader, name)

    GL.glUniformMatrix4fv(loc('u_ShadowMvp'), 1, False, matrix)
    GL.glUniform1i(loc('u_ShadowMap'), 1)
    GL.glUniform4f(loc('u_Color'), .72, .001, 0, 1792)
    GL.glUniform3f(loc('u_PrimaryLightColor'), 1, 0.75, 0.5)
    GL.glUniform4f(loc('u_PrimaryLightOrigin'), 0, 0, 1, 0)
    GL.glUniform4f(loc('u_BaseColor'), 8, 1.6, 1, float(refine))
    GL.glUniform4f(loc('u_EnableTextures'), steps, 2, jitter, 0)
    GL.glUniform3f(loc('u_ViewOrigin'), 0, 0, 0)
    i = GL.glGetAttribLocation(shader, 'attr_Position')
    GL.glEnableVertexAttribArray(i)
    GL.glVertexAttribPointer(i, 2, GL.GL_FLOAT, False, 0, quad)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    GL.glDisableVertexAttribArray(i)
    data = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_FLOAT)
    return np.frombuffer(data, dtype='f4').reshape(height, width, 4)


axis = (np.arange(width) + .5) * 2 / width - 1
distance = np.hypot(axis * 125, 1792)
fraction = .35 * 1792 / (1792 + axis * 125 * 8)
before = 1.0 - np.exp(-.001 * distance * fraction)
after = np.exp(-.001 * distance * fraction) - np.exp(-.001 * distance)
m = np.zeros((4, 4), dtype='f4')
m[3, 3] = 1.0
m[:, 2] = [.00104, 0, .00013, -.35 * 1792 * .00013]

for steps in (32, 64):
    for direction, integral in ((1, before), (-1, after)):
        crossing = m.copy()
        crossing[:, 2] *= direction
        reference = integral * .72 * 8 / (4 * np.pi)
        reference /= 1 + 1.6 * reference
        for jitter in (0, .08):
            base = render(stock, crossing, False, steps, jitter)
            old = render(revised, crossing, False, steps, jitter)
            new = render(revised, crossing, True, steps, jitter)
            np.testing.assert_allclose(old, base, rtol=0, atol=1e-6)
            stock_rms = np.sqrt(np.mean((old[..., 0] - reference)**2))
            refined_rms = np.sqrt(np.mean((new[..., 0] - reference)**2))
            assert refined_rms < .76 * stock_rms, (steps, direction, jitter, stock_rms, refined_rms)
            assert np.max(np.abs(new[..., 1] - .75 * new[..., 0])) < 1e-7
            print(f'{steps} steps, direction {direction:+}, jitter {jitter:.2f}: RMS ratio {refined_rms / stock_rms:.3f}')

    for level in (-0.25, 0.25, 2.0):
        uniform = np.zeros((4, 4), dtype='f4')
        uniform[3, 3], uniform[3, 2] = 1, level
        np.testing.assert_allclose(render(stock, uniform, False, steps, .08),
                                   render(revised, uniform, True, steps, .08),
                                   rtol=0, atol=1e-6)
assert GL.glGetError() == GL.GL_NO_ERROR
print('SunVol: preserved uniform light, full shadow and outside-coverage inputs.')
