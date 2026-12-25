import fs from 'fs';
import path from 'path';
import { fileURLToPath, pathToFileURL } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.resolve(here, '..', '..');
const out = {};
for (const m of ['global','us','idx','crypto','fx']) {
  const mk = JSON.parse(fs.readFileSync(path.join(site, 'data/markets/' + m + '.json'), 'utf8'));
  globalThis.window = { __RAW: mk.assets, __TFTZ: mk.tz || {}, __LOGO: mk.logos || {}, __TFENC: {}, __SLUG: mk.slugs || {}, __MARKET: m, matchMedia: () => ({ matches: false }) };
  const mod = await import(pathToFileURL(path.join(here, m + '.mjs')).href + '?' + Date.now());
  out[m] = mod.__consensusList();
}
fs.writeFileSync(process.argv[2], JSON.stringify(out));
console.log('consensus list', Object.values(out).map((x) => x.length).join(','));
