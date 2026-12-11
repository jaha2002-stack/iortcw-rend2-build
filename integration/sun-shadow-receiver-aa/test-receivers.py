"""Validate the production shadow producer and its LightAll receiver on real MSAA depth."""
import runpy
from pathlib import Path

# Reuse the comparison-filter regression fixture and its GL context.
fixture = runpy.run_path(str(Path(__file__).parents[1] / 'sun-shadow-edge-aa/test-shadow-mask.py'))
GL, np = fixture['GL'], fixture['np']
compileProgram, compileShader = fixture['compileProgram'], fixture['compileShader']
header, pos, identity = (fixture[k] for k in ('header', 'pos', 'identity'))
depth_texture = fixture['depth_texture']
source, width, height = (fixture[k] for k in ('source', 'width', 'height'))
vertex = fixture['vertex'].replace('vec3(attr_Position * 2.0, 0.0)', 'vec3(attr_Position * 2.0, 2.0)')


def program(vp, fp):
    return compileProgram(compileShader(vp, GL.GL_VERTEX_SHADER),
                          compileShader(fp, GL.GL_FRAGMENT_SHADER), validate=False)


def draw(shader):
    GL.glUseProgram(shader)
    index = GL.glGetAttribLocation(shader, 'attr_Position')
    GL.glEnableVertexAttribArray(index)
    GL.glVertexAttribPointer(index, 2, GL.GL_FLOAT, False, 0, pos)
    GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 0, 4)
    GL.glDisableVertexAttribArray(index)


def loc(shader, name):
    return GL.glGetUniformLocation(shader, name)


def texture(unit, in_format, format_, data=None):
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    mode = GL.GL_LINEAR if in_format == GL.GL_RGBA8 else GL.GL_NEAREST
    for key in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
        GL.glTexParameteri(GL.GL_TEXTURE_2D, key, mode)
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, in_format, width, height, 0, format_, GL.GL_FLOAT, data)
    return tex


def attach(texture_id, attachment, target=GL.GL_TEXTURE_2D):
    fbo = GL.glGenFramebuffers(1)
    GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
    for buf in (GL.glDrawBuffer, GL.glReadBuffer):
        buf(GL.GL_NONE if attachment == GL.GL_DEPTH_ATTACHMENT else GL.GL_COLOR_ATTACHMENT0)
    GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, attachment, target, texture_id, 0)
    status = GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER)
    assert status == GL.GL_FRAMEBUFFER_COMPLETE, hex(status)
    return fbo


shadow_texture_size = fixture['map_size']
depth_texture(1, np.full((shadow_texture_size, shadow_texture_size), 0.5, dtype='f4'), compare=True)
resolved = texture(0, GL.GL_DEPTH_COMPONENT24, GL.GL_DEPTH_COMPONENT)
depth_fbo = attach(resolved, GL.GL_DEPTH_ATTACHMENT)
mask_tex = texture(5, GL.GL_RGBA8, GL.GL_RGBA)
mask_fbo = attach(mask_tex, GL.GL_COLOR_ATTACHMENT0)
result_fbo = attach(texture(6, GL.GL_RGBA8, GL.GL_RGBA), GL.GL_COLOR_ATTACHMENT0)

stock_glsl = header + source.read_text()
stock = program(vertex, stock_glsl)
layered = program(vertex, header + '#define DW_SUN_RECEIVER_LAYERS\n' + source.read_text())
base_vertex = """#version 150
in vec2 attr_Position;
uniform float u_ReceiverDepth;
void main() { gl_Position = vec4(attr_Position, u_ReceiverDepth * 2.0 - 1.0, 1.0); }
"""
stamp = program(base_vertex, '#version 150\nvoid main() {}')
lightall = source.with_name('lightall_fp.glsl').read_text()
shadow_chunk = lightall[lightall.index('#if defined(USE_SHADOWMAP)'):lightall.index('float sunReceiverVisibility')]
func_start = lightall.index('float sunReceiverVisibility')
func_end = lightall.index('\n}\n', func_start) + 3
consumer = program(base_vertex, header + '#define DW_SUN_RECEIVER_LAYERS\n#define USE_SHADOWMAP\n' +
                   shadow_chunk + lightall[func_start:func_end] + '\n#endif\n#endif\n' +
                   f'void main() {{ float s = sunReceiverVisibility(gl_FragCoord.xy / vec2({width}.0, {height}.0)); '
                   'gl_FragColor = vec4(vec3(s), 1.0); }')


def sample(x):
    data = GL.glReadPixels(x, height // 2, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
    return np.frombuffer(data, dtype='u1')


for samples in (4, 8):
    if samples > GL.glGetIntegerv(GL.GL_MAX_DEPTH_TEXTURE_SAMPLES):
        continue
    GL.glActiveTexture(GL.GL_TEXTURE2)
    msaa = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D_MULTISAMPLE, msaa)
    GL.glTexImage2DMultisample(GL.GL_TEXTURE_2D_MULTISAMPLE, samples, GL.GL_DEPTH_COMPONENT24,
                                width, height, True)
    msaa_fbo = attach(msaa, GL.GL_DEPTH_ATTACHMENT, GL.GL_TEXTURE_2D_MULTISAMPLE)
    GL.glEnable(GL.GL_MULTISAMPLE)
    GL.glEnable(GL.GL_DEPTH_TEST)
    GL.glDepthFunc(GL.GL_ALWAYS)
    GL.glEnable(GL.GL_SCISSOR_TEST)
    GL.glEnable(GL.GL_SAMPLE_MASK)
    GL.glUseProgram(stamp)
    near, far = 0.2, 0.99
    part = width // 4
    full = (1 << samples) - 1
    for column, groups in enumerate((
        [(near, full)],
        [(far, full)],
        [(near, 1), (far, full - 1)],
        [(0.978 + 0.012 * i / (samples - 1), 1 << i) for i in range(samples)],
    )):
        GL.glScissor(part * column, 0, part, height)
        for z, mask in groups:
            GL.glSampleMaski(0, mask)
            GL.glUniform1f(loc(stamp, 'u_ReceiverDepth'), z)
            draw(stamp)
    GL.glDisable(GL.GL_SAMPLE_MASK)
    GL.glDisable(GL.GL_SCISSOR_TEST)
    GL.glDisable(GL.GL_DEPTH_TEST)
    GL.glBindFramebuffer(GL.GL_DRAW_FRAMEBUFFER, depth_fbo)
    GL.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GL.GL_DEPTH_BUFFER_BIT, GL.GL_NEAREST)
    GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, depth_fbo)
    actual = float(np.frombuffer(GL.glReadPixels(2*part+8, height//2, 1, 1,
                                                GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT), dtype='f4')[0])
    assert min(abs(actual - near), abs(actual - far)) < 1e-5

    def render_mask(shader, layers):
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, mask_fbo)
        GL.glUseProgram(shader)
        GL.glUniform1i(loc(shader, 'u_ScreenDepthMap'), 0)
        GL.glUniform1i(loc(shader, 'u_ShadowMap'), 1)
        GL.glUniform1i(loc(shader, 'u_ScreenImageMap'), 2)
        GL.glUniform4f(loc(shader, 'u_ViewInfo'), 100, 100, layers, 0)
        GL.glUniform3f(loc(shader, 'u_ViewOrigin'), 0, 0, -0.4)
        GL.glUniformMatrix4fv(loc(shader, 'u_ShadowMvp'), 1, False, identity)
        draw(shader)
        return np.asarray([sample(part*i + 8) for i in range(4)])

    for resolved_side in (actual, far if abs(actual - near) < 1e-5 else near):
        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, resolved)
        patch = np.full((height, part), resolved_side, dtype='f4')
        GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 2*part, 0, part, height,
                           GL.GL_DEPTH_COMPONENT, GL.GL_FLOAT, patch)
        legacy = render_mask(stock, 0)
        assert np.array_equal(render_mask(layered, 0), legacy)
        with_layers = render_mask(layered, samples)
        assert np.array_equal(with_layers[[0, 1, 3]], legacy[[0, 1, 3]])
        assert np.array_equal(with_layers[:, 0], legacy[:, 0])
        near_lit = abs(resolved_side - near) < 1e-5
        assert with_layers[2, 3] // 64 == (2 if near_lit else 1)
        assert tuple(with_layers[2, :2]) == ((255, 0) if near_lit else (0, 255))
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, result_fbo)
        GL.glUseProgram(consumer)
        GL.glUniform1i(loc(consumer, 'u_ShadowMap'), 5)
        for receiver, expected in ((near, 255), (far, 0)):
            GL.glUniform1f(loc(consumer, 'u_ReceiverDepth'), receiver)
            GL.glUniform4f(loc(consumer, 'u_ViewInfo'), 100, 0, 0, 0)
            draw(consumer)
            assert sample(2*part+8)[0] == legacy[2, 0]
            GL.glUniform4f(loc(consumer, 'u_ViewInfo'), 100, 1, 0, 0)
            draw(consumer)
            assert sample(2*part+8)[0] == expected
        print(f'{samples}x MSAA, resolved depth {resolved_side:.3f}: '
              'both receivers select their own visibility, smooth plane stays unchanged')
    GL.glDeleteFramebuffers(1, [msaa_fbo])
    GL.glDeleteTextures([msaa])
assert GL.glGetError() == GL.GL_NO_ERROR
