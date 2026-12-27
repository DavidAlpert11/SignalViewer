/* The attitude view's vehicles as the map has them (owner, 2026-12-27): the same 3D models, each in its object's colour, turned about one
   centre. A small renderer of its own - the map's CesiumJS is megabytes, and nothing here moves. The reference is solid; the others are drawn
   over it half see-through, so a difference of a degree is seen and none hides another. No WebGL 2: the drawn outlines stay (AttitudeChart). */
import type { V3 } from "./attitude";

export interface GlItem { model: string; color: string; ref: boolean; /** the body's axes (forward, right, down) in north, east, down: a turned x, y and z */ axes: [V3, V3, V3] }
interface Mesh { vao: WebGLVertexArrayObject; n: number }
interface Raw { data: Float32Array; index: Uint32Array }

/** A .glb as one list of triangles in body axes (x forward, y right, z down), 2.4 long: position, normal, colour, and whether it is an accent. */
export function readGlb(buf: ArrayBuffer): Raw {
  const dv = new DataView(buf), jl = dv.getUint32(12, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl))) as {
    accessors: { bufferView: number; byteOffset?: number; componentType: number; count: number; type: string; normalized?: boolean }[]; bufferViews: { byteOffset?: number; byteStride?: number }[];
    meshes: { primitives: { attributes: Record<string, number>; indices: number; material?: number }[] }[]; materials?: { name?: string; pbrMetallicRoughness?: { baseColorFactor?: number[] } }[];
    nodes: { mesh?: number; translation?: number[]; rotation?: number[]; scale?: number[] }[] };
  const bin = 28 + jl, SIZE: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
  const read = (k: number) => {
    const a = j.accessors[k], v = j.bufferViews[a.bufferView], c = SIZE[a.type], b = ({ 5121: 1, 5123: 2, 5125: 4, 5126: 4 } as Record<number, number>)[a.componentType], step = v.byteStride ?? b * c;
    const at = bin + (v.byteOffset ?? 0) + (a.byteOffset ?? 0), out = new Float32Array(a.count * c), max = a.componentType === 5121 ? 255 : 65535;
    for (let i = 0; i < a.count; i++) for (let q = 0; q < c; q++) {
      const p = at + i * step + q * b, x = a.componentType === 5126 ? dv.getFloat32(p, true) : a.componentType === 5125 ? dv.getUint32(p, true) : a.componentType === 5123 ? dv.getUint16(p, true) : dv.getUint8(p);
      out[i * c + q] = a.normalized ? x / max : x;
    }
    return { out, c, n: a.count };
  };
  const turn = (q: number[] | undefined, x: number, y: number, z: number): V3 => {
    if (!q) return [x, y, z];
    const [a, b, c, w] = q, tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
    return [x + w * tx + b * tz - c * ty, y + w * ty + c * tx - a * tz, z + w * tz + a * ty - b * tx];
  };
  const data: number[] = [], index: number[] = [];
  for (const node of j.nodes) for (const p of node.mesh === undefined ? [] : j.meshes[node.mesh].primitives) {
    const pos = read(p.attributes.POSITION), nor = p.attributes.NORMAL === undefined ? null : read(p.attributes.NORMAL), shade = p.attributes.COLOR_0 === undefined ? null : read(p.attributes.COLOR_0);
    const m = j.materials?.[p.material ?? -1], base = m?.pbrMetallicRoughness?.baseColorFactor ?? [0.7, 0.7, 0.7, 1], first = data.length / 10, s = node.scale ?? [1, 1, 1], o = node.translation ?? [0, 0, 0];
    for (let i = 0; i < pos.n; i++) {
      const v = turn(node.rotation, pos.out[i * 3] * s[0], pos.out[i * 3 + 1] * s[1], pos.out[i * 3 + 2] * s[2]), q = nor ? turn(node.rotation, nor.out[i * 3], nor.out[i * 3 + 1], nor.out[i * 3 + 2]) : [0, 1, 0], k = shade ? shade.out[i * shade.c] : 1;
      // glTF: forward x, up y, right z
      data.push(v[0] + o[0], v[2] + o[2], -(v[1] + o[1]), q[0], q[2], -q[1], base[0] * k, base[1] * k, base[2] * k, m?.name === "accent" ? 1 : 0);
    }
    for (const x of read(p.indices).out) index.push(first + x);
  }
  // about the middle of its length and width, one size for every kind
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < data.length; i += 10) for (let q = 0; q < 3; q++) { lo[q] = Math.min(lo[q], data[i + q]); hi[q] = Math.max(hi[q], data[i + q]); }
  const k = 2.4 / Math.max(hi[0] - lo[0], hi[1] - lo[1], 1e-9);
  for (let i = 0; i < data.length; i += 10) for (let q = 0; q < 3; q++) data[i + q] = (data[i + q] - (lo[q] + hi[q]) / 2) * k;
  return { data: Float32Array.from(data), index: Uint32Array.from(index) };
}

const files = new Map<string, Promise<Raw>>();
const VS = `#version 300 es
in vec3 p; in vec3 n; in vec3 c; in float a; uniform mat3 u_body, u_cam; uniform vec2 u_scale; out vec3 v_n, v_c; out float v_a, v_up;
void main() { vec3 w = u_body * p, q = u_cam * w; vec3 wn = u_body * n; v_n = u_cam * wn; v_up = -wn.z; v_c = c; v_a = a; gl_Position = vec4(q.x * u_scale.x, q.y * u_scale.y, q.z * 0.2, 1.0); }`;
const FS = `#version 300 es
precision highp float; in vec3 v_n, v_c; in float v_a, v_up; uniform vec3 u_color; uniform float u_alpha, u_all; out vec4 o;
void main() { vec3 n = normalize(v_n); if (n.z > 0.0) n = -n;
  vec3 base = mix(v_c, u_color, max(v_a, u_all));
  float sky = 0.5 + 0.5 * v_up, sun = max(0.0, dot(n, normalize(vec3(-0.45, 0.7, -0.6)))), edge = pow(1.0 - min(1.0, -n.z), 3.0);
  vec3 lit = base * (0.30 + 0.45 * sky + 0.75 * sun) + vec3(0.07) * edge;
  o = vec4(pow(min(lit, vec3(1.0)), vec3(1.0 / 2.2)) * u_alpha, u_alpha); }`;

export class AttitudeGl {
  private meshes = new Map<string, Mesh | null>();
  private gl: WebGL2RenderingContext;
  private prog: WebGLProgram;
  private constructor(gl: WebGL2RenderingContext, prog: WebGLProgram) { this.gl = gl; this.prog = prog; }
  /** null: no WebGL 2 here. */
  static on(canvas: HTMLCanvasElement): AttitudeGl | null {
    const gl = canvas.getContext("webgl2", { alpha: true, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: true });
    const prog = gl?.createProgram();
    if (!gl || !prog) return null;
    for (const [kind, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]] as const) { const s = gl.createShader(kind)!; gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); }
    ["p", "n", "c", "a"].forEach((x, i) => gl.bindAttribLocation(prog, i, x));
    gl.linkProgram(prog);
    return gl.getProgramParameter(prog, gl.LINK_STATUS) ? new AttitudeGl(gl, prog) : null;
  }
  /** The model of that address, once it is read (`then`: draw again); null when it cannot be. */
  mesh(url: string, then: () => void): Mesh | null {
    const have = this.meshes.get(url);
    if (have !== undefined) return have;
    this.meshes.set(url, null);
    let file = files.get(url);
    if (!file) files.set(url, file = fetch(url).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer(); }).then(readGlb));
    file.then(({ data, index }) => {
      const gl = this.gl;
      if (gl.isContextLost()) return;
      const vao = gl.createVertexArray()!;
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      [[3, 0], [3, 12], [3, 24], [1, 36]].forEach(([n, at], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 40, at); });
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      this.meshes.set(url, { vao, n: index.length });
      then();
    }).catch(() => { files.delete(url); });
    return null;
  }
  /** Draws them; `cam`: the screen's right and up and the way into it, in north, east, down; `scale`: pixels for one unit. Returns which were drawn. */
  draw(items: GlItem[], cam: [V3, V3, V3], scale: number, w: number, h: number, then: () => void): boolean[] {
    const gl = this.gl, at = (n: string) => gl.getUniformLocation(this.prog, n);
    gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.useProgram(this.prog); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    gl.uniformMatrix3fv(at("u_cam"), false, [0, 1, 2].flatMap((k) => [cam[0][k], cam[1][k], cam[2][k]]));
    gl.uniform2f(at("u_scale"), (2 * scale) / w, (2 * scale) / h);
    const done = items.map(() => false);
    for (const i of items.map((_, k) => k).sort((a, b) => Number(items[b].ref) - Number(items[a].ref))) {
      const it = items[i], m = this.mesh(it.model, then);
      if (!m) continue;
      gl.bindVertexArray(m.vao);
      gl.uniformMatrix3fv(at("u_body"), false, it.axes.flat());
      gl.uniform3f(at("u_color"), ...linear(it.color));
      gl.uniform1f(at("u_all"), it.ref ? 0 : 0.6);
      gl.uniform1f(at("u_alpha"), it.ref || items.length === 1 ? 1 : 0.55);
      if (!it.ref) {      // its nearest surface alone, over what is there: one veil of colour, not the sum of its insides
        gl.clear(gl.DEPTH_BUFFER_BIT); gl.colorMask(false, false, false, false); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0); gl.colorMask(true, true, true, true);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      }
      gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0);
      gl.disable(gl.BLEND);
      done[i] = true;
    }
    gl.bindVertexArray(null);
    return done;
  }
  /** A browser keeps 16 contexts: this one is given back with the view. */
  dispose() { this.gl.getExtension("WEBGL_lose_context")?.loseContext(); }
}

function linear(css: string): V3 {
  const m = /^#?([0-9a-f]{6})/i.exec(css), v = m ? parseInt(m[1], 16) : 0x888888;
  return [(v >> 16) & 255, (v >> 8) & 255, v & 255].map((x) => (x / 255) ** 2.2) as V3;
}
