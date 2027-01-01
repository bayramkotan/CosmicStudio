import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const api = require("./index.cjs");
export const { evolve, zams, interior, polytrope, presets, phases, spectralType, version, init } = api;
export default api;
