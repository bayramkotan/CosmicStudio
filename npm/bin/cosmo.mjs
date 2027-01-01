#!/usr/bin/env node
// cosmo — CosmicStudio CLI (Node build). Same core as the Python and Rust front ends.
import * as cs from "../node/index.mjs";
import * as shortcut from "../lib/shortcut.mjs";
import { createInterface } from "node:readline";

const fmtT = (m) => (m == null ? "—" : m >= 1000 ? `${(m / 1000).toFixed(3)} Gyr` : m >= 1 ? `${m.toFixed(3)} Myr` : `${Math.round(m * 1e6)} yr`);
const g = (x) => (x === 0 ? "0" : Math.abs(x) >= 1e4 || Math.abs(x) < 1e-3 ? x.toExponential(3) : x.toFixed(4));
const massOf = (s) => {
  const m = Number(s);
  if (!Number.isNaN(m)) return [m, undefined];
  const p = cs.presets().find((p) => p.key === s.toLowerCase());
  if (!p) throw new Error(`unknown star '${s}'`);
  return [p.mass, p.z];
};
const table = (head, rows) => {
  const w = head.map((h, i) => Math.max(h.length, ...rows.map((r) => String(r[i]).length)));
  const line = (c) => c.map((x, i) => String(x).padStart(w[i])).join("  ");
  return [line(head), w.map((n) => "─".repeat(n)).join("  "), ...rows.map(line)].join("\n") + "\n";
};
const names = Object.fromEntries(cs.phases().map((p) => [p.kw, p]));
async function run(argv) {
  const opts = {};
  const pos = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith("--")) {
      const [k, v] = a.includes("=") ? a.slice(2).split("=") : [a.slice(2), argv[++i]];
      opts[k] = v;
    } else if (a === "-z") opts.z = argv[++i];
    else if (a === "-f") opts.format = argv[++i];
    else pos.push(a);
  }
  const z = opts.z ? Number(opts.z) : undefined;
  const json = opts.format === "json";
  try {
    const cmd = pos[0];
    if (cmd === "evolve") {
      const [m, zd] = massOf(pos[1]);
      const t = cs.evolve(m, { z: z ?? zd ?? 0.02, points: json ? 0 : 60 });
      if (json) process.stdout.write(JSON.stringify(t, null, 2) + "\n");
      else {
        process.stdout.write(`${m} M☉ → ${names[t.fate].name} after ${fmtT(t.deathTime ?? t.final.t)}\n\n`);
        process.stdout.write(table(["age_myr", "type", "mass", "radius", "luminosity", "teff_k"],
          t.samples.map((s) => [g(s.t), names[s.kw].code, g(s.mass), g(s.radius), g(s.luminosity), Math.round(s.teff)])));
      }
    } else if (cmd === "fate") {
      const rows = pos.slice(1).map((spec) => {
        const [m, zd] = massOf(spec);
        const t = cs.evolve(m, { z: z ?? zd ?? 0.02 });
        return [g(m), fmtT(t.mainSequenceLifetime), fmtT(t.deathTime), names[t.fate].name, t.fate >= 10 && t.fate < 15 ? t.final.mass.toFixed(3) : "—"];
      });
      process.stdout.write(table(["M₀ [M☉]", "main sequence", "nuclear life", "fate", "remnant [M☉]"], rows));
    } else if (cmd === "zams") {
      const rows = pos.slice(1).map((spec) => {
        const [m, zd] = massOf(spec);
        const r = cs.zams(m, z ?? zd ?? 0.02);
        return [g(r.mass), g(r.luminosity), g(r.radius), Math.round(r.teff), r.spectral_type, fmtT(r.t_ms)];
      });
      process.stdout.write(table(["M [M☉]", "L [L☉]", "R [R☉]", "Teff [K]", "type", "t_MS"], rows));
    } else if (cmd === "presets") {
      process.stdout.write(table(["key", "star", "M₀ [M☉]", "Z"], cs.presets().map((p) => [p.key, p.name, p.mass, p.z])));
    } else if (cmd === "shortcut") {
      const gone = pos[1] === "remove";
      const files = gone ? shortcut.remove() : shortcut.create();
      for (const f of files) console.log(gone ? "removed" : "created", f);
      if (!files.length) console.log("there was no shortcut to remove");
    } else if (cmd === "shell") {
      await shell();
    } else if (cmd === "version" || opts.version !== undefined) {
      console.log(`cosmo ${cs.version()} (npm)`);
    } else {
      console.log("usage: cosmo evolve <mass|star> | fate <mass>... | zams <mass>... | presets | shell | shortcut [remove] | version   [-z Z] [-f json]");
    }
  } catch (e) {
    console.error(`cosmo: ${e.message}`);
    return 1;
  }
  return 0;
}

/** Commands one after another, without `cosmo` in front. */
async function shell() {
  console.log(`CosmicStudio ${cs.version()}. Try: evolve sun, fate 1 20 40, presets, exit`);
  const rl = createInterface({ input: process.stdin, output: process.stdout, prompt: "cosmo> " });
  rl.prompt();
  for await (const line of rl) {
    const words = line.trim().split(/\s+/).filter(Boolean);
    if (words[0] === "exit" || words[0] === "quit") break;
    if (words.length && words[0] !== "shell") await run(words);
    rl.prompt();
  }
  rl.close();
}

process.exitCode = await run(process.argv.slice(2));
