"""Check the actual generic shaders with and without distance fog in Mesa."""
import sys
from pathlib import Path

import numpy as np
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader

WIDTH, HEIGHT = 256, 128
BASELINE, CANDIDATE = (Path(arg) for arg in sys.argv[1:3])


def init_gl():
    display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
    major, minor, count = EGL.EGLint(), EGL.EGLint(), EGL.EGLint()
    attributes = (EGL.EGLint * 9)(
        EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT,
        EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT,
        EGL.EGL_RED_SIZE, 8, EGL.EGL_DEPTH_SIZE, 24, EGL.EGL_NONE,
    )
    configs = (EGL.EGLConfig * 1)()
    assert EGL.eglInitialize(display, major, minor)
    assert EGL.eglBindAPI(EGL.EGL_OPENGL_API)
    assert EGL.eglChooseConfig(display, attributes, configs, 1, count) and count.value
    dimensions = (EGL.EGLint * 5)(EGL.EGL_WIDTH, WIDTH, EGL.EGL_HEIGHT, HEIGHT, EGL.EGL_NONE)
    surface = EGL.eglCreatePbufferSurface(display, configs[0], dimensions)
    context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
    assert EGL.eglMakeCurrent(display, surface, surface, context)
    print(GL.glGetString(GL.GL_RENDERER).decode())


def compile_pair(path, defines):
    vertex = '#version 150\n#define attribute in\n#define varying out\n'
    fragment = ('#version 150\n#define varying in\n#define texture2D texture\n'
                '#define gl_FragColor out_Color\nout vec4 out_Color;\n')
    return compileProgram(
        compileShader(vertex + defines + (path / 'generic_vp.glsl').read_text(), GL.GL_VERTEX_SHADER),
        compileShader(fragment + defines + (path / 'generic_fp.glsl').read_text(), GL.GL_FRAGMENT_SHADER),
        validate=False,
    )


def bind_mask():
    if len(sys.argv) == 4:
        from PIL import Image

        rgba = np.asarray(Image.open(sys.argv[3]).convert('RGBA')).copy()
        assert rgba.shape == (HEIGHT, WIDTH, 4)
        rgba[:, :, :3] = 255
    else:
        rgba = np.full((HEIGHT, WIDTH, 4), 255, dtype=np.uint8)
        rgba[16:-16, :, 3] = 0
        for x in range(3, WIDTH, 16):
            rgba[16:-16, x:x+3, 3] = 255
        rgba[16:-16, 7::16, 3] = 84
    texture = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, WIDTH, HEIGHT, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
    GL.glEnable(GL.GL_BLEND)
    GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
    GL.glEnable(GL.GL_DEPTH_TEST)
    GL.glDepthMask(GL.GL_TRUE)
    GL.glViewport(0, 0, WIDTH, HEIGHT)


POSITIONS = np.array([[-1, -1, 0], [1, -1, 0], [-1, 1, 0], [1, 1, 0]], dtype='f4')
TEXCOORDS = np.array([[0, 0], [1, 0], [0, 1], [1, 1]], dtype='f4')
IDENTITY = np.eye(4, dtype='f4')


def render(program, alpha_test, distance, vertex_alpha=1):
    GL.glUseProgram(program)

    def loc(name):
        return GL.glGetUniformLocation(program, name)

    GL.glUniformMatrix4fv(loc('u_ModelViewProjectionMatrix'), 1, False, IDENTITY)
    GL.glUniform4f(loc('u_BaseColor'), 1, 1, 1, vertex_alpha)
    GL.glUniform4f(loc('u_VertColor'), 0, 0, 0, 0)
    GL.glUniform4f(loc('u_FogDistance'), 0, 0, 0, distance)
    GL.glUniform4f(loc('u_FogDepth'), 0, 2700, 0.001, 1)
    GL.glUniform4f(loc('u_FogColorMask'), 0, 0, 0, 1)
    GL.glUniform4f(loc('u_ViewInfo'), 0, 0, 0, 0)
    GL.glUniform1i(loc('u_DiffuseMap'), 0)
    GL.glUniform1i(loc('u_AlphaTest'), alpha_test)
    enabled = []
    for attr, data in [('attr_Position', POSITIONS), ('attr_TexCoord0', TEXCOORDS)]:
        location = GL.glGetAttribLocation(program, attr)
        GL.glEnableVertexAttribArray(location)
        GL.glVertexAttribPointer(location, data.shape[1], GL.GL_FLOAT, False, 0, data)
        enabled.append(location)
    GL.glClearColor(0, 0, 0, 0)
    GL.glClearDepth(1)
    GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    rgba = np.frombuffer(GL.glReadPixels(0, 0, WIDTH, HEIGHT, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE),
                         dtype=np.uint8).reshape(HEIGHT, WIDTH, 4)
    depth = np.frombuffer(GL.glReadPixels(0, 0, WIDTH, HEIGHT, GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT),
                          dtype=np.float32).reshape(HEIGHT, WIDTH)
    for index in enabled:
        GL.glDisableVertexAttribArray(index)
    return rgba[:, :, 0], depth < 1


def identical(a, b):
    return all(np.array_equal(x, y) for x, y in zip(a, b))


init_gl()
bind_mask()
for variant in ('', 'USE_FOG', 'USE_WOLF_FOG_LINEAR', 'USE_WOLF_FOG_EXPONENTIAL'):
    defines = '#define USE_FOG\n' if variant else ''
    if variant.startswith('USE_WOLF_'):
        defines += f'#define {variant}\n'
    old = compile_pair(BASELINE, defines)
    new = compile_pair(CANDIDATE, defines)
    for mode in range(6):
        for distance in (0, 200, 674, 676, 2700):
            assert identical(render(old, mode, distance), render(new, mode, distance)), (variant, mode, distance)
    if not variant.startswith('USE_WOLF_'):
        continue
    sharp = render(old, 3, 0)
    assert identical(sharp, render(new, 6, 0))
    hidden = render(old, 3, 676)
    assert not any(np.any(component) for component in hidden)
    dim = render(new, 6, 676)
    assert np.array_equal(dim[1], sharp[1])
    assert np.all(dim[0][dim[1]] > 0) and dim[0].max() < 128
    assert not np.any(dim[0][~dim[1]])
    assert not any(np.any(component) for component in render(new, 6, 676, vertex_alpha=0.49))
    if variant.endswith('_LINEAR'):
        assert not any(np.any(component) for component in render(new, 6, 2700))
    print(f'{variant}: far cutout remains visible and fades; holes stay clear in color and depth.')
print('Alpha modes 0–5 match the baseline in color and depth across all fog variants.')
