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
  dexId: [6], weaknesses: [{ type: 'Water', value: '×2' }], resistances: [{ type: 'Fighting', value: '-30' }], retreat: 3, image: 'https://assets.tcgdex.net/en/base/base1/4' };

async function setup(browser, viewport, { mobile = false } = {}) {
  const ctx = await browser.newContext({ viewport, acceptDownloads: true, hasTouch: mobile, isMobile: mobile });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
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
  return page.evaluate(() => [...document.querySelectorAll('button, .btn, .chip')].filter(b => b.offsetParent && getComputedStyle(b).visibility !== 'hidden' && b.textContent.trim() && !b.classList.contains('thumb')).flatMap(b => {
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
  check(await page.title() === "Ian's Pokédex" && /IAN’S POKÉDEX/.test(await page.textContent('.brand-name')), 'branded as Ian’s Pokédex');
  // first run: no seeded cards, empty slots everywhere
  await shot(page, 'd00-empty-vault');
  check(await page.evaluate(() => window.__holodex.state.cards.length) === 0, 'first run starts with an empty vault (no demo cards)');
  check(await page.$$eval('#grid .slot', s => s.length) >= 9, 'collection shows empty + slots');
  await page.click('#grid .slot'); await page.waitForTimeout(500);
  check(await page.evaluate(() => !document.getElementById('modal').hidden && document.querySelector('[data-addtab="upload"]').getAttribute('aria-selected') === 'true'), 'an empty slot opens Add card on Upload');
  await page.keyboard.press('Escape');
  await page.click('[data-view="gallery"]'); await page.waitForTimeout(2500); await shot(page, 'd00b-empty-wall');
  check(await page.evaluate(() => document.body.dataset.view) === 'gallery', 'the wall opens on an empty vault, filled with empty slots');
  await page.mouse.click(720, 450); await page.waitForTimeout(800);
  check(await page.evaluate(() => !document.getElementById('modal').hidden), 'clicking an empty slot on the wall opens Add card');
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape'); await page.waitForTimeout(800);
  await page.click('#menuBtn'); await page.click('#menu [data-m="demo"]'); await page.waitForTimeout(2500);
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
  await shot(page, 'd05-detail');
  check(await page.$$eval('#detailPanel .d-stats dt', d => d.map(x => x.textContent).join()) === 'Value,Owned,Condition', 'details panel shows the three viewer stats');
  // full-page card detail view, with links per card and Back
  await page.click('#detailPanel [data-act="details"]'); await page.waitForTimeout(1600); await shot(page, 'd05b-card-page');
  const h1 = await page.evaluate(() => location.hash);
  check(await page.evaluate(() => document.body.dataset.view) === 'detail' && /^#card-/.test(h1), `Details opens the card page with its own link (${h1})`);
  check(await page.$$eval('#cardPage .cp-sec h3', h => h.map(x => x.textContent).join()).then(t => /Moves/.test(t) && /Battle/.test(t) && /Your copy/.test(t)), 'card page shows moves, battle stats and your copy');
  const n1 = await page.textContent('#cpName'); await page.click('#cardPage [data-act="next-card"]'); await page.waitForTimeout(1400);
  check(n1 !== await page.textContent('#cpName') && h1 !== await page.evaluate(() => location.hash), 'next card updates the page and its link');
  await page.keyboard.press('ArrowLeft'); await page.waitForTimeout(1200);
  check(n1 === await page.textContent('#cpName'), 'arrow keys step through cards on the card page');
  await page.goBack(); await page.waitForTimeout(1200);
  check(await page.evaluate(() => document.body.dataset.view) === 'studio', 'browser Back returns from the card page to the studio');
  const deep = await page.evaluate(() => location.href.split('#')[0] + '#card-' + window.__holodex.state.cards[2].id);
  await page.goto(deep); await page.waitForFunction(() => window.__holodex, null, { timeout: 60000 }); await page.waitForTimeout(1500);
  check(await page.evaluate(() => document.body.dataset.view === 'detail' && window.__holodex.state.sel === window.__holodex.state.cards[2].id), 'a card link opens straight into that card page');
  await page.keyboard.press('Escape'); await page.waitForTimeout(900);
  check(await page.evaluate(() => document.body.dataset.view) === 'studio', 'Esc leaves the card page');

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
  for (const t of addTabs) { await page.click(`[data-addtab="${t}"]`); await page.waitForTimeout(700); await shot(page, `d10-add-${t}`); if (t === 'manual') break;
    if (t === 'scan'){ check(await page.isVisible('#camFallback') && await page.isVisible('label[for="camCapture"]'), 'without a live camera, Scan offers Take a photo instead');
      await page.setInputFiles('#camCapture', { name: 'camera.jpg', mimeType: 'image/png', buffer: fixture }); await page.waitForTimeout(1800);
      check(await page.isVisible('#cropSvg') && await page.evaluate(() => window.__holodex.draft.draft.source === 'Scan'), 'a photo from the device camera opens in the cropper');
      await page.click('#edBack'); await page.waitForTimeout(600); } }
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
  const cropIdle = () => page.waitForFunction(() => document.querySelector('#cropSvg') && !window.__holodex.draft.crop.busy, null, { timeout: 30000 });
  await cropIdle();
  check(await page.evaluate(() => document.querySelector('[data-mode="scan"]')?.getAttribute('aria-pressed') === 'true'), 'card-ratio upload opens in Full scan mode with the cropper');
  check(/already fills/.test(await page.textContent('#procStatus')), 'cropper says the card already fills the photo');
  await shot(page, 'd13-upload-editor');
  await page.click('#edSave'); await settle(page);
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.source === 'Upload'); return !!(c && c.image && c.mode === 'scan'); }), 'uploaded card saved with its image');

  // auto crop: a tilted card photographed on a textured table
  const photo = Buffer.from((await page.evaluate(() => { const L = window.__holodex.lab; const card = L.renderFront(window.__holodex.state.cards.find(c => c.name === 'Fernhowl') || window.__holodex.state.cards[0], null);
    const c = document.createElement('canvas'); c.width = 1600; c.height = 1200; const g = c.getContext('2d');
    g.fillStyle = '#5a3d27'; g.fillRect(0, 0, 1600, 1200); for (let i = 0; i < 9000; i++){ g.fillStyle = `rgba(${30 + Math.random()*60},${20 + Math.random()*30},10,.35)`; g.fillRect(Math.random()*1600, Math.random()*1200, 40 + Math.random()*120, 2); }
    g.save(); g.translate(820, 610); g.rotate(-.16); g.transform(1, .04, -.03, 1, 0, 0); g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 30; g.drawImage(card, -330, -460, 660, 920); g.restore();
    window.__photoCard = card; return c.toDataURL('image/jpeg', .9); })).split(',')[1], 'base64');
  fs.writeFileSync(path.join(OUT, 'fixture-photo.jpg'), photo);
  await page.click('#addBtn'); await page.click('[data-addtab="upload"]');
  await page.setInputFiles('#upFile', { name: 'table-photo.jpg', mimeType: 'image/jpeg', buffer: photo });
  await cropIdle(); await page.waitForTimeout(400);
  await shot(page, 'd13b-cropper');
  const lv = await page.evaluate(() => { const a = document.querySelector('.crop-src .crop-box').getBoundingClientRect(), b = document.querySelector('.crop-out .crop-box').getBoundingClientRect(); return {dt: Math.abs(a.top - b.top), dh: Math.abs(a.height - b.height), side: b.left >= a.right - 1}; });
  check(lv.dt < 2 && lv.dh < 2 && lv.side, `photo and card preview sit side by side at the same height (${JSON.stringify(lv)})`);
  const ac = await page.evaluate(() => { const {draftImg} = window.__holodex.draft; const ref = window.__photoCard;
    const sample = (img, w, h) => { const c = document.createElement('canvas'); c.width = 16; c.height = 22; const g = c.getContext('2d'); g.drawImage(img, w*.08, h*.08, w*.84, h*.84, 0, 0, 16, 22); return g.getImageData(0, 0, 16, 22).data; };
    const a = sample(draftImg, draftImg.width, draftImg.height), b = sample(ref, ref.width, ref.height); let e = 0; for (let i = 0; i < a.length; i += 4) e += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
    return {found: /Card found/.test(document.querySelector('#procStatus').textContent), w: draftImg.width, h: draftImg.height, err: e/(a.length/4)/3}; });
  check(ac.found && ac.w === 1024 && ac.h === 1430, `auto-detect frames the tilted card and straightens it to the card face (${JSON.stringify(ac)})`);
  check(ac.err < 40, `straightened photo matches the original card (mean error ${ac.err.toFixed(1)}/255)`);
  // straighten: rotate the photo under the frame, then re-detect at that angle
  await page.evaluate(() => { const r = document.querySelector('#cropAngle'); r.value = '12'; r.dispatchEvent(new Event('input', {bubbles:true})); });
  await cropIdle(); await shot(page, 'd13c-straighten');
  check(await page.evaluate(() => window.__holodex.draft.draft.crop.angle === 12 && document.querySelector('#cropAngleOut').textContent === '12.0°'), 'Straighten slider rotates the photo (12°)');
  await page.click('[data-crop="auto"]'); await cropIdle();
  check(/Card found/.test(await page.textContent('#procStatus')), 'auto-detect still finds the card after rotating');
  await page.click('[data-crop="rot90"]'); await cropIdle();
  check(await page.evaluate(() => window.__holodex.draft.draft.crop.rot90 === 1), 'Rotate 90° turns the photo');
  await page.click('[data-crop="rot90"]'); await page.click('[data-crop="rot90"]'); await page.click('[data-crop="rot90"]'); await cropIdle();
  await page.evaluate(() => { const r = document.querySelector('#cropAngle'); r.value = '0'; r.dispatchEvent(new Event('input', {bubbles:true})); });
  await page.click('[data-crop="auto"]'); await cropIdle();
  // drag a corner: the frame moves and the card face re-renders
  const h0 = await page.locator('#cropSvg [data-corner="0"]').boundingBox(); const q0 = await page.evaluate(() => JSON.stringify(window.__holodex.draft.draft.crop.q[0]));
  const rev0 = await page.evaluate(() => window.__holodex.draft.draft.imageInfo.kb);
  await page.mouse.move(h0.x + h0.width/2, h0.y + h0.height/2); await page.mouse.down(); await page.mouse.move(h0.x + h0.width/2 - 30, h0.y + h0.height/2 - 24, {steps:6}); await page.mouse.up();
  await cropIdle(); await shot(page, 'd13d-corner-drag');
  check(await page.evaluate(q => JSON.stringify(window.__holodex.draft.draft.crop.q[0]) !== q, q0), 'dragging a corner moves the crop frame');
  check(await page.evaluate(() => window.__holodex.draft.draftImg.width === 1024), 'the card face re-renders after the drag');
  await page.focus('#cropSvg [data-corner="2"]'); await page.keyboard.press('ArrowRight'); await cropIdle();
  await page.click('[data-crop="enhance"]'); await cropIdle();
  check(await page.evaluate(() => window.__holodex.draft.draft.crop.enhance === false), 'Enhance can be switched off');
  await page.click('[data-crop="enhance"]'); await cropIdle();
  await page.click('#edSave'); await settle(page); await shot(page, 'd13e-cropped-on-3d');
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.name === 'table photo'); return c && c.original instanceof Blob && Array.isArray(c.crop?.q); }), 'the original photo and frame are kept with the card');
  await page.click('#detailPanel [data-act="edit"]'); await page.waitForTimeout(1500); await cropIdle().catch(() => {});
  check(await page.isVisible('#cropSvg'), 'Edit reopens the cropper to re-crop');
  await page.click('#edCancel');
  check(await page.evaluate(() => window.__holodex.state.cards.some(c => c.name === 'table photo' && c.mode === 'scan')), 'auto-cropped photo saved as a full-scan card');

  // online search -> real output: details + image
  await page.click('#addBtn'); await page.click('[data-addtab="search"]');
  await page.selectOption('select[name=fmt]', 'jpg');
  await page.fill('input[name=q]', 'charizard'); await page.keyboard.press('Enter'); await page.waitForTimeout(900);
  check(await page.getAttribute('.s-official a', 'href') === 'https://www.pokemon.com/us/pokemon-tcg/pokemon-cards?cardName=charizard', 'search links to the same search on pokemon.com');
  await shot(page, 'd14-search-results');
  check(await page.$$eval('.s-hit', h => h.length) === 1, 'search shows the API results');
  await page.click('button.s-hit'); await page.waitForSelector('#ed-name', { timeout: 30000 }); await page.waitForFunction(() => !window.__holodex.draft.crop.busy, null, { timeout: 30000 }); await page.waitForTimeout(400); await shot(page, 'd15-online-editor');
  const ed = await page.evaluate(() => ({ name: document.querySelector('#ed-name')?.value, scan: document.querySelector('[data-mode="scan"]')?.getAttribute('aria-pressed') }));
  check(ed.name === 'Charizard' && ed.scan === 'true', 'online pick fills the editor and uses the downloaded card image');
  check(await page.inputValue('#ed-dex') === '6', 'online lookup fills the Pokédex number');
  await page.click('#edSave'); await settle(page); await shot(page, 'd16-online-saved');
  check(/No\. 006/.test(await page.textContent('#detailPanel .eyebrow')), 'details lead with the Pokédex number');
  check(/^1\//.test(await page.textContent('#stats .stat:nth-child(3) b')), 'species caught counts the new Pokémon');
  await page.fill('#q', '#6'); await page.waitForTimeout(500);
  check(await page.$$eval('#grid .thumb', t => t.length) === 1, 'searching #6 finds the card by Pokédex number');
  await page.fill('#q', ''); await page.selectOption('#sort', 'dex'); await page.waitForTimeout(500);
  check(await page.evaluate(() => { const id = document.querySelector('#grid .thumb')?.dataset.id; return window.__holodex.state.cards.find(c => c.id === id)?.name; }) === 'Charizard', 'Pokédex-number sort puts numbered cards first');
  await page.selectOption('#sort', 'recent');
  const ch = await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c && { finish: c.finish, moves: c.attacks.length, set: c.set.name, img: !!c.image }; });
  check(ch && ch.finish === 'holo' && ch.moves === 2 && ch.set === 'Base Set' && ch.img, 'online card stored with finish, moves, set and image');
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c.image.type === 'image/jpeg' && c.imageInfo?.type === 'JPG'; }), 'JPG option stores the card image as JPEG');
  await shot(page, 'd17-online-detail');

  // edit existing card
  await page.click('[data-act="edit"]'); await page.waitForTimeout(700); await shot(page, 'd18-edit-existing');
  check(/^JPG · \d+×\d+/.test(await page.textContent('#imgInfo') || ''), 'the editor shows the image format and size');
  await page.fill('#ed-val', '99.99'); await page.fill('#ed-notes', 'Pulled from a booster in 1999'); await page.click('#edSave'); await page.waitForTimeout(1200);
  check(await page.evaluate(() => { const c = window.__holodex.state.cards.find(c => c.id === window.__holodex.state.sel); return c.value === '99.99' && /booster/.test(c.notes); }), 'value and notes are edited in the editor (moved out of the details panel)');
  check((await page.textContent('#detailPanel .d-stats dd')).includes('99.99'), 'details panel shows the edited value');

  // output: PNG export
  await page.click('[data-act="export"]'); await page.waitForTimeout(800);
  const [jpg] = await Promise.all([page.waitForEvent('download'), page.click('#dlJpg')]);
  const jpgBuf = fs.readFileSync(await jpg.path());
  check(jpgBuf[0] === 0xFF && jpgBuf[1] === 0xD8 && jpg.suggestedFilename().endsWith('.jpg'), `JPG export is a JPEG (${jpg.suggestedFilename()})`);
  await shot(page, 'd18c-export-dialog');
  const [png] = await Promise.all([page.waitForEvent('download'), page.click('#dlPng')]);
  const pngBuf = fs.readFileSync(await png.path());
  check(pngBuf.readUInt32BE(16) === 1024 && pngBuf.readUInt32BE(20) === 1430, `PNG export is 1024x1430 (${png.suggestedFilename()})`); await page.click('#dlClose');
  // output: JSON export -> import round trip
  await page.click('#menuBtn');
  await page.click('#menu [data-m="export"]'); await page.waitForSelector('#dlAgain');
  const [js] = await Promise.all([page.waitForEvent('download'), page.click('#dlAgain')]);
  const exp = JSON.parse(fs.readFileSync(await js.path(), 'utf8')); await page.click('#dlClose');
  const n = await page.evaluate(() => window.__holodex.state.cards.length);
  check(exp.cards.length === n && exp.cards.filter(c => c.image).every(c => c.image.startsWith('data:image/')), `JSON export has all ${n} cards with embedded images`);

  // custom card back: upload -> applied -> survives reload -> reset
  await page.click('#backBtn'); await page.waitForTimeout(500);
  check(await page.isVisible('#backPreview') && await page.isDisabled('#backDefault'), 'the dock’s card-back button opens the card-back dialog');
  await page.setInputFiles('#backFile', { name: 'back.png', mimeType: 'image/png', buffer: fixture }); await page.waitForTimeout(2500); await shot(page, 'd18b-custom-back');
  check(await page.evaluate(() => new Promise(r => { const q = indexedDB.open('holodex'); q.onsuccess = () => { const g = q.result.transaction('meta').objectStore('meta').get('back'); g.onsuccess = () => r(g.result instanceof Blob); }; })), 'custom card back is saved');
  check(!(await page.isDisabled('#backDefault')), 'Use default back becomes available once a custom back is set');
  await page.click('#backDefault'); await page.waitForTimeout(1500); await page.click('#backDone');
  check(await page.evaluate(() => new Promise(r => { const q = indexedDB.open('holodex'); q.onsuccess = () => { const g = q.result.transaction('meta').objectStore('meta').get('back'); g.onsuccess = () => r(!g.result); }; })), 'default card back restores');

  // gallery
  await page.click('[data-view="gallery"]'); await page.waitForTimeout(250); await shot(page, 'd19a-gallery-entering'); await page.waitForTimeout(3000); await shot(page, 'd19-gallery');
  await page.click('[data-view="studio"]'); await settle(page);
  check(await page.evaluate(() => document.body.dataset.view) === 'studio', 'header switches back from gallery');
  // scroll out of the studio into the grid, then click a tile to dive back in
  const box = await page.locator('#stage canvas.gl').boundingBox();
  await page.mouse.move(box.x + box.width/2, box.y + box.height/2); for (let i = 0; i < 12; i++){ await page.mouse.wheel(0, 120); await page.waitForTimeout(30); }
  await page.waitForTimeout(1500); check(await page.evaluate(() => document.body.dataset.view) === 'gallery', 'scrolling out past the closest zoom opens the grid');
  const before2 = await page.evaluate(() => window.__holodex.state.sel);
  await page.waitForTimeout(1500); await page.mouse.click(720 + 260, 450); await page.waitForTimeout(250); await shot(page, 'd19b-quick-opening'); await page.waitForTimeout(900);
  check(await page.isVisible('#quick') && await page.evaluate(() => document.body.dataset.view) === 'gallery', 'clicking a wall tile opens the floating quick view');
  await page.waitForTimeout(600); await shot(page, 'd19c-quick-view');
  check(await page.evaluate(() => !!document.querySelector('#qvCard canvas.gl')), 'quick view shows the card as a live 3D render');
  const qb = await page.locator('#qvCard').boundingBox();
  await page.mouse.move(qb.x + qb.width/2, qb.y + qb.height/2); await page.mouse.down(); await page.mouse.move(qb.x + qb.width/2 + 140, qb.y + qb.height/2, {steps:8});
  const spun = await page.evaluate(() => window.__holodex.qv.stage.rotY); await shot(page, 'd19c2-quick-spin'); await page.mouse.up();
  check(Math.abs(spun) > .3, `dragging spins the quick-view card in 3D (${spun.toFixed(2)} rad)`);
  check(!(await page.$('#qvFull')), 'the Full view button is gone');
  const qn1 = await page.textContent('#qvName'); await page.click('#qvNext'); await page.waitForTimeout(600);
  check(qn1 !== await page.textContent('#qvName'), 'quick view steps to the next card');
  await page.click('#qvDetails'); await page.waitForTimeout(1500);
  check(await page.evaluate(() => document.body.dataset.view) === 'detail', 'quick view Details opens the card page');
  await page.click('[data-view="gallery"]'); await page.waitForTimeout(2500); await page.mouse.click(720 + 260, 450); await page.waitForTimeout(1200);
  await page.keyboard.press('Escape'); await page.waitForTimeout(700);
  check(await page.isHidden('#quick') && await page.evaluate(() => document.body.dataset.view) === 'gallery', 'Escape returns from quick view to the wall');
  await page.mouse.move(720 + 260, 450); for (let i = 0; i < 22; i++){ await page.mouse.wheel(0, -120); await page.waitForTimeout(30); } await page.waitForTimeout(1200);
  const zi = await page.evaluate(() => ({view:document.body.dataset.view, quick:!document.getElementById('quick').hidden, add:!document.getElementById('modal').hidden}));
  check(zi.view === 'gallery' && (zi.quick || zi.add), `zooming into a tile opens its quick view, or Add card on an empty slot, never the studio (${JSON.stringify(zi)})`);
  if (zi.add) await page.keyboard.press('Escape');
  await page.keyboard.press('Escape'); await page.waitForTimeout(700);
  await page.click('[data-view="studio"]'); await page.waitForTimeout(800);
  await page.keyboard.press('g'); await page.waitForTimeout(1500); check(await page.evaluate(() => document.body.dataset.view) === 'gallery', 'G toggles the grid');
  await page.keyboard.press('Escape'); await page.waitForTimeout(800);

  // clear -> empty states -> import restores
  await page.click('#menuBtn'); await page.click('#menu [data-m="clear"]'); await page.click('#confirmOk'); await settle(page); await shot(page, 'd20-empty-vault');
  check(await page.evaluate(() => window.__holodex.state.cards.length) === 0, 'Delete all empties the vault');
  check(await page.$$eval('#grid .slot', s => s.length) >= 9, 'an emptied vault shows empty slots again');
  await page.setInputFiles('#importFile', { name: 'backup.json', mimeType: 'application/json', buffer: fs.readFileSync(await js.path()) });
  await page.waitForFunction(n => window.__holodex.state.cards.length === n && window.__holodex.state.sel, n, { timeout: 30000 }).catch(() => {}); await settle(page);
  await shot(page, 'd21-after-import');
  const nImp = await page.evaluate(() => window.__holodex.state.cards.length);
  check(nImp === n, `import restores all ${n} cards (got ${nImp})`);
  check(await page.evaluate(async () => { const c = window.__holodex.state.cards.find(c => c.name === 'Charizard'); return c.image instanceof Blob && c.image.size > 0; }), 'imported images come back as image data');

  // delete one card
  const before = await page.evaluate(() => window.__holodex.state.cards.length);
  await page.click('[data-act="del"]'); await shot(page, 'd22-confirm-delete'); await page.click('#confirmOk'); await page.waitForFunction(b => window.__holodex.state.cards.length === b - 1, before, { timeout: 15000 }).catch(() => {});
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
  await m.page.click('#menuBtn'); await m.page.click('#menu [data-m="demo"]'); await m.page.waitForTimeout(2500);
  await m.page.click('.mobile-tabs [data-mtab="details"]'); await m.page.click('#detailPanel [data-act="details"]'); await m.page.waitForTimeout(1500);
  await m.page.screenshot({ path: path.join(OUT, 'm07-card-page.png'), fullPage: true });
  check(await m.page.evaluate(() => document.body.dataset.view) === 'detail', 'mobile: Details opens the card page');
  await m.page.click('#cardPage [data-act="back"]'); await m.page.waitForTimeout(800);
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
