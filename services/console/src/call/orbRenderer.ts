import noiseUrl from "./orb-noise.png";

// The voice orb's WebGL renderer. The shader is the ElevenLabs Conversational AI
// widget orb (github.com/elevenlabs/packages, convai-widget-core/src/orb/OrbShader.frag,
// MIT licence) with its noise texture (orb-noise.png). Ported from our CRM's VoiceOrb:
// a light tint of the orb colour instead of white at the top of the ramp, gently wavy
// streaks, and a light blur so the streaks read soft.
//
// Browsers allow only ~16 WebGL contexts per page, so every orb is drawn by one hidden
// canvas and copied into its own 2D canvas. Moving orbs share one animation frame loop.

const VERT = `#version 300 es
in vec2 aPos;
out vec2 vUv;
void main() {
  vUv = aPos * 0.5 + 0.5;
  gl_Position = vec4(aPos, 0.0, 1.0);
}`;

const FRAG = `#version 300 es
precision highp float;

uniform float uTime;
uniform float uOffsets[7];
uniform vec3 uColor1;
uniform vec3 uColor2;
uniform vec3 uLight;
uniform float uScale;
uniform float uWave;
uniform sampler2D uPerlinTexture;

in vec2 vUv;
out vec4 outColor;

const float PI = 3.14159265358979323846;

bool drawOval(vec2 polarUv, vec2 polarCenter, float a, float b, bool reverseGradient, float softness, out vec4 color) {
  vec2 p = polarUv - polarCenter;
  float oval = (p.x * p.x) / (a * a) + (p.y * p.y) / (b * b);
  float edge = smoothstep(1.0, 1.0 - softness, oval);
  if (edge > 0.0) {
    float gradient = reverseGradient ? (1.0 - (p.x / a + 1.0) / 2.0) : ((p.x / a + 1.0) / 2.0);
    color = vec4(vec3(gradient), 0.8 * edge);
    return true;
  }
  return false;
}

vec3 colorRamp(float grayscale, vec3 color1, vec3 color2, vec3 color3, vec3 color4) {
  if (grayscale < 0.33) return mix(color1, color2, grayscale * 3.0);
  if (grayscale < 0.66) return mix(color2, color3, (grayscale - 0.33) * 3.0);
  return mix(color3, color4, (grayscale - 0.66) * 3.0);
}

vec2 hash2(vec2 p) {
  return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453);
}

float noise2D(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float n = mix(
    mix(dot(hash2(i + vec2(0.0, 0.0)), f - vec2(0.0, 0.0)), dot(hash2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0)), u.x),
    mix(dot(hash2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0)), dot(hash2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0)), u.x),
    u.y
  );
  return 0.5 + 0.5 * n;
}

float sharpRing(vec2 uv, float theta, float time) {
  vec2 noiseCoord = vec2(theta / (2.0 * PI), time * 0.1) * 5.0;
  float noise = (noise2D(noiseCoord) - 0.5) * 4.0;
  return 1.0 + noise * 0.5 * 1.5;
}

float smoothRing(vec2 uv, float time) {
  float angle = atan(uv.y, uv.x);
  if (angle < 0.0) angle += 2.0 * PI;
  vec2 noiseCoord = vec2(angle / (2.0 * PI), time * 0.1) * 6.0;
  float noise = (noise2D(noiseCoord) - 0.5) * 8.0;
  return 0.9 + noise * 0.3;
}

void main() {
  vec2 uv = (vUv * 2.0 - 1.0) * uScale;
  float radius = length(uv);
  float theta = atan(uv.y, uv.x);
  if (theta < 0.0) theta += 2.0 * PI;

  vec3 decomposed = vec3(
    theta / (2.0 * PI),
    mod(theta / (2.0 * PI) + 0.5, 1.0) + 1.0,
    abs(theta / PI - 1.0)
  );
  float bend = mix(
    texture(uPerlinTexture, vec2(radius * 0.35 + uTime * 0.02, decomposed.x / 2.0)).r,
    texture(uPerlinTexture, vec2(radius * 0.35 + uTime * 0.02, decomposed.y / 2.0)).r,
    decomposed.z
  ) - 0.5;
  float wave = sin(radius * 3.6 + theta * 3.0 + uOffsets[0]) * uWave + bend * 0.15;
  float waveTheta = mod(theta + wave * smoothstep(0.05, 0.35, radius), 2.0 * PI);

  vec4 color = vec4(1.0);
  float originalCenters[7] = float[7](0.0, 0.5 * PI, 1.0 * PI, 1.5 * PI, 2.0 * PI, 2.5 * PI, 3.0 * PI);
  float centers[7];
  for (int i = 0; i < 7; i++) {
    centers[i] = originalCenters[i] + 0.5 * sin(uTime / 20.0 + uOffsets[i]);
  }

  vec4 ovalColor;
  for (int i = 0; i < 7; i++) {
    float noise = texture(uPerlinTexture, vec2(mod(centers[i] + uTime * 0.05, 1.0), 0.5)).r;
    float a = noise * 1.5;
    float b = noise * 4.5;
    bool reverseGradient = (i % 2 == 1);
    float distTheta = abs(waveTheta - centers[i]);
    if (distTheta > PI) distTheta = 2.0 * PI - distTheta;
    if (drawOval(vec2(distTheta, radius), vec2(0.0), a, b, reverseGradient, 0.4, ovalColor)) {
      color.rgb = mix(color.rgb, ovalColor.rgb, ovalColor.a);
      color.a = max(color.a, ovalColor.a);
    }
  }

  float ringRadius1 = sharpRing(uv, theta, uTime);
  float ringRadius2 = smoothRing(uv, uTime);
  float ringAlpha1 = (radius >= ringRadius1) ? 0.3 : 0.0;
  float ringAlpha2 = smoothstep(ringRadius2 - 0.05, ringRadius2 + 0.05, radius) * 0.25;
  float totalRingAlpha = max(ringAlpha1, ringAlpha2);
  color.rgb = 1.0 - (1.0 - color.rgb) * (1.0 - vec3(1.0) * totalRingAlpha);

  color.rgb = colorRamp(color.r, vec3(0.0), uColor1, uColor2, uLight);
  outColor = color;
}`;

const UNIFORMS = ["uTime", "uOffsets", "uColor1", "uColor2", "uLight", "uScale", "uWave", "uPerlinTexture"] as const;
type Uniform = (typeof UNIFORMS)[number];

export type OrbFrame = { time: number; offsets: Float32Array; color1: string; color2: string };

export type OrbRenderer = {
  /** Draw one orb into a 2D context of w x h device pixels. False until the texture is ready. */
  draw(ctx: CanvasRenderingContext2D, w: number, h: number, u: OrbFrame): boolean;
  /** Called when every orb should redraw (texture loaded, context restored). */
  subscribe(fn: () => void): () => void;
  /** Run fn(dt) every frame until the returned stop() is called. */
  animate(fn: (dt: number) => void): () => void;
};

// The widget converts hex colours to linear (pow 2.2) and writes them out unconverted.
const linearCache = new Map<string, number[]>();
const hexToLinear = (hex: string) => {
  let v = linearCache.get(hex);
  if (v) return v;
  const n = hex.replace("#", "");
  const full = n.length === 3 ? [...n].map((c) => c + c).join("") : n;
  v = [0, 2, 4].map((i) => Math.pow(parseInt(full.slice(i, i + 2), 16) / 255, 2.2));
  linearCache.set(hex, v);
  return v;
};

const WAVE = 0.24; // how far each streak bows (radians)
const BLUR_RATIO = 0.018; // blur radius as a share of the orb's width
const LIGHT_MIX = 0.6; // light tint of colour 2 replaces the ramp's white
const lightTint = (hex: string) => hexToLinear(hex).map((c) => c + (1 - c) * LIGHT_MIX);

function createRenderer(canvas: HTMLCanvasElement, gl: WebGL2RenderingContext): OrbRenderer | null {
  const subscribers = new Set<() => void>();
  const loops = new Set<(dt: number) => void>();
  let prog: WebGLProgram | null = null;
  let vao: WebGLVertexArrayObject | null = null;
  let tex: WebGLTexture | null = null;
  let image: HTMLImageElement | null = null;
  let lost = false;
  let loc = {} as Record<Uniform, WebGLUniformLocation | null>;
  let rafId = 0;
  let lastTs = 0;

  const notify = () => subscribers.forEach((fn) => fn());

  const compile = (type: number, src: string) => {
    const sh = gl.createShader(type);
    if (!sh) return null;
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      console.warn("VoiceOrb shader:", gl.getShaderInfoLog(sh));
      gl.deleteShader(sh);
      return null;
    }
    return sh;
  };

  const uploadTexture = () => {
    if (!image) return;
    tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  };

  const setup = () => {
    const vs = compile(gl.VERTEX_SHADER, VERT);
    const fs = compile(gl.FRAGMENT_SHADER, FRAG);
    const p = vs && fs ? gl.createProgram() : null;
    if (!vs || !fs || !p) return false;
    gl.attachShader(p, vs);
    gl.attachShader(p, fs);
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      console.warn("VoiceOrb program:", gl.getProgramInfoLog(p));
      return false;
    }
    prog = p;
    loc = Object.fromEntries(UNIFORMS.map((u) => [u, gl.getUniformLocation(p, u)])) as typeof loc;
    vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const aPos = gl.getAttribLocation(p, "aPos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
    uploadTexture();
    return true;
  };

  if (!setup()) return null;

  const img = new Image();
  img.decoding = "async";
  img.onload = () => {
    image = img;
    if (!lost && prog) {
      uploadTexture();
      notify();
    }
  };
  img.src = noiseUrl;

  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    lost = true;
    prog = null;
    tex = null;
  });
  canvas.addEventListener("webglcontextrestored", () => {
    lost = false;
    if (setup()) notify();
  });

  const tick = (ts: number) => {
    const dt = lastTs ? Math.min(0.1, (ts - lastTs) / 1000) : 1 / 60;
    lastTs = ts;
    loops.forEach((fn) => fn(dt));
    if (loops.size) {
      rafId = requestAnimationFrame(tick);
    } else {
      rafId = 0;
      lastTs = 0;
    }
  };

  return {
    draw(ctx, w, h, u) {
      if (lost || !prog || !tex || !w || !h) return false;
      const blur = Math.max(0.6, w * BLUR_RATIO);
      const pad = Math.ceil(blur * 2);
      const size = w + pad * 2;
      if (canvas.width < size || canvas.height < size) {
        canvas.width = Math.max(canvas.width, size);
        canvas.height = Math.max(canvas.height, size);
      }
      gl.viewport(0, 0, size, size);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.useProgram(prog);
      gl.bindVertexArray(vao);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.uniform1i(loc.uPerlinTexture, 0);
      gl.uniform1f(loc.uTime, u.time);
      gl.uniform1fv(loc.uOffsets, u.offsets);
      gl.uniform3fv(loc.uColor1, hexToLinear(u.color1));
      gl.uniform3fv(loc.uColor2, hexToLinear(u.color2));
      gl.uniform3fv(loc.uLight, lightTint(u.color2));
      gl.uniform1f(loc.uScale, size / w);
      gl.uniform1f(loc.uWave, WAVE);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      ctx.save();
      ctx.clearRect(0, 0, w, h);
      ctx.filter = `blur(${blur}px)`;
      // GL's origin is bottom-left, so the viewport is the canvas's bottom strip.
      ctx.drawImage(canvas, 0, canvas.height - size, size, size, -pad, -pad, size, size);
      ctx.filter = "none";
      ctx.globalCompositeOperation = "destination-in";
      ctx.beginPath();
      ctx.arc(w / 2, h / 2, Math.min(w, h) / 2, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      return true;
    },
    subscribe(fn) {
      subscribers.add(fn);
      return () => void subscribers.delete(fn);
    },
    animate(fn) {
      loops.add(fn);
      if (!rafId) rafId = requestAnimationFrame(tick);
      return () => void loops.delete(fn);
    },
  };
}

let renderer: OrbRenderer | null | undefined; // undefined: not tried; null: no WebGL2

export function getOrbRenderer(): OrbRenderer | null {
  if (renderer !== undefined) return renderer;
  renderer = null;
  if (typeof document === "undefined") return renderer;
  try {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true });
    if (gl) renderer = createRenderer(canvas, gl);
  } catch {
    renderer = null;
  }
  return renderer;
}

/** The widget seeds each orb's oval offsets with splitmix32. */
export function splitmix32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x9e3779b9) | 0;
    let t = a ^ (a >>> 16);
    t = Math.imul(t, 0x21f0aaad);
    t = t ^ (t >>> 15);
    t = Math.imul(t, 0x735a2d97);
    return ((t ^ (t >>> 15)) >>> 0) / 4294967296;
  };
}
