"""Test the full unified fog fragment with the stock color and both distance modes."""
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
pixels = np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]], dtype='f4')
rgba = (0.4, 0.4, 0.45, 1.0)
positions = np.arange(width) * 4.0

def compile_mode(mode):
    source = (shader_dir/'norwayfog_fp.glsl').read_text()
    assert source.count('varying vec3 var_NorwayFogPosition;') == 1
    source = source.replace('varying vec3 var_NorwayFogPosition;',
        'uniform vec3 u_ProbeOrigin;\n'
        '#define var_NorwayFogPosition (u_ProbeOrigin + vec3((gl_FragCoord.x - 0.5) * 4.0, 0.0, 0.0))')
    header = f'#version 150\n#define USE_WOLF_FOG_{mode}\nout vec4 out_Color;\n#define gl_FragColor out_Color\n'
    return compileProgram(compileShader(vertex, GL.GL_VERTEX_SHADER),
                          compileShader(header+source, GL.GL_FRAGMENT_SHADER), validate=False)

def run(shader, zone, fog):
    GL.glUseProgram(shader)
    uniforms = {
        'u_ProbeOrigin': (0.0, 0.0, 109.0),
        'u_ViewOrigin': (0.0, 0.0, 109.0),
        'u_FogDistance': (1.0, 0.0, 0.0, 0.0),
        'u_FogDepth': fog,
        'u_NorwayHazeZone': zone,
        'u_NorwayHazeParams': (2368.0, 0.00030, 32.0, 288.0),
        'u_Color': rgba,
    }
    for name, values in uniforms.items():
        loc = GL.glGetUniformLocation(shader, name)
        setter = GL.glUniform3f if len(values) == 3 else GL.glUniform4f
        setter(loc, *values)
    index = GL.glGetAttribLocation(shader,'attr_Position')
    GL.glEnableVertexAttribArray(index)
    GL.glVertexAttribPointer(index,2,GL.GL_FLOAT,False,0,pixels)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP,0,4)
    GL.glDisableVertexAttribArray(index)
    out = np.frombuffer(GL.glReadPixels(0,0,width,1,GL.GL_RGBA,GL.GL_FLOAT),dtype='f4').reshape(-1,4)
    assert np.allclose(out[:,0:3], rgba[0:3], rtol=0.0, atol=1e-6)
    return out[:,3]

outside = (0.0, 10000.0, 0.0, 328.0)
at_floor = (0.0, 0.0, 0.0, 328.0)
no_anchor = (0.0, 0.0, 0.0, 0.0)
for mode, fog in (('LINEAR', (0.0,2700.0,1.0,0.0)), ('EXPONENTIAL',(0.0,5.0,0.001,0.0))):
    shader = compile_mode(mode)
    baseline = run(shader, outside, fog)
    assert np.array_equal(run(shader, no_anchor, fog), baseline)
    actual = run(shader, at_floor, fog)
    if mode == 'LINEAR':
        t = np.clip(positions / 2700.0, 0.0, 1.0)
        expected = t*t*(3.0-2.0*t)
        assert np.all(actual[positions>=2700] == 1.0)
        assert abs(actual[675] - actual[674]) < 1e-5
    else:
        expected = 1.0 - np.exp(-0.001 * positions)
    assert np.allclose(baseline, expected, rtol=0.0, atol=2e-6)
    assert actual[0] == 0.0 and actual[16] < 0.07
    assert np.all(np.diff(actual) >= -1e-6) and np.all((actual >= 0.0)&(actual <= 1.0))
    assert 0.04 < actual[200] - baseline[200] < 0.24
    print(mode, 'stock color, smooth distance opacity, bounded local contribution and no cumulative tint')
