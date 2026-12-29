// Edit this array to rename or reorder section headers, then run `npm run build:headers`.
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const OUT = path.join(ROOT, 'assets');

const headers = [
  { file: 'h-about.svg', number: '01', label: 'ABOUT' },
  { file: 'h-stack.svg', number: '02', label: 'TECH STACK' },
  { file: 'h-work.svg', number: '03', label: 'FEATURED WORK' },
  { file: 'h-exp.svg', number: '04', label: 'EXPERIENCE' },
  { file: 'h-stats.svg', number: '05', label: 'GITHUB STATS' },
  { file: 'h-contact.svg', number: '06', label: 'CONTACT' },
];

const W = 830;
const H = 56;
const NAVY = '#14162B';
const CREAM = '#F6F0DE';
const CORAL = '#FF4470';
const MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

for (const { file, number, label } of headers) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${number} — ${label}">
  <rect x="0" y="0" width="${W}" height="${H}" rx="14" fill="${NAVY}"/>
  <rect x="16" y="20" width="5" height="16" rx="2.5" fill="${CORAL}"/>
  <text x="34" y="36" fill="${CORAL}" font-family="${MONO}" font-size="17" font-weight="700" letter-spacing="1.5">${number}</text>
  <text x="72" y="36" fill="${CREAM}" font-family="${MONO}" font-size="17" font-weight="700" letter-spacing="2">— ${label}</text>
</svg>
`;
  fs.writeFileSync(path.join(OUT, file), svg);
}
console.log(`Wrote ${headers.length} header SVGs`);
