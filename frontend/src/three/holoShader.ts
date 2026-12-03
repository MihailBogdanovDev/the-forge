import { AdditiveBlending, Color, DoubleSide, ShaderMaterial } from 'three'

export const vertex = /* glsl */ `
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  varying vec3 vWorld;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vNormalV = normalize(normalMatrix * normal);
    vViewDir = normalize(-mv.xyz);
    vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
    gl_Position = projectionMatrix * mv;
  }
`

export const fragment = /* glsl */ `
  uniform vec3 uColor;
  uniform float uTime;
  uniform float uHighlight;
  uniform float uAlpha;
  uniform float uDim;
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  varying vec3 vWorld;
  void main() {
    vec3 n = normalize(vNormalV);
    if (!gl_FrontFacing) n = -n;
    float fres = pow(1.0 - clamp(abs(dot(n, normalize(vViewDir))), 0.0, 1.0), 2.4);
    // fine scanlines in world space, drifting upwards
    float lines = smoothstep(0.55, 1.0, sin(vWorld.y * 260.0 - uTime * 2.2));
    // one wide bright band sweeping over the object
    float band = smoothstep(0.0, 1.0, 1.0 - abs(fract(vWorld.y * 0.35 - uTime * 0.12) - 0.5) * 9.0);
    float flicker = 0.96 + 0.04 * sin(uTime * 23.0 + vWorld.x * 40.0);
    float glow = fres * 1.6 + lines * 0.22 + band * 0.35 + uHighlight * 0.9;
    float alpha = (uAlpha + fres * 0.65 + lines * 0.07 + band * 0.12 + uHighlight * 0.3) * (1.0 - uDim * 0.65);
    vec3 col = uColor * (0.5 + glow) * flicker;
    col = mix(col, vec3(1.0), clamp(uHighlight * 0.25 + fres * 0.18, 0.0, 0.6));
    gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.95));
  }
`


/** Plain three ShaderMaterial with the hologram shader (no drei, usable in tests). */
export function makeHoloMaterial(color: string, alpha: number, highlight = 0, dim = 0): ShaderMaterial {
  const m = new ShaderMaterial({
    uniforms: {
      uColor: { value: new Color(color) },
      uTime: { value: 0 },
      uHighlight: { value: highlight },
      uAlpha: { value: alpha },
      uDim: { value: dim },
    },
    vertexShader: vertex,
    fragmentShader: fragment,
  })
  m.transparent = true
  m.depthWrite = false
  m.side = DoubleSide
  m.blending = AdditiveBlending
  m.toneMapped = false
  return m
}
