// Only needed when changing the vector artwork. From the repository root:
// npm install --prefix build/icon-tools @resvg/resvg-js@2.6.2
// node scripts/render-icons.cjs
const { readFileSync, writeFileSync } = require('node:fs');
const { Resvg } = require('../build/icon-tools/node_modules/@resvg/resvg-js');

const svg = readFileSync('packaging/icon.svg', 'utf8');
writeFileSync('web/icon.png', new Resvg(svg).render().asPng());

// The home screen supplies its own corner mask. Extend the case to all four edges.
const touch = svg.replace('#desktop', '#touch');
writeFileSync('web/apple-touch-icon.png', new Resvg(touch, {
    fitTo: { mode: 'width', value: 180 },
}).render().asPng());
