"use strict";
// Shared wrapper: turns the JSON strings of the WebAssembly core into plain objects.
function make(core, ready) {
  const need = () => {
    if (ready && !ready()) throw new Error("cosmicstudio: call `await init()` before using the web build");
  };
  const parse = (s) => {
    const v = JSON.parse(s);
    if (v && v.error) throw new Error(v.error);
    return v;
  };
  function evolve(mass, opts = {}) {
    need();
    const { z = 0.02, tEnd = 0, remnantTime = 2000, eta = 0.5, points = 0 } = opts;
    if (!(mass >= 0.08 && mass <= 150)) throw new RangeError("mass must be between 0.08 and 150 solar masses");
    const d = parse(core.evolveJson(mass, z, tEnd || 0, remnantTime, eta, points));
    const t = d.track;
    const last = t.samples[t.samples.length - 1];
    const death = t.events.find((e) => e.to >= 10);
    const ms = t.events.find((e) => e.from <= 1);
    return {
      initialMass: t.initial_mass,
      z: t.z,
      samples: t.samples,
      events: t.events,
      phases: d.phases,
      fate: last.kw,
      final: last,
      mainSequenceLifetime: ms ? ms.t : null,
      deathTime: death ? death.t : null,
    };
  }
  return {
    evolve,
    zams: (mass, z = 0.02) => (need(), parse(core.zamsJson(mass, z))),
    interior: (mass, radius, { x = 0.7, z = 0.02, n = 3, points = 200 } = {}) =>
      (need(), parse(core.interiorJson(mass, radius, x, z, n, points))),
    polytrope: (n) => (need(), parse(core.polytropeJson(n))),
    presets: () => (need(), parse(core.presetsJson())),
    phases: () => (need(), parse(core.phasesJson())),
    spectralType: (teff) => (need(), core.spectralType(teff)),
    version: () => (need(), core.version()),
  };
}
module.exports = { make };
