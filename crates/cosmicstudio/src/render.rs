//! Software renderer for the star portraits: boiling photospheres, cut-away
//! interiors, planetary nebulae, supernova shells, pulsars and a ray-traced
//! black hole. Pure CPU, multi-threaded, no graphics driver needed.

use crate::phase::blackbody_rgb;

/// What sits in the middle of the frame.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Body {
    Star,
    WhiteDwarf,
    NeutronStar,
    BlackHole,
    Nothing,
}

/// A layer of the cut-away interior, listed from the surface inwards.
#[derive(Clone, Copy, Debug)]
pub struct Layer {
    /// Outer radius as a fraction of the stellar radius.
    pub outer: f32,
    /// sRGB colour.
    pub rgb: [f32; 3],
    /// Convective layers are drawn with rolling cells.
    pub convective: bool,
}

#[derive(Clone, Debug)]
pub struct Scene {
    pub width: usize,
    pub height: usize,
    pub cx: f32,
    pub cy: f32,
    /// Radius of the body in pixels.
    pub radius: f32,
    pub body: Body,
    pub teff: f32,
    /// Granulation cells across the disc (few for giants, many for dwarfs).
    pub cells: f32,
    /// Temperature contrast of the granulation (0 … 0.3).
    pub contrast: f32,
    /// Starspot coverage 0 … 1.
    pub spots: f32,
    pub time: f32,
    /// Cut-away layers; empty draws the intact star.
    pub layers: Vec<Layer>,
    /// Planetary nebula progress 0 … 1, negative for none.
    pub nebula: f32,
    /// Supernova progress 0 … 1, negative for none.
    pub nova: f32,
    /// Brightness of the nebula or supernova remnant, 0 … 1 (gas thins out and fades).
    pub gas: f32,
}

impl Default for Scene {
    fn default() -> Self {
        Scene {
            width: 256,
            height: 256,
            cx: 128.0,
            cy: 128.0,
            radius: 80.0,
            body: Body::Star,
            teff: 5772.0,
            cells: 14.0,
            contrast: 0.12,
            spots: 0.0,
            time: 0.0,
            layers: Vec::new(),
            nebula: -1.0,
            nova: -1.0,
            gas: 1.0,
        }
    }
}

type V3 = [f32; 3];

#[inline]
fn dot(a: V3, b: V3) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
#[inline]
fn add(a: V3, b: V3, k: f32) -> V3 {
    [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k]
}
#[inline]
fn scale(a: V3, k: f32) -> V3 {
    [a[0] * k, a[1] * k, a[2] * k]
}
#[inline]
fn cross(a: V3, b: V3) -> V3 {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}
#[inline]
fn norm(a: V3) -> V3 {
    scale(a, 1.0 / dot(a, a).sqrt().max(1e-9))
}
#[inline]
fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

#[inline]
fn hash(x: i32, y: i32, z: i32) -> u32 {
    let mut h = (x as u32).wrapping_mul(0x8da6_b343) ^ (y as u32).wrapping_mul(0xd816_3841) ^ (z as u32).wrapping_mul(0xcb1a_b31f);
    h ^= h >> 13;
    h = h.wrapping_mul(0x5bd1_e995);
    h ^ (h >> 15)
}
#[inline]
fn unit(h: u32) -> f32 {
    (h & 0xffff) as f32 / 65535.0
}

/// Value noise in 0 … 1.
fn noise(p: V3) -> f32 {
    let f = [p[0].floor(), p[1].floor(), p[2].floor()];
    let (i, j, k) = (f[0] as i32, f[1] as i32, f[2] as i32);
    let s = |t: f32| t * t * (3.0 - 2.0 * t);
    let (u, v, w) = (s(p[0] - f[0]), s(p[1] - f[1]), s(p[2] - f[2]));
    let l = |a: f32, b: f32, t: f32| a + (b - a) * t;
    let c = |a, b, c| unit(hash(i + a, j + b, k + c));
    l(
        l(l(c(0, 0, 0), c(1, 0, 0), u), l(c(0, 1, 0), c(1, 1, 0), u), v),
        l(l(c(0, 0, 1), c(1, 0, 1), u), l(c(0, 1, 1), c(1, 1, 1), u), v),
        w,
    )
}

fn fbm(mut p: V3, oct: u32) -> f32 {
    let (mut a, mut s, mut n) = (0.5, 0.0, 0.0);
    for _ in 0..oct {
        s += a * noise(p);
        n += a;
        a *= 0.5;
        p = [p[0] * 2.03 + 11.7, p[1] * 2.03 + 3.1, p[2] * 2.03 + 7.9];
    }
    s / n
}

/// Animated cellular noise: (distance to the nearest, second nearest) cell centre.
fn cellular(p: V3, t: f32) -> (f32, f32) {
    // The 8 cells around the nearest corner contain the closest points.
    let b = [(p[0] - 0.5).floor(), (p[1] - 0.5).floor(), (p[2] - 0.5).floor()];
    let (mut d1, mut d2) = (9.0f32, 9.0f32);
    for c in 0..8 {
        let o = [(c & 1) as f32, ((c >> 1) & 1) as f32, ((c >> 2) & 1) as f32];
        let q = [b[0] + o[0], b[1] + o[1], b[2] + o[2]];
        let h = hash(q[0] as i32, q[1] as i32, q[2] as i32);
        let w = |s: u32, r: f32| 0.5 + 0.28 * tri(t * r + unit(h.rotate_left(s)));
        let d = [q[0] + w(0, 0.9) - p[0], q[1] + w(7, 1.1) - p[1], q[2] + w(19, 1.0) - p[2]];
        let d = dot(d, d);
        if d < d1 {
            d2 = d1;
            d1 = d;
        } else if d < d2 {
            d2 = d;
        }
    }
    (d1.sqrt(), d2.sqrt())
}
/// Cheap periodic −1 … 1 wave.
#[inline]
fn tri(x: f32) -> f32 {
    let f = x - x.floor();
    let s = 4.0 * (f - 0.5).abs() - 1.0;
    s * (1.5 - 0.5 * s * s)
}

#[inline]
fn lin(c: f32) -> f32 {
    c * c * (0.305 * c + 0.682) + 0.0125 * c
}

/// Linear-light blackbody colours on a log grid, slightly saturated so that
/// neighbouring spectral types can be told apart on a dark screen.
struct Ramp([V3; 128]);
impl Ramp {
    fn new() -> Self {
        let mut r = [[0.0; 3]; 128];
        for (i, c) in r.iter_mut().enumerate() {
            let t = 1000.0 * 40f64.powf(i as f64 / 127.0);
            let (a, b, d) = blackbody_rgb(t);
            let v = [lin(a as f32 / 255.0), lin(b as f32 / 255.0), lin(d as f32 / 255.0)];
            let m = v[0].max(v[1]).max(v[2]);
            *c = [(v[0] / m).powf(1.7), (v[1] / m).powf(1.7), (v[2] / m).powf(1.7)];
        }
        Ramp(r)
    }
    #[inline]
    fn at(&self, t: f32) -> V3 {
        let x = ((t / 1000.0).max(1.0).ln() / 40f32.ln() * 127.0).clamp(0.0, 126.99);
        let i = x as usize;
        let f = x - i as f32;
        let (a, b) = (self.0[i], self.0[i + 1]);
        [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f]
    }
}

struct Ctx<'a> {
    s: &'a Scene,
    ramp: Ramp,
    /// Object-space basis: right, up, towards the viewer.
    right: V3,
    up: V3,
    fwd: V3,
}

/// Render to premultiplied BGRA bytes (`QImage.Format_ARGB32_Premultiplied`, little endian).
pub fn render(s: &Scene) -> Vec<u8> {
    let (w, h) = (s.width.clamp(1, 8192), s.height.clamp(1, 8192));
    let mut buf = vec![0u8; w * h * 4];
    let cut = !s.layers.is_empty();
    let fwd = if cut {
        norm([0.50, 0.52, 1.0])
    } else {
        let a = s.time * 0.045;
        norm([a.sin(), 0.22, a.cos()])
    };
    let right = norm(cross([0.0, 1.0, 0.0], fwd));
    let up = cross(fwd, right);
    let ctx = Ctx { s, ramp: Ramp::new(), right, up, fwd };
    let rows = |y0: usize, chunk: &mut [u8]| {
        for (r, line) in chunk.chunks_mut(w * 4).enumerate() {
            for (x, px) in line.chunks_mut(4).enumerate() {
                let (c, a) = ctx.pixel(x as f32 + 0.5, (y0 + r) as f32 + 0.5);
                let m = |v: f32| {
                    let v = (1.0 - (-v.max(0.0) * 1.35).exp()).min(1.0);
                    (v.powf(1.0 / 2.2) * 255.0) as u8
                };
                let o = [m(c[2]), m(c[1]), m(c[0])];
                px[..3].copy_from_slice(&o);
                px[3] = ((a * 255.0) as u8).max(o[0]).max(o[1]).max(o[2]);
            }
        }
    };
    #[cfg(not(target_arch = "wasm32"))]
    {
        let n = std::thread::available_parallelism().map_or(4, |n| n.get()).min(12);
        // Small interleaved bands keep the threads evenly loaded.
        let band = (h / (n * 4)).max(8);
        let jobs = std::sync::Mutex::new(buf.chunks_mut(band * w * 4).enumerate());
        std::thread::scope(|sc| {
            for _ in 0..n {
                sc.spawn(|| loop {
                    let job = jobs.lock().unwrap().next();
                    match job {
                        Some((i, chunk)) => rows(i * band, chunk),
                        None => break,
                    }
                });
            }
        });
    }
    #[cfg(target_arch = "wasm32")]
    rows(0, &mut buf);
    buf
}

impl Ctx<'_> {
    fn pixel(&self, px: f32, py: f32) -> (V3, f32) {
        let s = self.s;
        let x = (px - s.cx) / s.radius;
        let y = (s.cy - py) / s.radius;
        let (mut c, a) = match s.body {
            Body::Star => self.star(x, y),
            Body::WhiteDwarf => self.dwarf(x, y),
            Body::NeutronStar => self.pulsar(x, y),
            Body::BlackHole => self.black_hole(x, y),
            Body::Nothing => ([0.0; 3], 0.0),
        };
        let size = s.width.min(s.height) as f32;
        let (u, v) = ((px - s.cx) / size, (s.cy - py) / size);
        // Gas thins out before it reaches the edge of the picture.
        let gas = s.gas * (1.0 - smooth(0.33, 0.495, (u * u + v * v).sqrt()));
        if s.nebula >= 0.0 && gas > 0.0 {
            let n = self.nebula(u, v);
            c = add(c, n, (1.0 - a * 0.9) * gas);
        }
        if s.nova >= 0.0 && gas > 0.0 {
            let n = self.nova(u, v);
            c = add(c, n, gas);
        }
        (c, a)
    }

    fn surface(&self, p: V3, mu: f32) -> V3 {
        let s = self.s;
        let t = s.time;
        let f = s.cells;
        // A slow large-scale flow bends the cells so that they never look like a grid.
        let wob = [fbm([p[0] * 2.0, p[1] * 2.0, p[2] * 2.0 + t * 0.03], 2), fbm([p[1] * 2.0 + 9.0, p[2] * 2.0, p[0] * 2.0], 2), 0.5];
        let q = [p[0] * f + wob[0] * 2.2, p[1] * f + wob[1] * 2.2, p[2] * f];
        let (d1, d2) = cellular(q, t * 0.16);
        // Soft, bright cell centres with cooler sinking lanes, plus a finer generation inside them.
        let cell = 1.0 - smooth(0.05, 0.85, d1);
        let lane = smooth(0.0, 0.62, d2 - d1);
        let fine = fbm([q[0] * 1.9 + wob[1] * 3.0, q[1] * 1.9 - wob[0] * 3.0, q[2] * 1.9 + t * 0.22], 3);
        let broad = fbm([p[0] * 1.5 + 4.0 + wob[0], p[1] * 1.5 + wob[1], p[2] * 1.5 - t * 0.02], 3);
        let mut dt = s.contrast * (0.55 * (cell - 0.5) + 0.50 * (lane - 0.55) + 1.15 * (fine - 0.5) + 2.3 * (broad - 0.5));
        if s.spots > 0.0 {
            let lat = 1.0 - smooth(0.25, 0.8, p[1].abs());
            let n = fbm([p[0] * 3.1 + 2.0, p[1] * 3.8, p[2] * 3.1], 3);
            dt -= 0.26 * smooth(0.70 - 0.14 * s.spots, 0.76 - 0.14 * s.spots, n * (0.72 + 0.28 * lat));
        }
        let tl = s.teff * (1.0 + 1.3 * dt) * (0.70 + 0.34 * mu);
        let b = (1.0 + dt).max(0.2).powi(5) * (0.16 + 0.84 * mu.powf(0.75));
        scale(self.ramp.at(tl), 2.1 * b)
    }

    fn glow(&self, x: f32, y: f32, d: f32, strength: f32) -> V3 {
        let s = self.s;
        let e = d - 1.0;
        let (ux, uy) = (x / d, y / d);
        let n = fbm([ux * 3.2, uy * 3.2, s.time * 0.05 + d * 0.5], 3);
        let n2 = fbm([ux * 7.0, uy * 7.0, s.time * 0.04 + e * 2.0], 3);
        let k = strength
            * (0.52 * (-e * 26.0).exp() + 0.20 * (-e * 7.0).exp() * (0.2 + 1.7 * n2) + 0.075 * (-e * 2.0).exp() * (0.3 + 1.4 * n));
        // Fade to nothing inside the frame so that the halo never shows an edge.
        let size = s.width.min(s.height) as f32;
        let edge = 1.0 - smooth(0.24, 0.495, d * s.radius / size);
        scale(self.ramp.at(s.teff * 0.9), k * edge)
    }

    fn star(&self, x: f32, y: f32) -> (V3, f32) {
        let s = self.s;
        let d = (x * x + y * y).sqrt();
        let aa = 1.2 / s.radius;
        if d >= 1.0 + aa {
            return (self.glow(x, y, d, 1.0), 0.0);
        }
        let z = (1.0 - (x * x + y * y)).max(0.0).sqrt();
        let p = add(add(scale(self.right, x), self.up, y), self.fwd, z);
        let mut c = if !s.layers.is_empty() && p[0] > 0.0 && p[1] > 0.0 && p[2] > 0.0 {
            self.inside(p)
        } else {
            self.surface(p, z)
        };
        let cover = 1.0 - smooth(1.0 - aa, 1.0 + aa, d);
        if cover < 1.0 {
            let g = self.glow(x, y, d.max(1.0), 1.0);
            c = add(scale(c, cover), g, 1.0 - cover);
        }
        (c, cover)
    }

    /// Colour seen through the removed octant, entering at surface point `p`.
    fn inside(&self, p: V3) -> V3 {
        let ls = &self.s.layers;
        let f = self.fwd;
        let t_plane = (p[0] / f[0]).min(p[1] / f[1]).min(p[2] / f[2]);
        let q = add(p, f, -t_plane);
        // The innermost layer stays whole, as a ball sitting in the cut.
        let core = ls[ls.len() - 1];
        let b = dot(p, f);
        let disc = b * b - (1.0 - core.outer * core.outer);
        if ls.len() > 1 && disc > 0.0 && b - disc.sqrt() < t_plane {
            let h = add(p, f, -(b - disc.sqrt()));
            let n = scale(h, 1.0 / core.outer);
            let mu = dot(n, f).max(0.0);
            return self.layer_colour(&core, scale(h, 1.0), 0.8 + 2.2 * mu * mu);
        }
        let r = dot(q, q).sqrt();
        let k = ls.iter().rposition(|l| r <= l.outer).unwrap_or(0);
        let l = ls[k];
        let side = if q[0] < 1e-4 {
            0.92
        } else if q[1] < 1e-4 {
            1.0
        } else {
            0.80
        };
        let inner = ls.get(k + 1).map_or(0.0, |l| l.outer);
        let line = smooth(0.0, 0.012, (l.outer - r).abs()) * smooth(0.0, 0.012, r - inner);
        // Hotter towards the centre, with the glow of the core spilling outwards.
        let depth = 0.62 + 0.5 * (1.0 - r);
        let spill = 0.9 * (-(r - core.outer).max(0.0) * 7.0).exp();
        let c = self.layer_colour(&l, q, side * depth * (0.55 + 0.45 * line));
        add(c, [lin(core.rgb[0]), lin(core.rgb[1]), lin(core.rgb[2])], 0.45 * spill * side)
    }

    fn layer_colour(&self, l: &Layer, q: V3, k: f32) -> V3 {
        let t = self.s.time;
        let tex = if l.convective {
            let w = fbm([q[0] * 5.0, q[1] * 5.0 + t * 0.06, q[2] * 5.0], 2) * 2.0;
            let n = fbm([q[0] * 7.0 + w, q[1] * 7.0 - w + t * 0.10, q[2] * 7.0 + w], 3);
            0.45 + 1.15 * smooth(0.30, 0.72, n)
        } else {
            0.92 + 0.16 * noise([q[0] * 26.0, q[1] * 26.0, q[2] * 26.0 + t * 0.4])
        };
        let c = [lin(l.rgb[0]), lin(l.rgb[1]), lin(l.rgb[2])];
        scale(c, 1.05 * k * tex)
    }

    fn dwarf(&self, x: f32, y: f32) -> (V3, f32) {
        let s = self.s;
        let d = (x * x + y * y).sqrt();
        let aa = 1.2 / s.radius;
        let cover = 1.0 - smooth(1.0 - aa, 1.0 + aa, d);
        let col = self.ramp.at(s.teff);
        let z = (1.0 - d * d).max(0.0).sqrt();
        // A cooling dwarf fades; keep it visible but clearly dimmer.
        let k = (s.teff / 9000.0).clamp(0.16, 1.0);
        let e = (d - 1.0).max(0.0);
        let g = k * (0.85 * (-e * 1.5).exp() + 0.16 * (-e * 0.35).exp());
        let size = s.width.min(s.height) as f32;
        let edge = 1.0 - smooth(0.20, 0.49, d * s.radius / size);
        (add(scale(col, cover * k * (0.9 + 1.6 * z)), col, g * edge * (1.0 - cover)), cover)
    }

    fn pulsar(&self, x: f32, y: f32) -> (V3, f32) {
        let s = self.s;
        let d = (x * x + y * y).sqrt().max(1e-3);
        let size = s.width.min(s.height) as f32;
        let edge = 1.0 - smooth(0.20, 0.49, d * s.radius / size);
        // Magnetic axis inclined to the rotation axis, one turn in two seconds.
        let a = s.time * std::f32::consts::PI;
        let axis = norm([0.62 * a.cos(), 1.0, 0.62 * a.sin()]);
        let mut c = [0.0f32; 3];
        let proj = (axis[0] * axis[0] + axis[1] * axis[1]).sqrt();
        let along = (x * axis[0] + y * axis[1]) / proj;
        let off = (x * axis[1] - y * axis[0]).abs() / proj;
        let width = 0.30 + 0.16 * along.abs();
        let facing = 0.65 + 0.35 * axis[2] * along.signum();
        let beam = (-(off / width).powi(2)).exp() * (-along.abs() * 0.055).exp() * smooth(0.2, 1.2, along.abs());
        c = add(c, [0.35, 0.62, 1.0], 0.62 * beam * facing);
        // Dipole field lines r = L sin²θ.
        let cosm = (along / d).clamp(-1.0, 1.0);
        let sin2 = (1.0 - cosm * cosm).max(1e-3);
        for l in [4.0f32, 7.0, 11.5] {
            let k = (-((d - l * sin2) / (0.05 * d + 0.06)).powi(2)).exp();
            c = add(c, [0.30, 0.45, 0.95], 0.13 * k * smooth(1.0, 2.0, d));
        }
        c = add(c, [0.55, 0.75, 1.0], 1.1 * (-(d - 1.0).max(0.0) * 1.3).exp());
        let aa = 1.2 / s.radius;
        let cover = 1.0 - smooth(1.0 - aa, 1.0 + aa, d);
        (add(scale(c, edge * (1.0 - cover)), [1.9, 2.1, 2.3], cover), cover)
    }

    /// Photon paths around a Schwarzschild hole (r_s = 1) with a thin disc.
    fn black_hole(&self, x: f32, y: f32) -> (V3, f32) {
        let s = self.s;
        // `radius` is the apparent shadow radius, 2.6 r_s.
        let (bx, by) = (x * 2.6, y * 2.6);
        if bx * bx + by * by > 15.0 * 15.0 {
            return ([0.0; 3], 0.0);
        }
        let fwd = norm([0.0, 0.16, 1.0]);
        let right = [1.0, 0.0, 0.0];
        let up = cross(fwd, right);
        let mut p = add(add(scale(right, bx), up, by), fwd, 16.0);
        let mut v = scale(fwd, -1.0);
        let l = cross(p, v);
        let h2 = dot(l, l);
        let (mut c, mut through) = ([0.0f32; 3], 1.0f32);
        for _ in 0..170 {
            let r2 = dot(p, p);
            let r = r2.sqrt();
            if r < 1.0 {
                return (c, 1.0);
            }
            if r > 18.0 && dot(p, v) > 0.0 {
                break;
            }
            let dt = (0.10 * r).clamp(0.04, 0.9);
            let k = -1.5 * h2 / (r2 * r2 * r);
            v = add(v, p, k * dt);
            let n = add(p, v, dt);
            if p[1] * n[1] < 0.0 {
                let f = p[1] / (p[1] - n[1]);
                let hit = [p[0] + (n[0] - p[0]) * f, 0.0, p[2] + (n[2] - p[2]) * f];
                let rr = dot(hit, hit).sqrt();
                if rr > 2.6 && rr < 11.0 {
                    let phi = hit[2].atan2(hit[0]);
                    let om = (0.5 / (rr * rr * rr)).sqrt();
                    let ang = phi + om * s.time * 2.6;
                    let tex = fbm([ang.cos() * 2.3 + 5.0, ang.sin() * 2.3, rr * 2.4], 4);
                    let vel = (0.5 / rr).sqrt();
                    let dir = [-hit[2] / rr, 0.0, hit[0] / rr];
                    let dop = (1.0 - 1.5 / rr).max(0.05).sqrt() / (1.0 + vel * dot(dir, norm(v)));
                    let temp = 7600.0 * (3.0 / rr).powf(0.8) * dop;
                    let fade = smooth(2.6, 3.3, rr) * (1.0 - smooth(6.5, 11.0, rr));
                    let e = fade * dop.powi(3) * (3.0 / rr).powf(1.5) * (0.35 + 1.9 * smooth(0.3, 0.75, tex));
                    c = add(c, self.ramp.at(temp), 1.35 * e * through);
                    through *= 1.0 - 0.75 * fade;
                }
            }
            p = n;
        }
        (c, 1.0 - through)
    }

    fn nebula(&self, u: f32, v: f32) -> V3 {
        let g = self.s.nebula.clamp(0.0, 1.0);
        let t = self.s.time;
        let big = 0.06 + 0.36 * g.powf(0.6);
        // Slightly bipolar, tilted, with a ragged edge.
        let (cu, cv) = (u * 0.92 + v * 0.39, -u * 0.39 + v * 0.92);
        let (x, y) = (cu / big, cv / (big * 1.18));
        let d = (x * x + y * y).sqrt().max(1e-3);
        let (ux, uy) = (x / d, y / d);
        let rag = fbm([ux * 2.2 + 3.0, uy * 2.2, 1.0 + t * 0.01], 4) - 0.5;
        let d = d * (1.0 + 0.34 * rag);
        let fil = fbm([x * 5.0 + 2.0, y * 5.0, t * 0.03], 4);
        let rays = fbm([ux * 9.0, uy * 9.0, d * 1.5], 3);
        let fade = (1.0 - 0.35 * g) * smooth(0.0, 0.08, g);
        let oiii = (0.35 + 0.65 * smooth(0.15, 0.6, d)) * (1.0 - smooth(0.58, 0.95, d)) * (0.35 + 1.3 * smooth(0.3, 0.7, fil));
        let skin = smooth(0.62, 0.86, d) * (-((d - 0.84).max(0.0) * 7.5)).exp();
        let ha = skin * (0.12 + 1.9 * smooth(0.34, 0.74, 0.5 * (fil + rays)));
        let he = (-(d / 0.42).powi(2)).exp();
        let mut c = scale([0.05, 0.60, 0.55], 0.60 * oiii * fade);
        c = add(c, [0.95, 0.16, 0.20], 0.50 * ha * fade);
        add(c, [0.16, 0.30, 0.85], 0.30 * he * fade)
    }

    fn nova(&self, u: f32, v: f32) -> V3 {
        let g = self.s.nova.clamp(0.0, 1.0);
        let t = self.s.time;
        let d = (u * u + v * v).sqrt().max(1e-4);
        let (ux, uy) = (u / d, v / d);
        let big = 0.03 + 0.47 * g.powf(0.5);
        let rag = fbm([ux * 3.0, uy * 3.0, 4.0], 5) - 0.5;
        let b = d / big * (1.0 + 0.42 * rag);
        let w = fbm([u / big * 3.0, v / big * 3.0, 2.0 + g], 3) * 2.4;
        let fil = fbm([u / big * 5.5 + w, v / big * 5.5 - w, 7.0 + t * 0.01], 5);
        let knots = smooth(0.48, 0.78, fil);
        let body = smooth(0.15, 0.85, b) * (-((b - 0.86).max(0.0) * 9.0)).exp();
        let heat = (1.0 - g).powi(2);
        let age = 0.20 + 1.6 * heat;
        let hot = self.ramp.at(3200.0 + 16000.0 * heat);
        let mut c = scale(hot, age * body * (0.16 + 1.5 * knots));
        c = add(c, [0.10, 0.42, 0.70], 0.50 * g * smooth(0.70, 0.96, b) * (-((b - 0.96).max(0.0) * 14.0)).exp() * (0.05 + 1.5 * smooth(0.35, 0.75, fil)));
        c = add(c, [0.80, 0.22, 0.12], 0.42 * g * body * knots);
        // The flash itself.
        let f = smooth(0.0, 0.006, g);
        add(c, [1.0, 0.94, 0.86], f * (9.0 * (-g * 15.0).exp() * (-d * (4.0 + 60.0 * g)).exp() + 1.6 * (-g * 60.0).exp()))
    }
}

/// A still background of faint stars and a hint of the Milky Way (opaque BGRA).
pub fn sky(width: usize, height: usize, seed: u32) -> Vec<u8> {
    let (w, h) = (width.clamp(1, 8192), height.clamp(1, 8192));
    let mut acc = vec![[0f32; 3]; w * h];
    let big = w.max(h) as f32;
    // The glow is smooth: sample it every 8 pixels and interpolate.
    const STEP: usize = 8;
    let (gw, gh) = (w / STEP + 2, h / STEP + 2);
    let mut grid = vec![0f32; gw * gh];
    for (i, g) in grid.iter_mut().enumerate() {
        let (x, y) = ((i % gw * STEP) as f32, (i / gw * STEP) as f32);
        let (u, v) = ((x - w as f32 * 0.5) / big, (y - h as f32 * 0.5) / big);
        let band = (-((v * 0.86 + u * 0.50 + 0.02) / 0.15).powi(2)).exp();
        let n = fbm([u * 6.0 + seed as f32, v * 6.0, 1.5], 4);
        let dust = smooth(0.42, 0.66, fbm([u * 9.0, v * 9.0 + 5.0, 8.0], 4));
        *g = 0.0042 * band * n * (1.0 - 0.75 * dust);
    }
    for (i, a) in acc.iter_mut().enumerate() {
        let (x, y) = (i % w, i / w);
        let (gx, gy) = (x / STEP, y / STEP);
        let (fx, fy) = ((x % STEP) as f32 / STEP as f32, (y % STEP) as f32 / STEP as f32);
        let g = |dx: usize, dy: usize| grid[(gy + dy) * gw + gx + dx];
        let k = (g(0, 0) * (1.0 - fx) + g(1, 0) * fx) * (1.0 - fy) + (g(0, 1) * (1.0 - fx) + g(1, 1) * fx) * fy;
        *a = [k, k * 0.95, k * 1.15];
    }
    let ramp = Ramp::new();
    let n = (w * h / 3600).max(30);
    for i in 0..n {
        let hh = hash(i as i32, seed as i32, 77);
        let g = hash(i as i32, seed as i32, 991);
        let (x, y) = (unit(hh) * w as f32, unit(hh >> 16) * h as f32);
        let m = unit(g).powi(9);
        let c = ramp.at(3200.0 + 14000.0 * unit(g >> 16).powi(2));
        let r = 0.55 + 0.75 * m;
        for dy in -3i32..=3 {
            for dx in -3i32..=3 {
                let (px, py) = (x as i32 + dx, y as i32 + dy);
                if px < 0 || py < 0 || px >= w as i32 || py >= h as i32 {
                    continue;
                }
                let (ex, ey) = (px as f32 + 0.5 - x, py as f32 + 0.5 - y);
                let k = (0.022 + 0.95 * m) * (-(ex * ex + ey * ey) / (r * r)).exp();
                let a = &mut acc[py as usize * w + px as usize];
                *a = add(*a, c, k);
            }
        }
    }
    let mut out = vec![255u8; w * h * 4];
    for (i, (px, c)) in out.chunks_mut(4).zip(&acc).enumerate() {
        // One level of dither hides banding in the dark gradient.
        let d = unit(hash(i as i32, 3, 9)) - 0.5;
        for k in 0..3 {
            let v = (1.0 - (-c[k] * 1.35).exp()).powf(1.0 / 2.2) * 255.0;
            px[2 - k] = (v + d).clamp(0.0, 255.0) as u8;
        }
    }
    out
}
