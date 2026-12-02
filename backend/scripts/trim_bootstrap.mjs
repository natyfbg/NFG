// Trim Bootstrap's stylesheet to the classes this app uses.
//
//   cd backend
//   npm install --no-save purgecss@6.0.0
//   node scripts/trim_bootstrap.mjs
//
// Reads static/vendor/bootstrap-5.3.3/bootstrap.min.css (the untouched 5.3.3 file, kept as
// the reference) and writes bootstrap.trimmed.min.css next to it: every rule whose class
// appears in a template, a script or a Python file, plus what Bootstrap's own JavaScript
// switches at runtime (dropdown, modal, collapse, tab, alert). All :root variables stay.
// Run it after using a Bootstrap class the app hasn't used before;
// tests/test_vendor.py fails until you do. Then bump BOOTSTRAP_V in assets.py.
import { PurgeCSS } from "purgecss";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const backend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dir = path.join(backend, "static/vendor/bootstrap-5.3.3");
const [result] = await new PurgeCSS().purge({
  content: [
    `${backend}/templates/**/*.html`,
    `${backend}/templates/**/*.js`,
    `${backend}/static/js/**/*.js`,
    `${backend}/*.py`,
  ],
  css: [path.join(dir, "bootstrap.min.css")],
  safelist: {
    standard: [
      /^show$/, /^showing$/, /^hiding$/, /^fade$/, /^active$/, /^disabled$/, /^collapsing$/,
      /^collapse/, /^modal/, /^offcanvas/, /^dropdown/, /^alert/, /^btn-close/,
      /^tab-/, /^nav-/, /^visually-hidden/, /^was-validated$/, /^is-(in)?valid$/,
    ],
    greedy: [/data-bs-popper/, /data-bs-theme/],
  },
  keyframes: true,
  fontFace: true,
  variables: false,
});
const header = "/*! Bootstrap v5.3.3 (https://getbootstrap.com/), MIT License, trimmed by scripts/trim_bootstrap.mjs */\n";
fs.writeFileSync(path.join(dir, "bootstrap.trimmed.min.css"), header + result.css);
console.log(`bootstrap.trimmed.min.css: ${result.css.length} bytes`);
