// Browser / bundler entry. Call `await init()` once before the other functions.
import initWasm, * as core from "./cosmicstudio_core.js";
import { make } from "../lib/api.browser.js";

let loaded = false;
const api = make(core, () => loaded);

export async function init(input) {
  if (!loaded) {
    await initWasm(input);
    loaded = true;
  }
}
export const { evolve, zams, interior, polytrope, presets, phases, spectralType, version } = api;
export default { init, ...api };
