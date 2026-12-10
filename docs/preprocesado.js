// Redimensionado bicúbico idéntico al de Pillow (Image.resize), con el que se usa el modelo en Python.
const N = 224;
const cubic = x => { const a = -0.5; x = Math.abs(x); return x < 1 ? ((a + 2) * x - (a + 3)) * x * x + 1 : x < 2 ? (((x - 5) * x + 8) * x - 4) * a : 0; };
function coefs(src) {
  const scale = src / N, f = Math.max(scale, 1), sup = 2 * f, out = [];
  for (let i = 0; i < N; i++) {
    const c = (i + 0.5) * scale, lo = Math.max(0, Math.trunc(c - sup + 0.5)), hi = Math.min(src, Math.trunc(c + sup + 0.5));
    const k = []; let s = 0;
    for (let x = lo; x < hi; x++) { const w = cubic((x - c + 0.5) / f); k.push(w); s += w; }
    out.push([lo, k.map(w => w / s)]);
  }
  return out;
}
const u8 = v => v < 0 ? 0 : v > 255 ? 255 : Math.floor(v + 0.5);
export function preprocess(rgba, w, h) {
  const cx = coefs(w), cy = coefs(h), mid = new Uint8Array(N * h * 3), out = new Float32Array(N * N * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < N; x++) { const [lo, k] = cx[x]; for (let c = 0; c < 3; c++) { let s = 0; for (let j = 0; j < k.length; j++) s += rgba[(y * w + lo + j) * 4 + c] * k[j]; mid[(y * N + x) * 3 + c] = u8(s); } }
  for (let y = 0; y < N; y++) { const [lo, k] = cy[y]; for (let x = 0; x < N; x++) for (let c = 0; c < 3; c++) { let s = 0; for (let j = 0; j < k.length; j++) s += mid[((lo + j) * N + x) * 3 + c] * k[j]; out[(y * N + x) * 3 + c] = u8(s) / 255; } }
  return out;
}
