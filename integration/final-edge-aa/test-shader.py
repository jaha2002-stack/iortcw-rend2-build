"""Validate the Rend2 final shader on blurred, sloped and subpixel geometry in Mesa."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

source = Path(sys.argv[1]) / 'SP/code/rend2/glsl'
baseline = Path(sys.argv[2]).read_text()
candidate = (source / 'dwfinal_fp.glsl').read_text()
width, height = 96, 64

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
vertex = (source / 'dwfinal_vp.glsl').read_text()


def program(fragment, version):
    vertex_header = fragment_header = f'#version {version}\n'
    if version >= 130:
        vertex_header += '#define attribute in\n#define varying out\n'
        fragment_header += ('#define varying in\nout vec4 color;\n'
                            '#define gl_FragColor color\n#define texture2D texture\n')
    return compileProgram(compileShader(vertex_header + vertex, GL.GL_VERTEX_SHADER),
                          compileShader(fragment_header + fragment, GL.GL_FRAGMENT_SHADER),
                          validate=False)


def texture():
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, width, height, 0,
                    GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, None)
    return tex


scene = texture()
output = texture()
fbo = GL.glGenFramebuffers(1)
GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, output, 0)
assert GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) == GL.GL_FRAMEBUFFER_COMPLETE

quad = np.array([[-1,-1,0,1], [1,-1,0,1], [-1,1,0,1], [1,1,0,1]], dtype='f4')
unit = ((quad[:, :2] + 1) * 0.5)
identity = np.eye(4, dtype='f4')


def render(shader, pixels, aa, cas=0.0, lut=0.0, rect=(0, 0, width, height)):
    x, y, w, h = rect
    uvs = np.ascontiguousarray(unit * [w / width, h / height] +
                               [x / width, y / height], dtype='f4')
    GL.glViewport(*rect)
    GL.glUseProgram(shader)
    GL.glBindTexture(GL.GL_TEXTURE_2D, scene)
    GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height,
                       GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, pixels)
    for name, vertices in [('attr_Position', quad), ('attr_TexCoord0', uvs)]:
        index = GL.glGetAttribLocation(shader, name)
        GL.glEnableVertexAttribArray(index)
        GL.glVertexAttribPointer(index, vertices.shape[1], GL.GL_FLOAT, False, 0, vertices)

    def uniform(name):
        return GL.glGetUniformLocation(shader, name)

    GL.glUniformMatrix4fv(uniform('u_ModelViewProjectionMatrix'), 1, False, identity)
    GL.glUniform1i(uniform('u_TextureMap'), 0)
    GL.glUniform2f(uniform('u_InvTexRes'), 1 / width, 1 / height)
    GL.glUniform4f(uniform('u_ViewInfo'), (x+0.5) / width, (y+0.5) / height,
                   (x+w-0.5) / width, (y+h-0.5) / height)
    GL.glUniform4f(uniform('u_Color'), cas, lut, 1.0, float(aa))
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    data = GL.glReadPixels(x, y, w, h, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    return np.frombuffer(data, dtype='u1').reshape(h, w, 4)


def rgba(luma):
    rgb = np.repeat(np.rint(np.clip(luma, 0, 1) * 255).astype('u1')[..., None], 4, axis=2)
    rgb[..., 3] = 170
    return rgb


y, x = np.mgrid[:height, :width].astype('f4') + 0.5

for version in (120, 130, 150):
    stock_program, test_program = program(baseline, version), program(candidate, version)
    print(f'GLSL {version} on {GL.glGetString(GL.GL_RENDERER).decode()}')
    for haze in (0.0, 0.11):
        for slope in (0.12, 0.31, 0.72, -0.55):
            line = y - (30 + slope * (x - 48))
            for name, margin, mask in (
                ('silhouette', abs(line) < 2, lambda d: d >= 0),
                ('metal ridge', abs(abs(line) - 0.75) < 2, lambda d: abs(d) <= 0.75),
            ):
                for clipped in (False, True):
                    before, after, ideal = [], [], []
                    for phase in (0.0, 0.25, 0.5, 0.75):
                        distance = line - phase
                        coverage = sum(mask(distance + dy - slope * dx).astype('f4')
                                       for dy in (-0.375, -0.125, 0.125, 0.375)
                                       for dx in (-0.375, -0.125, 0.125, 0.375)) / 16
                        # Saturated coverage is a separate case from a hard geometric edge.
                        visibility = np.minimum(coverage * 2.5, 1.0) if clipped else mask(distance)
                        pixels = rgba(0.09 + haze + 0.71 * visibility)
                        stock = render(stock_program, pixels, False, cas=0.55, lut=0.35)
                        disabled = render(test_program, pixels, False, cas=0.55, lut=0.35)
                        assert np.array_equal(disabled, stock)
                        off = render(test_program, pixels, False)
                        on = render(test_program, pixels, True)
                        assert np.array_equal(off, pixels)
                        assert np.array_equal(on[..., 3], pixels[..., 3])
                        before.append(off[margin, 0].astype('f4'))
                        after.append(on[margin, 0].astype('f4'))
                        ideal.append(rgba(0.09 + haze + 0.71 * coverage)[margin, 0].astype('f4'))
                    error_off = np.abs(np.subtract(before, ideal)).mean()
                    error_on = np.abs(np.subtract(after, ideal)).mean()
                    temporal_off = np.abs(np.diff(before, axis=0) - np.diff(ideal, axis=0)).mean()
                    temporal_on = np.abs(np.diff(after, axis=0) - np.diff(ideal, axis=0)).mean()
                    print(f'  {name} slope={slope:+.2f} haze={haze:.2f} clipped={clipped}: '
                          f'edge {1-error_on/error_off:+.1%}, motion {1-temporal_on/temporal_off:+.1%}')
                    assert temporal_on < 0.97 * temporal_off
                    if not clipped:
                        assert error_on < 0.83 * error_off
                    else:
                        assert error_on < 1.08 * error_off

    for levels in (0.19 + 0.002 * x + 0.002 * y, 0.20 + 0.5 * (x >= 48),
                   0.35 + 0.45 * (y >= 21), 0.30 + 0.010 * np.sin(x * 2 + y)):
        pixels = rgba(levels)
        before = render(stock_program, pixels, False, cas=0.55, lut=0.35)
        after = render(test_program, pixels, True, cas=0.55, lut=0.35)
        assert np.array_equal(before[2:-2, 2:-2], after[2:-2, 2:-2])

    # A bright neighboring viewport cannot bleed into the tested viewport.
    pixels = np.zeros((height, width, 4), dtype='u1')
    pixels[:, :48] = rgba(np.full((height, 48), 0.18))
    pixels[:, 48:] = rgba(np.full((height, 48), 0.94))
    assert np.array_equal(render(test_program, pixels, True, rect=(0, 0, 48, height)),
                          pixels[:, :48])
    GL.glDeleteProgram(stock_program)
    GL.glDeleteProgram(test_program)
