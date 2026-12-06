// Inline the engine into the page so lever.html is one self-contained file.
const fs = require('fs'), path = require('path');
const here = __dirname;
const html = fs.readFileSync(path.join(here, 'lever.template.html'), 'utf8')
  .replace('/*__ENGINE__*/', () => fs.readFileSync(path.join(here, 'engines.js'), 'utf8'));
fs.writeFileSync(path.join(here, '..', 'lever.html'), html);
console.log('wrote lever.html', html.length, 'bytes');
