// Composes assets/stack.svg from data/stack.json with inline icons (no network at view time).
import fs from 'node:fs';
import path from 'node:path';
import * as simpleIcons from 'simple-icons';

const ROOT = path.resolve(import.meta.dirname, '..');
const stack = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'stack.json'), 'utf8'));

const W = 830;
const OUTER = 16;
const CARD_PAD = 18;
const CARD_W = W - OUTER * 2;
const INNER_W = CARD_W - CARD_PAD * 2;
const COLS = 7;
const GAP_X = 10;
const GAP_Y = 10;
const TILE_W = Math.floor((INNER_W - (COLS - 1) * GAP_X) / COLS);
const TILE_H = 104;
const HEADER_H = 48;
const LOGO = 40;

const C = {
  void: '#0B0B0C',
  navy: '#14162B',
  cream: '#F6F0DE',
  coral: '#FF4470',
};
const MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function wrap(text, maxChars, maxLines = 3) {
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
    // Keep exact label text intact by allowing a slightly wider last line rather than truncating.
    lines.splice(maxLines - 1, lines.length - maxLines + 1, lines.slice(maxLines - 1).join(' '));
  }
  return lines;
}

let iconIndex = 0;
const fallbackLogos = [];

function inlineIcon(spec, x, y) {
  if (!spec) return null;
  const [pkg, ref] = spec.split(':');
  if (pkg === 'devicon') {
    const [name, variant] = ref.split('/');
    const file = path.join(ROOT, 'node_modules', 'devicon', 'icons', name, `${name}-${variant}.svg`);
    if (!fs.existsSync(file)) {
      fallbackLogos.push(ref);
      return null;
    }
    let raw = fs.readFileSync(file, 'utf8');
    const vb = raw.match(/viewBox="([^"]+)"/);
    if (!vb) {
      fallbackLogos.push(ref);
      return null;
    }
    let inner = raw.replace(/^[\s\S]*?<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '');
    inner = inner.replace(/<title>[\s\S]*?<\/title>/g, '');
    const prefix = `ic${iconIndex++}-`;
    inner = inner.replace(/id="([^"]+)"/g, (_, id) => `id="${prefix}${id}"`)
      .replace(/url\(#([^)]+)\)/g, (_, id) => `url(#${prefix}${id})`);
    return `<svg x="${x}" y="${y}" width="${LOGO}" height="${LOGO}" viewBox="${vb[1]}">${inner}</svg>`;
  }
  if (pkg === 'simple') {
    const icon = simpleIcons[ref];
    if (!icon) {
      fallbackLogos.push(ref);
      return null;
    }
    return `<svg x="${x}" y="${y}" width="${LOGO}" height="${LOGO}" viewBox="0 0 24 24" fill="#${icon.hex}"><path d="${icon.path}"/></svg>`;
  }
  fallbackLogos.push(spec);
  return null;
}

const parts = [];
let y = OUTER;
for (const group of stack.groups) {
  const rows = Math.ceil(group.items.length / COLS);
  const cardH = HEADER_H + rows * TILE_H + (rows - 1) * GAP_Y + CARD_PAD;
  parts.push(`  <rect x="${OUTER}" y="${y}" width="${CARD_W}" height="${cardH}" rx="16" fill="${C.navy}"/>`);
  parts.push(`  <rect x="${OUTER + CARD_PAD}" y="${y + 19}" width="8" height="8" rx="2" fill="${C.coral}"/>`);
  parts.push(`  <text x="${OUTER + CARD_PAD + 18}" y="${y + 29}" fill="${C.cream}" font-family="${MONO}" font-size="14" font-weight="700" letter-spacing="1.6">${esc(group.label)}</text>`);

  const rowOffsetX = OUTER + CARD_PAD + Math.floor((INNER_W - (COLS * TILE_W + (COLS - 1) * GAP_X)) / 2);
  group.items.forEach((item, i) => {
    const col = i % COLS;
    const row = Math.floor(i / COLS);
    const tx = rowOffsetX + col * (TILE_W + GAP_X);
    const ty = y + HEADER_H + row * (TILE_H + GAP_Y);
    const cx = tx + TILE_W / 2;
    const logo = inlineIcon(item.icon, cx - LOGO / 2, ty + 10);
    parts.push(`  <rect x="${tx}" y="${ty}" width="${TILE_W}" height="${TILE_H}" rx="10" fill="${C.cream}"/>`);
    if (logo) {
      parts.push(`  ${logo}`);
      const lines = wrap(item.name, 14);
      const baseY = ty + 68 + (3 - lines.length) * 6;
      lines.forEach((line, li) => {
        parts.push(`  <text x="${cx}" y="${baseY + li * 12}" text-anchor="middle" fill="${C.navy}" font-family="${MONO}" font-size="10.5" font-weight="700">${esc(line)}</text>`);
      });
    } else {
      parts.push(`  <rect x="${tx + 5}" y="${ty + 5}" width="${TILE_W - 10}" height="${TILE_H - 10}" rx="7" fill="none" stroke="${C.navy}" stroke-opacity="0.22" stroke-dasharray="3 3"/>`);
      parts.push(`  <rect x="${cx - 9}" y="${ty + 16}" width="18" height="3" rx="1.5" fill="${C.coral}"/>`);
      const lines = wrap(item.name, 14);
      const baseY = ty + 56 - (lines.length - 1) * 7;
      lines.forEach((line, li) => {
        parts.push(`  <text x="${cx}" y="${baseY + li * 14}" text-anchor="middle" fill="${C.navy}" font-family="${MONO}" font-size="11" font-weight="700">${esc(line)}</text>`);
      });
    }
  });
  y += cardH + OUTER;
}

const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${y}" width="${W}" height="${y}" role="img" aria-label="Tech stack: languages, backend, frontend, AI/ML, data, cloud and DevOps">
  <rect width="${W}" height="${y}" fill="${C.void}"/>
${parts.join('\n')}
</svg>
`;
fs.writeFileSync(path.join(ROOT, 'assets', 'stack.svg'), svg);
console.log(`Wrote assets/stack.svg (${W}x${y})`);
if (fallbackLogos.length) console.log('Text-only fallbacks:', fallbackLogos.join(', '));
