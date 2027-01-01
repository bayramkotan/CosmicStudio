"use strict";
const core = require("./cosmicstudio_core.js");
const { make } = require("../lib/api.cjs");
module.exports = make(core, null);
module.exports.init = async () => undefined;
