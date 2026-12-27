import fs from 'fs';
const site = fs.existsSync('site') ? 'site' : '.';
const out = {};
for (const m of ['global','us','idx','crypto','fx']) {
  const mk = JSON.parse(fs.readFileSync(`${site}/data/markets/${m}.json`, 'utf8'));
  globalThis.window = { __RAW: mk.assets, __TFTZ: mk.tz || {}, __LOGO: mk.logos || {}, __TFENC: {}, __SLUG: mk.slugs || {}, __MARKET: m, matchMedia: () => ({ matches: false }) };
  const mod = await import(`./${m}.mjs?` + Date.now());
  out[m] = { n: mk.assets.length, counts: mod.__consensusCounts(), lastBar: mk.lastBar };
}
console.log(JSON.stringify(out));
