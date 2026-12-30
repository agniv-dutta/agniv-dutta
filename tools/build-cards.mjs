// Generates assets/card-<slug>.svg and the Featured Work table in README.md
// from data/projects.json (no network at view time).
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const projects = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'projects.json'), 'utf8'));

const W = 390;
const H = 230;
const PAD = 18;
const INNER_W = W - PAD * 2;
const SANS = 'Segoe UI, Helvetica, Arial, sans-serif';
const MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

const C = {
  navy: '#14162B',
  void: '#0B0B0C',
  cream: '#F6F0DE',
  coral: '#FF4470',
  indigo: '#4B2FE0',
  rust: '#C4501F',
};
const CATEGORY_COLORS = {
  'MACHINE LEARNING': C.indigo,
  'AI & AGENTS': C.coral,
  'AI & FINANCE': C.coral,
  'SOFTWARE ENGINEERING': C.rust,
};
// White on Rust is 4.65:1 and on Indigo is 7.04:1; Void Black on Coral is 5.91:1.
const CHIP_TEXT = {
  [C.indigo]: '#FFFFFF',
  [C.coral]: C.void,
  [C.rust]: '#FFFFFF',
};

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// Conservative wrapping: 0.58 average glyph width x font size, +8% safety margin
// so no fallback sans font (e.g. DejaVu Sans or Liberation Sans) overflows.
function wrap(text, fontSize, maxWidth, maxLines) {
  const maxChars = Math.floor(maxWidth / (0.58 * fontSize * 1.08));
  const words = text.split(/\s+/);
  const lines = [];
  let line = '';
  for (const word of words) {
    const candidate = line ? `${line} ${word}` : word;
    if (candidate.length <= maxChars) {
      line = candidate;
    } else {
      if (line) lines.push(line);
      line = word;
    }
  }
  if (line) lines.push(line);
  if (lines.length > maxLines) {
    throw new Error(`Description wraps to ${lines.length} lines (max ${maxLines}): ${text}`);
  }
  return lines;
}

function chipWidth(text, fontSize, tracking) {
  return Math.ceil(text.length * (0.58 * fontSize * 1.08 + tracking) + 20);
}

function renderCard(project) {
  const categoryColor = CATEGORY_COLORS[project.category];
  if (!categoryColor) throw new Error(`Unknown category: ${project.category}`);
  const chipText = CHIP_TEXT[categoryColor];
  const chipW = chipWidth(project.category, 10.5, 0.8);
  const descLines = wrap(project.description, 13, INNER_W, 5);

  const parts = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(project.name)} — ${esc(project.category)}">`,
    `  <rect width="${W}" height="${H}" fill="${C.navy}"/>`,
    `  <rect x="0.5" y="0.5" width="${W - 1}" height="${H - 1}" fill="none" stroke="${C.indigo}" stroke-width="1"/>`,
    `  <rect x="${PAD}" y="16" width="${chipW}" height="22" rx="5" fill="${categoryColor}"/>`,
    `  <text x="${PAD + 10}" y="31" fill="${chipText}" font-family="${MONO}" font-size="10.5" font-weight="700" letter-spacing="0.8">${esc(project.category)}</text>`,
    `  <rect x="${W - PAD - 34}" y="25" width="34" height="4" rx="2" fill="${C.coral}"/>`,
    `  <text x="${PAD}" y="68" fill="${C.cream}" font-family="${SANS}" font-size="26" font-weight="700">${esc(project.name)}</text>`,
  ];
  descLines.forEach((line, i) => {
    parts.push(`  <text x="${PAD}" y="${95 + i * 18}" fill="${C.cream}" font-family="${SANS}" font-size="13">${esc(line)}</text>`);
  });
  if (project.badge) {
    const badgeW = chipWidth(project.badge, 10, 0.6);
    parts.push(`  <rect x="${PAD}" y="194" width="${badgeW}" height="22" rx="4" fill="${C.void}" stroke="${C.coral}" stroke-opacity="0.55"/>`);
    parts.push(`  <text x="${PAD + 9}" y="209" fill="${C.coral}" font-family="${MONO}" font-size="10" font-weight="700" letter-spacing="0.6">${esc(project.badge)}</text>`);
  } else {
    parts.push(`  <rect x="${PAD}" y="204" width="34" height="4" rx="2" fill="${C.coral}"/>`);
  }
  parts.push('</svg>');
  return parts.join('\n') + '\n';
}

function renderTable() {
  const rows = [];
  for (let r = 0; r < 2; r++) {
    const cells = projects.slice(r * 3, r * 3 + 3).map((p) => {
      const alt = `${esc(p.name)} — ${esc(p.category)} project card`;
      return [
        '    <td valign="top" width="33%" align="center">',
        `      <a href="${esc(p.repo)}"><img src="assets/card-${esc(p.slug)}.svg" alt="${alt}" width="100%"></a><br>`,
        `      <a href="${esc(p.repo)}">Repo</a> · <a href="${esc(p.link)}">${esc(p.linkLabel)}</a>`,
        '    </td>',
      ].join('\n');
    });
    rows.push('  <tr>\n' + cells.join('\n') + '\n  </tr>');
  }
  return '<!-- PROJECTS:START -->\n<table>\n' + rows.join('\n') + '\n</table>\n<!-- PROJECTS:END -->';
}

for (const project of projects) {
  const svg = renderCard(project);
  const out = path.join(ROOT, 'assets', `card-${project.slug}.svg`);
  fs.writeFileSync(out, svg);
  console.log(`Wrote assets/card-${project.slug}.svg (${Buffer.byteLength(svg)} B)`);
}

const readmePath = path.join(ROOT, 'README.md');
const readme = fs.readFileSync(readmePath, 'utf8');
const pattern = /<!-- PROJECTS:START -->[\s\S]*?<!-- PROJECTS:END -->/;
if (!pattern.test(readme)) throw new Error('README.md is missing <!-- PROJECTS:START --> / <!-- PROJECTS:END --> markers');
fs.writeFileSync(readmePath, readme.replace(pattern, renderTable()));
console.log('Updated README.md Featured Work table');
