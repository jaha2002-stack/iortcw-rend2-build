"""Render the production opacity function in floating point on a controlled depth sweep."""
from pathlib import Path
import sys

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

shader_dir = Path(sys.argv[1]) / 'SP/code/rend2/glsl'
width = 1024
display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
major, minor, count = EGL.EGLint(), EGL.EGLint(), EGL.EGLint()
attrs = (EGL.EGLint * 5)(EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
                         EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT, EGL.EGL_NONE)
configs = (EGL.EGLConfig * 1)()
assert EGL.eglInitialize(display, major, minor)
assert EGL.eglBindAPI(EGL.EGL_OPENGL_API)
assert EGL.eglChooseConfig(display, attrs, configs, 1, count) and count.value
size = (EGL.EGLint * 5)(EGL.EGL_WIDTH, width, EGL.EGL_HEIGHT, 1, EGL.EGL_NONE)
surface = EGL.eglCreatePbufferSurface(display, configs[0], size)
context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
assert EGL.eglMakeCurrent(display, surface, surface, context)

fbo = GL.glGenFramebuffers(1)
target = GL.glGenTextures(1)
GL.glBindTexture(GL.GL_TEXTURE_2D, target)
GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA32F, width, 1, 0, GL.GL_RGBA, GL.GL_FLOAT, None)
GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, target, 0)
assert GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) == GL.GL_FRAMEBUFFER_COMPLETE
GL.glViewport(0, 0, width, 1)
GL.glDisable(GL.GL_DITHER)

vertex = '#version 150\nin vec2 attr_Position; void main() { gl_Position = vec4(attr_Position, 0.0, 1.0); }'
header = '#version 150\n#define varying in\nout vec4 out_Color;\n'
pixels = np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]], dtype='f4')

radius, density, opacity_cap = 2368.0, 0.00185, 0.48
start, end = 32.0, 288.0
top = 328.0
shoulder_width = 0.12


def program(source):
    code = source.split('void main()', 1)[0]
    fragment = header + code + """
uniform vec3 u_TestRay;
void main()
{
    float distance = max(gl_FragCoord.x - 0.5, u_ViewInfo.x);
    float depth = (1.0 - u_ViewInfo.x / distance) / (1.0 - u_ViewInfo.x / u_ViewInfo.y);
    out_Color = vec4(hazeOpacity(depth, u_TestRay, 1.0), 0.0, 0.0, 1.0);
}
"""
    return compileProgram(compileShader(vertex, GL.GL_VERTEX_SHADER),
                          compileShader(fragment, GL.GL_FRAGMENT_SHADER), validate=False)


def sweep(shader, origin, direction, fade):
    GL.glUseProgram(shader)
    uniforms = {
        'u_ViewInfo': (4.0, 4096.0, 0.0, 0.0),
        'u_ViewOrigin': origin,
        'u_TestRay': direction,
        'u_NorwayHazeZone': (0.0, 0.0, 0.0, top),
        'u_NorwayHazeParams': (radius, density, *fade),
        'u_Color': (0.30, 0.35, 0.44, opacity_cap),
    }
    for name, values in uniforms.items():
        location = GL.glGetUniformLocation(shader, name)
        setter = GL.glUniform3f if len(values) == 3 else GL.glUniform4f
        setter(location, *values)
    index = GL.glGetAttribLocation(shader, 'attr_Position')
    GL.glEnableVertexAttribArray(index)
    GL.glVertexAttribPointer(index, 2, GL.GL_FLOAT, False, 0, pixels)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    GL.glDisableVertexAttribArray(index)
    return np.frombuffer(GL.glReadPixels(0, 0, width, 1, GL.GL_RGBA, GL.GL_FLOAT), dtype='f4').reshape(-1, 4)[:, 0]


def reference(origin, direction):
    # Independent trapezoid integral at 1/16 unit, including the full near ramp.
    distance = np.arange(0, 16 * (width - 1) + 1) / 16
    points = np.asarray(origin) + distance[:, None] * direction
    z = np.clip(points[:, 2] / top, 0.0, 1.0)
    xy = points[:, :2] / radius
    radial = np.maximum(1.0 - np.sum(xy**2, axis=1), 0.0)
    t = np.clip((distance - start) / (end - start), 0.0, 1.0)
    profile = 6.75 * z * (1.0 - z)**2 * radial**2 * t**2 * (3.0 - 2.0 * t)
    integral = np.r_[0.0, np.cumsum((profile[:-1] + profile[1:]) / 32)][::16]
    raw = 1.0 - np.exp(-density * integral)
    shoulder_start = opacity_cap - shoulder_width
    t = np.clip((raw - shoulder_start) / (2.0 * shoulder_width), 0.0, 1.0)
    return np.minimum(raw, shoulder_start) + shoulder_width * t * (2.0 - t)


candidate = program((shader_dir/'norwayhaze_fp.glsl').read_text())
cases = ((np.array((0.0, 0.0, top / 3)), (1.0, 0.0, 0.0)),
         (np.array((-650.0, 300.0, 40.0)), (0.984, 0.051, 0.170)))
for origin, direction in cases:
    ray = np.array(direction) / np.linalg.norm(direction)
    actual = sweep(candidate, origin, ray, (start, end))
    expected = reference(origin, ray)
    assert np.max(np.abs(actual - expected)) < 0.00012
    assert np.max(np.abs(np.diff(actual, n=2))) < 0.00008
    assert float(np.min(np.diff(actual))) > -0.000012
    assert actual[64] < 0.003 and actual[960] > 0.30
    print('Opacity sweep:', ' '.join(f'{i}u={actual[i]:.4f}' for i in (64, 128, 224, 320, 512, 960)))

if len(sys.argv) > 2:
    original = program(Path(sys.argv[2]).read_text())
    origin, direction = cases[0]
    old = sweep(original, origin, direction, (160.0, 320.0))
    new = sweep(candidate, origin, direction, (start, end))
    old_jump, new_jump = (np.max(np.abs(np.diff(curve, n=2))) for curve in (old, new))
    assert new_jump < old_jump * 0.2
    print(f'Peak change of slope: {old_jump:.8f} before, {new_jump:.8f} after.')
