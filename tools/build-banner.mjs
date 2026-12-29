// Generates assets/banner.svg and assets/footer.svg with outlined display type
// (Bricolage Grotesque ExtraBold) so no web font is needed at view time.
import fs from 'node:fs';
import path from 'node:path';
import opentype from 'opentype.js';

const ROOT = path.resolve(import.meta.dirname, '..');
const FONT_PATH = path.join(ROOT, 'tools', 'fonts', 'BricolageGrotesque-ExtraBold.ttf');
const font = opentype.parse(fs.readFileSync(FONT_PATH).buffer);

const C = {
  indigo: '#4B2FE0',
  cream: '#F6F0DE',
  coral: '#FF4470',
  navy: '#14162B', // backing chips keep coral text >= 4.5:1 contrast
};

const measure = (text, size) => font.getAdvanceWidth(text, size);
const outline = (text, x, y, size) => font.getPath(text, x, y, size).toPathData(2);

const blobFloat = (values) =>
  `<animateTransform attributeName="transform" type="translate" values="${values}" dur="7s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.5;1" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>`;

// Banner: 1200x300, stacked heavy sans display text + monospace tagline + floating coral blob.
const BANNER_SIZE = 132;
const AGNIV_BASELINE = 122;
const DUTTA_BASELINE = 226;
const LEFT = 62;

const banner = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="Agniv Dutta — AI/ML Engineer, Full-Stack Builder">
  <rect width="1200" height="300" fill="${C.indigo}"/>
  <g opacity="0.9" fill="${C.coral}">
    ${blobFloat('0 -8;0 8;0 -8')}
    <path d="M 1118 62 C 1208 36 1272 98 1262 182 C 1253 258 1178 322 1082 322 C 982 322 920 288 916 224 C 912 162 966 134 1002 104 C 1038 74 1062 76 1118 62 Z"/>
  </g>
  <path fill="${C.cream}" d="${outline('AGNIV', LEFT, AGNIV_BASELINE, BANNER_SIZE)}"/>
  <path fill="${C.cream}" d="${outline('DUTTA', LEFT, DUTTA_BASELINE, BANNER_SIZE)}"/>
  <rect x="54" y="254" width="434" height="32" rx="6" fill="${C.navy}"/>
  <text x="${LEFT + 4}" y="276" fill="${C.coral}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="17" font-weight="700" letter-spacing="2.4">AI/ML ENGINEER — FULL-STACK BUILDER</text>
</svg>
`;
fs.writeFileSync(path.join(ROOT, 'assets', 'banner.svg'), banner);

// Footer: 1200x120 Indigo band with centered outlined call to action + small coral blob.
const FOOTER_SIZE = 48;
const PART_A = "LET'S BUILD ";
const PART_B = 'SOMETHING.';
const totalWidth = measure(PART_A, FOOTER_SIZE) + measure(PART_B, FOOTER_SIZE);
const startX = (1200 - totalWidth) / 2;
const footer = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 120" width="1200" height="120" role="img" aria-label="Let's build something.">
  <rect width="1200" height="120" fill="${C.indigo}"/>
  <g opacity="0.9" fill="${C.coral}">
    ${blobFloat('0 -8;0 8;0 -8')}
    <path d="M 1148 34 C 1182 20 1210 42 1206 74 C 1202 106 1172 126 1138 118 C 1104 110 1086 92 1094 66 C 1100 46 1118 45 1148 34 Z"/>
  </g>
  <path fill="${C.cream}" d="${outline(PART_A, startX, 76, FOOTER_SIZE)}"/>
  <rect x="580" y="33" width="328" height="55" rx="10" fill="${C.navy}"/>
  <path fill="${C.coral}" d="${outline(PART_B, startX + measure(PART_A, FOOTER_SIZE), 76, FOOTER_SIZE)}"/>
</svg>
`;
fs.writeFileSync(path.join(ROOT, 'assets', 'footer.svg'), footer);

console.log('Wrote assets/banner.svg and assets/footer.svg');
