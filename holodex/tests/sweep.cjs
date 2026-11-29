#!/usr/bin/env node
/*
 * Holodex sweep — visits every screen/state, presses the buttons, produces real
 * output (save, JSON export/import, PNG export) and checks it, desktop + mobile.
 *
 * The state list is generated from the page's own data-* attributes
 * (views, add-tabs, detail tabs, finishes, menu items, mobile tabs), never typed by hand.
 *
 *   node holodex/tests/sweep.cjs                 # screenshots -> holodex/tests/out/
 *   THREE_LOCAL=/path/to/node_modules/three node holodex/tests/sweep.cjs   # offline CDN
 *
 * Online card APIs and the card-image host are mocked so results are deterministic.
 * Exits non-zero on any failed assertion or page error.
 */
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');

const APP = 'file://' + path.resolve(__dirname, '../index.html');
const OUT = process.env.SWEEP_OUT || path.resolve(__dirname, 'out');
fs.mkdirSync(OUT, { recursive: true });
const failures = [];
const check = (ok, msg) => { if (!ok) { failures.push(msg); console.log('  FAIL', msg); } else console.log('  ok  ', msg); };

const TCGDEX_LIST = [{ id: 'base1-4', localId: '4', name: 'Charizard', image: 'https://assets.tcgdex.net/en/base/base1/4' }];
const TCGDEX_CARD = { id: 'base1-4', localId: '4', name: 'Charizard', category: 'Pokemon', hp: 120, types: ['Fire'], stage: 'Stage2', evolveFrom: 'Charmeleon',
  rarity: 'Rare Holo', illustrator: 'Mitsuhiro Arita', set: { name: 'Base Set', id: 'base1', cardCount: { official: 102 } },
  abilities: [{ type: 'Pokemon Power', name: 'Energy Burn', effect: 'As often as you like during your turn, you may turn all Energy attached to this card into Fire Energy.' }],
  attacks: [{ cost: ['Fire', 'Fire', 'Fire', 'Fire'], name: 'Fire Spin', damage: 100, effect: 'Discard 2 Energy cards attached to this card.' }],
  weaknesses: [{ type: 'Water', value: '×2' }], resistances: [{ type: 'Fighting', value: '-30' }], retreat: 3, image: 'https://assets.tcgdex.net/en/base/base1/4' };

async function setup(browser, viewport, { mobile = false } = {}) {
  const ctx = await browser.newContext({ viewport, acceptDownloads: true, hasTouch: mobile, isMobile: mobile });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
  page.on('dialog', d => d.accept());
  if (process.env.THREE_LOCAL) await page.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r =>
    r.fulfill({ path: path.join(process.env.THREE_LOCAL, r.request().url().split('three@0.160.0/')[1]), contentType: 'application/javascript' }));
  if (process.env.NO_FONTS) await page.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  await page.route('https://api.tcgdex.net/**', r => r.fulfill({ json: r.request().url().includes('/cards?') ? TCGDEX_LIST : TCGDEX_CARD }));
  await page.route('https://api.pokemontcg.io/**', r => r.fulfill({ json: { data: [] } }));
  await page.goto(APP);
  // card-shaped fixture image, generated in the page (used for the image host and uploads)
  const fixture = Buffer.from((await page.evaluate(() => { const c = document.createElement('canvas'); c.width = 630; c.height = 880; const g = c.getContext('2d');
    const gr = g.createLinearGradient(0, 0, 630, 880); gr.addColorStop(0, '#f6d365'); gr.addColorStop(1, '#fda085'); g.fillStyle = gr; g.fillRect(0, 0, 630, 880);
    g.fillStyle = '#222'; g.font = 'bold 60px sans-serif'; g.fillText('FIXTURE', 160, 440); return c.toDataURL('image/png'); })).split(',')[1], 'base64');
  await page.route('https://assets.tcgdex.net/**', r => r.fulfill({ body: fixture, contentType: 'image/png', headers: { 'access-control-allow-origin': '*' } }));
  await page.waitForFunction(() => document.getElementById('loader')?.classList.contains('done'), null, { timeout: 30000 });
  await page.waitForTimeout(800);
  return { ctx, page, errors, fixture };
}
// Every visible button must show its text in full: no text overflow, and not cut off by a scrolling/clipping ancestor.
async function clipped(page){
  return page.evaluate(() => [...document.querySelectorAll('button, .btn, .chip')].filter(b => b.offsetParent && getComputedStyle(b).visibility !== 'hidden' && b.textContent.trim()).flatMap(b => {
    const r = b.getBoundingClientRect(), bad = [];
    const txt = b.querySelector('.span-wrapper') || b;
    if (txt.scrollWidth > txt.clientWidth + 1) bad.push('text overflows');
    for (let a = b.parentElement; a && a !== document.body; a = a.parentElement){ const ox = getComputedStyle(a).overflowX; if (ox !== 'visible'){ const ar = a.getBoundingClientRect(); if (r.left < ar.left - 1 || r.right > ar.right + 1) bad.push('cut off by ' + (a.id || a.className)); break; } }
    if (r.right > innerWidth + 1 || r.left < -1) bad.push('outside viewport');
    return bad.length ? [`"${(b.textContent || b.getAttribute('aria-label') || '').trim().slice(0, 24)}" ${bad.join(', ')}`] : [];
  }));
}
const clipLog = [];
const shot = async (page, name) => { await page.waitForTimeout(500); await page.screenshot({ path: path.join(OUT, name + '.png') }); const c = await clipped(page); if (c.length) clipLog.push(`${name}: ${c.join('; ')}`); };
const settle = page => page.waitForTimeout(1300);

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

  /* ---------------- Desktop ---------------- */
  console.log('DESKTOP 1440x900');
  const { page, errors, fixture } = await setup(browser, { width: 1440, height: 900 });
  const inv = await page.evaluate(() => ({
    views: [...document.querySelectorAll('.viewseg [data-view]')].map(b => b.dataset.view),
    fins: [...document.querySelectorAll('#finishRow [data-fin]')].map(b => b.dataset.fin),
    menu: [...document.querySelectorAll('#menu [data-m]')].map(b => b.dataset.m),
    cards: window.__holodex.state.cards.length }));
  console.log('  inventory', JSON.stringify(inv));
  await shot(page, 'd01-studio');

  for (const f of inv.fins) {
    await page.click(`#finishRow [data-fin="${f}"]`); await settle(page); await shot(page, `d02-finish-${f}`);
    check(await page.evaluate(f => window.__holodex.state.cards.find(c => c.id === window.__holodex.state.sel).finish === f, f), `finish ${f} applied to selected card`);
  }
  await page.click('#flipBtn'); await settle(page); await shot(page, 'd03-back');
  await page.click('#flipBtn'); await settle(page);
  await page.click('#nextBtn'); await settle(page); await shot(page, 'd04-next');
  const detailTabs = await page.$$eval('#detailPanel [data-dtab]', b => b.map(x => x.dataset.dtab));
  for (const t of detailTabs) { await page.click(`#detailPanel [data-dtab="${t}"]`); await shot(page, `d05-detail-${t}`); }
  // My copy: edit value, check it persists into stats
  await page.fill('#cf-val', '99.99'); await page.waitForTimeout(700);
  check(await page.evaluate(() => window.__holodex.state.cards.find(c => c.id === window.__holodex.state.sel).value === '99.99'), 'My copy value saves to the card');
  await page.click('#detailPanel [data-dtab="card"]');

  // collection filters
  const types = await page.$$eval('#typeChips [data-type]', b => b.map(x => x.dataset.type));
  await page.click(`#typeChips [data-type="${types[1]}"]`); await shot(page, 'd06-filter-type');
  const shown = await page.$$eval('#grid .thumb', t => t.length);
  check(shown > 0 && shown < inv.cards, `type filter ${types[1]} narrows grid (${shown}/${inv.cards})`);
  await page.click('#typeChips [data-type="all"]');
  await page.fill('#q', 'zzzz-no-match'); await shot(page, 'd07-search-empty');
  check(await page.isVisible('#grid .empty'), 'no-match search shows an empty message');
  await page.fill('#q', '');
  await page.click('#favOnly'); await shot(page, 'd08-favorites');
  await page.click('#favOnly');
  for (const s of await page.$$eval('#sort option', o => o.map(x => x.value))) { await page.selectOption('#sort', s); }
  await page.selectOption('#sort', 'recent');

  // menu
  await page.click('#menuBtn'); await shot(page, 'd09-menu'); await page.keyboard.press('Escape');
  check(await page.isHidden('#menu'), 'Escape closes the menu');

  // add flows — tabs come from the dialog itself
  await page.click('#addBtn'); await page.waitForTimeout(600);
  const addTabs = await page.$$eval('[data-addtab]', b => b.map(x => x.dataset.addtab));
  for (const t of addTabs) { await page.click(`[data-addtab="${t}"]`); await page.waitForTimeout(700); await shot(page, `d10-add-${t}`); if (t === 'manual') break; }
  // editor: trainer category re-layouts
  await page.selectOption('#ed-cat', 'Trainer'); await page.waitForTimeout(400); await shot(page, 'd11-editor-trainer');
  await page.selectOption('#ed-cat', 'Pokemon'); await page.waitForTimeout(400);
  await page.click('#edSave'); await page.waitForTimeout(300);
  check(await page.isVisible('#ed-name-err'), 'saving without a name shows the name error');
  await page.fill('#ed-name', 'Sweep Testling'); await page.click('#edSave'); await settle(page);
  check(await page.evaluate(() => window.__holodex.state.cards.some(c => c.name === 'Sweep Testling')), 'manual card saved to the vault');
  await shot(page, 'd12-after-manual-save');

  // upload a full-card image -> scan mode
  await page.click('#addBtn'); await page.click('[data-addtab="upload"]');
  await page.setInputFiles('#upFile', { name: 'my-card.png', mimeType: 'image/png', buffer: fixture }); await page.waitForTimeout(1200);
  check(await page.evaluate(() => document.querySelector('[data-mode="scan"]')?.getAttribute('aria-pressed') === 'true'), 'card-ratio upload opens in Full scan mode');
  await shot(page, 'd13-upload-editor');
  await page.click('#edSave'); await settle(page);
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.source === 'Upload'); return !!(c && c.image && c.mode === 'scan'); }), 'uploaded card saved with its image');

  // online search -> real output: details + image
  await page.click('#addBtn'); await page.click('[data-addtab="search"]');
  await page.selectOption('select[name=fmt]', 'jpg');
  await page.fill('input[name=q]', 'charizard'); await page.keyboard.press('Enter'); await page.waitForTimeout(900);
  check(await page.getAttribute('.s-official a', 'href') === 'https://www.pokemon.com/us/pokemon-tcg/pokemon-cards?cardName=charizard', 'search links to the same search on pokemon.com');
  await shot(page, 'd14-search-results');
  check(await page.$$eval('.s-hit', h => h.length) === 1, 'search shows the API results');
  await page.click('.s-hit'); await page.waitForTimeout(1800); await shot(page, 'd15-online-editor');
  const ed = await page.evaluate(() => ({ name: document.querySelector('#ed-name')?.value, scan: document.querySelector('[data-mode="scan"]')?.getAttribute('aria-pressed') }));
  check(ed.name === 'Charizard' && ed.scan === 'true', 'online pick fills the editor and uses the downloaded card image');
  await page.click('#edSave'); await settle(page); await shot(page, 'd16-online-saved');
  const ch = await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c && { finish: c.finish, moves: c.attacks.length, set: c.set.name, img: !!c.image }; });
  check(ch && ch.finish === 'holo' && ch.moves === 2 && ch.set === 'Base Set' && ch.img, 'online card stored with finish, moves, set and image');
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c.image.type === 'image/jpeg' && c.imageInfo?.type === 'JPG'; }), 'JPG option stores the card image as JPEG');
  check(/^JPG · \d+×\d+/.test(await page.evaluate(() => [...document.querySelectorAll('.specs dt')].find(d => d.textContent === 'Card image')?.nextElementSibling.textContent || '')), 'details show the image format and size');
  check((await page.getAttribute('.official a', 'href') || '').endsWith('cardName=Charizard'), 'card details link to pokemon.com');
  for (const t of detailTabs) { await page.click(`#detailPanel [data-dtab="${t}"]`); await shot(page, `d17-online-detail-${t}`); }
  await page.click('#detailPanel [data-dtab="card"]');

  // edit existing card
  await page.click('[data-act="edit"]'); await page.waitForTimeout(700); await shot(page, 'd18-edit-existing');
  await page.click('#edCancel');

  // output: PNG export
  const [jpg] = await Promise.all([page.waitForEvent('download'), page.click('[data-act="jpg"]')]);
  const jpgBuf = fs.readFileSync(await jpg.path());
  check(jpgBuf[0] === 0xFF && jpgBuf[1] === 0xD8 && jpg.suggestedFilename().endsWith('.jpg'), `JPG export is a JPEG (${jpg.suggestedFilename()})`);
  const [png] = await Promise.all([page.waitForEvent('download'), page.click('[data-act="png"]')]);
  const pngBuf = fs.readFileSync(await png.path());
  check(pngBuf.readUInt32BE(16) === 1024 && pngBuf.readUInt32BE(20) === 1430, `PNG export is 1024x1430 (${png.suggestedFilename()})`);
  // output: JSON export -> import round trip
  await page.click('#menuBtn');
  const [js] = await Promise.all([page.waitForEvent('download'), page.click('#menu [data-m="export"]')]);
  const exp = JSON.parse(fs.readFileSync(await js.path(), 'utf8'));
  const n = await page.evaluate(() => window.__holodex.state.cards.length);
  check(exp.cards.length === n && exp.cards.filter(c => c.image).every(c => c.image.startsWith('data:image/')), `JSON export has all ${n} cards with embedded images`);

  // custom card back: upload -> applied -> survives reload -> reset
  await page.click('#menuBtn'); await page.click('#menu [data-m="back"]').catch(() => {});
  await page.setInputFiles('#backFile', { name: 'back.png', mimeType: 'image/png', buffer: fixture }); await page.waitForTimeout(2500); await shot(page, 'd18b-custom-back');
  check(await page.evaluate(() => new Promise(r => { const q = indexedDB.open('holodex'); q.onsuccess = () => { const g = q.result.transaction('meta').objectStore('meta').get('back'); g.onsuccess = () => r(g.result instanceof Blob); }; })), 'custom card back is saved');
  await page.click('#menuBtn'); await page.click('#menu [data-m="backreset"]'); await page.waitForTimeout(1500);
  check(await page.evaluate(() => new Promise(r => { const q = indexedDB.open('holodex'); q.onsuccess = () => { const g = q.result.transaction('meta').objectStore('meta').get('back'); g.onsuccess = () => r(!g.result); }; })), 'default card back restores');

  // gallery
  await page.click('[data-view="gallery"]'); await page.waitForTimeout(3500); await shot(page, 'd19-gallery');
  await page.click('[data-view="studio"]'); await settle(page);
  check(await page.evaluate(() => document.body.dataset.view) === 'studio', 'header switches back from gallery');

  // clear -> empty states -> import restores
  await page.click('#menuBtn'); await page.click('#menu [data-m="clear"]'); await settle(page); await shot(page, 'd20-empty-vault');
  check(await page.evaluate(() => window.__holodex.state.cards.length) === 0, 'Delete all empties the vault');
  await page.click('[data-view="gallery"]'); await page.waitForTimeout(500);
  check(await page.evaluate(() => document.body.dataset.view) === 'studio', 'gallery refuses to open on an empty vault');
  await page.setInputFiles('#importFile', { name: 'backup.json', mimeType: 'application/json', buffer: fs.readFileSync(await js.path()) });
  await page.waitForFunction(n => window.__holodex.state.cards.length === n && window.__holodex.state.sel, n, { timeout: 30000 }).catch(() => {}); await settle(page);
  await shot(page, 'd21-after-import');
  const nImp = await page.evaluate(() => window.__holodex.state.cards.length);
  check(nImp === n, `import restores all ${n} cards (got ${nImp})`);
  check(await page.evaluate(async () => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c.image instanceof Blob && c.image.size > 0; }), 'imported images come back as image data');

  // delete one card
  const before = await page.evaluate(() => window.__holodex.state.cards.length);
  await page.click('[data-act="del"]'); await page.waitForFunction(b => window.__holodex.state.cards.length === b - 1, before, { timeout: 15000 }).catch(() => {});
  check(await page.evaluate(() => window.__holodex.state.cards.length) === before - 1, 'Delete removes the selected card');
  check(errors.length === 0, 'desktop: no page errors' + (errors.length ? ' — ' + errors.join(' | ') : ''));

  /* ---------------- Mobile ---------------- */
  console.log('MOBILE 390x844');
  const m = await setup(browser, { width: 390, height: 844 }, { mobile: true });
  await shot(m.page, 'm01-studio');
  await m.page.screenshot({ path: path.join(OUT, 'm02-full.png'), fullPage: true });
  for (const t of await m.page.$$eval('.mobile-tabs [data-mtab]', b => b.map(x => x.dataset.mtab))) {
    await m.page.click(`.mobile-tabs [data-mtab="${t}"]`); await m.page.screenshot({ path: path.join(OUT, `m03-tab-${t}.png`), fullPage: true });
  }
  const overflow = await m.page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  check(!overflow, 'mobile: no horizontal page scroll');
  await m.page.click('#addBtn'); await m.page.waitForTimeout(600); await shot(m.page, 'm04-add');
  await m.page.click('[data-addtab="manual"]'); await m.page.waitForTimeout(600); await shot(m.page, 'm05-editor');
  await m.page.click('#edCancel');
  await m.page.click('[data-view="gallery"]'); await m.page.waitForTimeout(3000); await shot(m.page, 'm06-gallery');
  await m.page.click('[data-view="studio"]');
  const small = await m.page.evaluate(() => [...document.querySelectorAll('button:not([hidden]), .chip, select, input:not([type=hidden]):not([type=range]):not([type=file])')]
    .filter(e => e.offsetParent && !e.closest('.thumb,.s-hit,.cg')).map(e => [e, e.getBoundingClientRect()]).filter(([, r]) => r.height < 32 || r.width < 32).map(([e, r]) => `${e.tagName}.${e.className}(${Math.round(r.width)}x${Math.round(r.height)})`));
  check(small.length === 0, 'mobile: touch targets at least 32px' + (small.length ? ' — ' + small.slice(0, 6).join(', ') : ''));
  check(m.errors.length === 0, 'mobile: no page errors' + (m.errors.length ? ' — ' + m.errors.join(' | ') : ''));

  check(clipLog.length === 0, 'every button shows its text in full' + (clipLog.length ? '\n      ' + clipLog.join('\n      ') : ''));
  await browser.close();
  console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL CHECKS PASSED', '· screenshots in', OUT);
  process.exit(failures.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
