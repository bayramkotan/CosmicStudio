/** One point along an evolutionary track. Ages in Myr, masses in M☉, radii in R☉, luminosities in L☉. */
export interface Sample {
  t: number; kw: number; mass: number; core_mass: number; radius: number; luminosity: number;
  teff: number; core_radius: number; envelope_mass: number; envelope_depth: number; mdot: number;
}
export interface Event { t: number; index: number; from: number; to: number; label: string }
export interface PhaseSpan {
  kw: number; code: string; name: string; start: number; end: number; duration: number;
  start_index: number; end_index: number;
}
export interface Track {
  initialMass: number; z: number; samples: Sample[]; events: Event[]; phases: PhaseSpan[];
  /** Final stellar type k (10 He WD, 11 CO WD, 12 ONe WD, 13 NS, 14 BH, 15 none). */
  fate: number; final: Sample; mainSequenceLifetime: number | null; deathTime: number | null;
}
export interface EvolveOptions {
  /** Metallicity Z, 1e-4 … 0.03 (default 0.02). */ z?: number;
  /** Stop at this age in Myr (default: follow the star to its remnant). */ tEnd?: number;
  /** Myr of remnant cooling to follow (default 2000). */ remnantTime?: number;
  /** Reimers wind efficiency (default 0.5). */ eta?: number;
  /** Thin the track to about this many samples (default: all). */ points?: number;
}
export interface Zams { mass: number; z: number; luminosity: number; radius: number; teff: number; spectral_type: string; t_ms: number; t_bgb: number }
export interface Profile {
  n: number; mass: number; radius: number; r: number[]; m: number[]; rho: number[]; temperature: number[];
  pressure: number[]; epsilon: number[]; eps_pp: number[]; eps_cno: number[]; eps_3alpha: number[];
  central_density: number; central_temperature: number; central_pressure: number; beta: number; nuclear_luminosity: number;
}
export interface Polytrope { n: number; xi: number[]; theta: number[]; dtheta: number[]; xi1: number; mass_constant: number; density_contrast: number }
export interface Preset { key: string; name: string; mass: number; z: number; note: string }
export interface PhaseInfo { kw: number; code: string; name: string; nameTr: string; color: string; description: string }

/** Load the WebAssembly module (required once in browsers, a no-op in Node). */
export function init(input?: unknown): Promise<void>;
export function evolve(mass: number, opts?: EvolveOptions): Track;
export function zams(mass: number, z?: number): Zams;
export function interior(mass: number, radius: number, opts?: { x?: number; z?: number; n?: number; points?: number }): Profile;
export function polytrope(n: number): Polytrope;
export function presets(): Preset[];
export function phases(): PhaseInfo[];
export function spectralType(teff: number): string;
export function version(): string;
