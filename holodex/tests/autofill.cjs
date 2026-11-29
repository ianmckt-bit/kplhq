#!/usr/bin/env node
/*
 * Autofill test: one search across TCGdex + Pokémon TCG API (+ Claude when the databases can't be
 * reached), card links, and reading a card from a photo. Databases and Claude are stand-ins.
 *
 *   THREE_LOCAL=/path/to/node_modules/three node holodex/tests/autofill.cjs
 */
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const APP = 'file://' + path.resolve(__dirname, '../index.html');
const OUT = process.env.SWEEP_OUT || path.resolve(__dirname, 'out'); fs.mkdirSync(OUT, { recursive: true });
const failures = []; const check = (ok, msg) => { console.log(ok ? '  ok  ' : '  FAIL', msg); if (!ok) failures.push(msg); };

const TCGDEX_LIST = [{ id: 'base1-4', localId: '4', name: 'Charizard', image: 'https://assets.tcgdex.net/en/base/base1/4' }];
const TCGDEX_CARD = { id: 'base1-4', localId: '4', name: 'Charizard', category: 'Pokemon', hp: 120, types: ['Fire'], stage: 'Stage2', evolveFrom: 'Charmeleon', rarity: 'Rare Holo',
  set: { name: 'Base Set', id: 'base1', cardCount: { official: 102 } }, attacks: [{ cost: ['Fire', 'Fire', 'Fire', 'Fire'], name: 'Fire Spin', damage: 100, effect: 'Discard 2 Energy cards.' }],
  weaknesses: [{ type: 'Water', value: '×2' }], retreat: 3, image: 'https://assets.tcgdex.net/en/base/base1/4' };            // no illustrator, flavor, dex or price
const PTCG_CARD = { id: 'base1-4', name: 'Charizard', supertype: 'Pokémon', subtypes: ['Stage 2'], hp: '120', types: ['Fire'], evolvesFrom: 'Charmeleon', number: '4', rarity: 'Rare Holo',
  artist: 'Mitsuhiro Arita', flavorText: 'Spits fire that is hot enough to melt boulders.', nationalPokedexNumbers: [6], set: { id: 'base1', name: 'Base', printedTotal: 102 },
  attacks: [{ name: 'Fire Spin', cost: ['Fire', 'Fire', 'Fire', 'Fire'], damage: '100', text: 'Discard 2 Energy cards.' }], weaknesses: [{ type: 'Water', value: '×2' }], retreatCost: ['Colorless', 'Colorless', 'Colorless'],
  tcgplayer: { prices: { holofoil: { market: 389.99 } } }, images: { small: 'https://images.pokemontcg.io/base1/4.png', large: 'https://images.pokemontcg.io/base1/4_hires.png' } };
const PTCG_OTHER = { ...PTCG_CARD, id: 'base4-4', set: { id: 'base4', name: 'Base Set 2', printedTotal: 130 }, number: '4', tcgplayer: null };

const CLAUDE = () => {
  const fn = async () => ({ text: '' });
  fn.json = async (prompt, opts) => {
    window.__asked = (window.__asked || 0) + 1; window.__lastPrompt = prompt;
    if (opts?.images) return { name: 'Pikachu', category: 'Pokemon', hp: 60, types: ['Lightning'], stage: 'Basic', dex: 25, attacks: [{ name: 'Thunder Jolt', cost: ['Lightning', 'Colorless'], damage: '30', text: 'Flip a coin. If tails, Pikachu does 10 damage to itself.' }], weaknesses: [{ type: 'Fighting', value: '×2' }], retreat: 1, set: { name: 'Base Set', total: '102' }, number: '58', rarity: 'Common', artist: 'Mitsuhiro Arita' };
    return { cards: [
      { name: 'Pikachu', category: 'Pokemon', hp: 60, types: ['Electric'], stage: 'Basic', dex: 25, attacks: [{ name: 'Gnaw', cost: ['Colorless'], damage: '10', text: '' }, { name: 'Thunder Jolt', cost: ['Lightning', 'Colorless'], damage: '30', text: 'Flip a coin.' }], set: { name: 'Base Set', total: '102' }, number: '58', rarity: 'Common', artist: 'Mitsuhiro Arita' },
      { name: 'Pikachu', category: 'Pokemon', hp: 70, types: ['Lightning'], dex: 25, set: { name: 'Jungle', total: '64' }, number: '60', rarity: 'Common', attacks: [], weaknesses: [{ type: 'Bogus', value: 'x2' }] } ] };
  };
  fn.limits = async () => ({ images: { maxCount: 4, maxBytes: 5e6, mediaTypes: ['image/jpeg', 'image/png'] } });
  window.claude = { use: async n => n === 'sample' ? fn : null };
};

async function open(browser, { claude = false, dbsUp = true } = {}){
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  if (claude) await ctx.addInitScript(CLAUDE);
  const p = await ctx.newPage(); const errors = []; p.on('pageerror', e => errors.push(e.message)); p.errors = errors;
  if (process.env.THREE_LOCAL) await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: path.join(process.env.THREE_LOCAL, r.request().url().split('three@0.160.0/')[1]), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  p.calls = [];
  await p.route('https://api.tcgdex.net/**', r => { p.calls.push(r.request().url()); return dbsUp ? r.fulfill({ json: r.request().url().includes('/cards?') ? TCGDEX_LIST : TCGDEX_CARD }) : r.abort(); });
  await p.route('https://api.pokemontcg.io/**', r => { const u = r.request().url(); p.calls.push(u); if (!dbsUp) return r.abort();
    if (/\/cards\/base1-4/.test(u)) return r.fulfill({ json: { data: PTCG_CARD } }); if (/\/cards\//.test(u)) return r.fulfill({ status: 404, json: {} });
    return r.fulfill({ json: { data: [PTCG_CARD, PTCG_OTHER] } }); });
  await p.route(/images\.pokemontcg\.io|assets\.tcgdex\.net/, r => r.fulfill({ status: 404 }));
  await p.goto(APP); await p.waitForFunction(() => window.__holodex, null, { timeout: 60000 }); await p.waitForTimeout(500);
  return p;
}
const search = async (p, q) => { await p.click('#addBtn'); await p.click('[data-addtab="search"]'); await p.fill('input[name=q]', q); await p.keyboard.press('Enter');
  await p.waitForFunction(() => !document.querySelector('.s-form button[type=submit]').disabled, null, { timeout: 30000 }); await p.waitForTimeout(300); };

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

  console.log('1. one search, both databases');
  let p = await open(browser);
  await search(p, 'charizard'); await p.screenshot({ path: path.join(OUT, 'a01-multi-source.png') });
  const tags = await p.$$eval('.s-hit .src-tag', t => t.map(x => x.textContent));
  check(tags.length === 2, `results from both databases, duplicates merged (${tags.length} results)`);
  check(tags[0] === 'TCGdex + Pokémon TCG API', `the shared printing is labelled with both sources (${tags[0]})`);
  check(/from TCGdex \+ Pokémon TCG API/.test(await p.textContent('.s-status')), 'status says which sources answered');
  await p.click('.s-hit'); await p.waitForTimeout(1500);
  const f = await p.evaluate(() => { const d = window.__holodex.draft.draft; return { dex: d.dex, value: d.value, artist: d.artist, flavor: d.flavor, moves: d.attacks.length, src: d.source }; });
  check(f.dex === 6 && f.value === '389.99' && f.artist === 'Mitsuhiro Arita' && /melt boulders/.test(f.flavor) && f.moves === 1, `gaps filled from the second database: ${JSON.stringify(f)}`);
  await p.click('#edCancel');

  console.log('2. paste a card link');
  await p.click('#addBtn'); await p.click('[data-addtab="search"]');
  await p.focus('input[name=q]'); await p.evaluate(() => { const i = document.querySelector('input[name=q]'); i.value = 'https://www.pokemon.com/us/pokemon-tcg/pokemon-cards/series/base1/4/'; i.dispatchEvent(new ClipboardEvent('paste', { bubbles: true })); });
  await p.waitForFunction(() => document.querySelectorAll('button.s-hit .t').length > 0, null, { timeout: 30000 });
  check((await p.$$eval('.s-hit .t', t => t.map(x => x.textContent))).join() === 'Charizard', 'pasting a pokemon.com link searches by itself and finds that exact card');
  check(p.calls.some(u => /\/cards\/base1-4/.test(u)), 'the link’s set + number were looked up directly');
  check(p.errors.length === 0, 'no page errors' + (p.errors.length ? ' — ' + p.errors.join(' | ') : ''));
  await p.context().close();

  console.log('3. databases unreachable (the published page): Claude fills in');
  p = await open(browser, { claude: true, dbsUp: false });
  await search(p, 'pikachu base set'); await p.screenshot({ path: path.join(OUT, 'a02-claude.png') });
  const ct = await p.$$eval('.s-hit .src-tag', t => t.map(x => x.textContent));
  check(ct.length === 2 && ct.every(t => t === 'Claude'), `Claude answers when the databases can’t be reached (${ct.join(', ')})`);
  check(/check them against your card/.test(await p.textContent('.s-status')), 'the results say Claude’s answers come from memory');
  await p.click('.s-hit'); await p.waitForTimeout(1200);
  const cd = await p.evaluate(() => { const d = window.__holodex.draft.draft; return { name: d.name, types: d.types, dex: d.dex, number: d.number, set: d.set.name, costs: d.attacks.map(a => a.cost.join('+')) }; });
  check(cd.name === 'Pikachu' && cd.types[0] === 'Lightning' && cd.dex === 25 && cd.number === '58' && cd.set === 'Base Set', `Claude’s pick fills the editor, with types cleaned up (Electric → Lightning): ${JSON.stringify(cd)}`);
  await p.click('#edCancel');

  console.log('4. read a card from a photo');
  const photo = Buffer.from((await p.evaluate(() => { const c = document.createElement('canvas'); c.width = 630; c.height = 880; const g = c.getContext('2d'); g.fillStyle = '#f5d742'; g.fillRect(0, 0, 630, 880); return c.toDataURL('image/png'); })).split(',')[1], 'base64');
  await p.click('#addBtn'); await p.click('[data-addtab="upload"]'); await p.setInputFiles('#upFile', { name: 'scan.png', mimeType: 'image/png', buffer: photo });
  await p.waitForFunction(() => document.querySelector('#cropSvg') && !window.__holodex.draft.crop.busy, null, { timeout: 30000 });
  check(await p.isVisible('#edRead'), 'the editor offers Read card from photo');
  await p.click('#edRead'); await p.waitForFunction(() => window.__holodex.draft.draft.name === 'Pikachu', null, { timeout: 20000 }).catch(() => {});
  await p.screenshot({ path: path.join(OUT, 'a03-read-photo.png') });
  const rd = await p.evaluate(() => { const d = window.__holodex.draft.draft; return { name: d.name, hp: d.hp, moves: d.attacks.map(a => a.name), mode: d.mode, kept: !!d.image }; });
  check(rd.name === 'Pikachu' && rd.hp === '60' && rd.moves[0] === 'Thunder Jolt' && rd.mode === 'scan' && rd.kept, `Claude reads the card off the photo and keeps the photo: ${JSON.stringify(rd)}`);
  await p.click('#edCancel'); await p.context().close();

  console.log('5. a link when nothing can be reached still fills what it says');
  p = await open(browser, { dbsUp: false });
  await search(p, 'https://bulbapedia.bulbagarden.net/wiki/Mewtwo_(Base_Set_10)');
  await p.click('.s-hit'); await p.waitForTimeout(1200);
  const lk = await p.evaluate(() => { const d = window.__holodex.draft.draft; return { name: d.name, number: d.number, set: d.set.name }; });
  check(lk.name === 'Mewtwo' && lk.number === '10' && lk.set === 'Base Set', `name, set and number come from the link itself: ${JSON.stringify(lk)}`);

  await browser.close();
  console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL AUTOFILL CHECKS PASSED');
  process.exit(failures.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
