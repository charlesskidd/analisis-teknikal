import fs from 'fs';
import { execSync } from 'child_process';
for (const m of ['global','us','idx','crypto','fx']) {
  let s = fs.readFileSync(`build/${m}.entry.tsx`, 'utf8');
  s = s.replace(/import \{ createRoot \} from "react-dom\/client";\nimport React from "react";\ncreateRoot\(document\.getElementById\("root"\)!\)\.render\(React\.createElement\(App\)\);\n/, '');
  const ex = s.includes('function expandRaw') ? 'expandRaw' : '((x: any) => x)';
  s += `\nexport function __consensusCounts() {\n  const c: Record<string, number> = { bullish: 0, bearish: 0, netral: 0 };\n  for (const r of RAW) { const a: any = analyze(${ex}(r) as any); c[a.V.konsensus.v] += 1; }\n  return c;\n}\n`;
  fs.writeFileSync(`scripts/consensus/${m}.entry.tsx`, s);
  execSync(`npx esbuild scripts/consensus/${m}.entry.tsx --bundle --platform=node --format=esm --outfile=scripts/consensus/${m}.mjs --alias:grok/canvas=./shim/grok-canvas.js --loader:.tsx=tsx --log-level=warning`, { stdio: 'inherit' });
}
