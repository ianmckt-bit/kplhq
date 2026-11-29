#!/usr/bin/env node
/*
 * Persistence test: the collection must survive closing the page, losing the browser's local
 * storage, and moving between devices.
 *
 * A stand-in for the published page's `db` + `assets` + `user` capabilities (window.claude.use)
 * keeps its data in localStorage, so it outlives page loads exactly like the account does, while
 * the app's own IndexedDB copy can be wiped to simulate a cleared browser or a new device.
 *
 *   THREE_LOCAL=/path/to/node_modules/three node holodex/tests/persistence.cjs
 */
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const APP = 'file://' + path.resolve(__dirname, '../index.html');
const OUT = process.env.SWEEP_OUT || path.resolve(__dirname, 'out'); fs.mkdirSync(OUT, { recursive: true });
const failures = []; const check = (ok, msg) => { console.log(ok ? '  ok  ' : '  FAIL', msg); if (!ok) failures.push(msg); };

// --- the stand-in account (runs in the page before the app) ---
const MOCK = ({ owner }) => {
  const K = 'mock-account';
  const st = () => JSON.parse(localStorage.getItem(K) || '{"docs":{},"assets":{}}');
  const put = s => localStorage.setItem(K, JSON.stringify(s));
  const listeners = new Set();
  const emit = () => listeners.forEach(l => l());
  const docSnap = (id, data) => ({ id, exists: !!data, data: () => data, metadata: { fromCache: false, hasPendingWrites: false } });
  const db = {
    doc(p){ return {
      async get(){ const d = st().docs[p]; return docSnap(p.split('/').pop(), d); },
      async set(data){ const s = st(); s.docs[p] = JSON.parse(JSON.stringify(data)); put(s); setTimeout(emit, 20); },
      async delete(){ const s = st(); delete s.docs[p]; put(s); setTimeout(emit, 20); } }; },
    collection(c){ return { onSnapshot(next){
      let last = new Map();
      const run = () => { const docs = Object.entries(st().docs).filter(([k]) => k.startsWith(c + '/') && k.split('/').length === 2).map(([k, v]) => docSnap(k.split('/')[1], v));
        const now = new Map(docs.map(d => [d.id, JSON.stringify(d.data())])); const changes = [];
        docs.forEach(d => { if (!last.has(d.id)) changes.push({ type: 'added', doc: d }); else if (last.get(d.id) !== now.get(d.id)) changes.push({ type: 'modified', doc: d }); });
        [...last.keys()].forEach(id => { if (!now.has(id)) changes.push({ type: 'removed', doc: docSnap(id, {}) }); });
        last = now; if (changes.length || !run.once){ run.once = true; next({ docs, size: docs.length, empty: !docs.length, docChanges: () => changes, metadata: { fromCache: false, hasPendingWrites: false } }); } };
      listeners.add(run); setTimeout(run, 50); return () => listeners.delete(run); } }; }
  };
  const assets = {
    async upload(blob){ const url = await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(blob); });
      const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join(''); const s = st(); s.assets[id] = url; put(s); return { id, url: '/_blob/' + id }; },
    async delete(id){ const s = st(); const had = !!s.assets[id]; delete s.assets[id]; put(s); return { deleted: had }; }
  };
  const user = { isOwner: async () => owner, can: async () => owner, canEdit: async () => owner };
  const realFetch = window.fetch.bind(window);
  window.fetch = (u, o) => { const s = String(u); if (s.startsWith('/_blob/')){ const d = st().assets[s.slice(7)]; return d ? realFetch(d) : Promise.resolve(new Response('', { status: 404 })); } return realFetch(u, o); };
  window.claude = { use: async n => ({ db, assets: owner ? assets : null, user })[n] ?? null };
};

async function page(ctx){
  const p = await ctx.newPage(); const errors = [];
  p.on('pageerror', e => errors.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
  if (process.env.THREE_LOCAL) await p.route('https://cdn.jsdelivr.net/npm/three@0.160.0/**', r => r.fulfill({ path: path.join(process.env.THREE_LOCAL, r.request().url().split('three@0.160.0/')[1]), contentType: 'application/javascript' }));
  await p.route('https://fonts.googleapis.com/**', r => r.fulfill({ body: '', contentType: 'text/css' }));
  await p.goto(APP); await p.waitForFunction(() => window.__holodex, null, { timeout: 60000 }); await p.waitForTimeout(800);
  p.errors = errors; return p;
}
const idle = p => p.waitForFunction(() => { const c = window.__holodex.cloud; return c.ready && !c.pending; }, null, { timeout: 60000 });
const account = p => p.evaluate(() => { const s = JSON.parse(localStorage.getItem('mock-account') || '{"docs":{},"assets":{}}'); return { cards: Object.keys(s.docs).filter(k => k.startsWith('cards/')).length, assets: Object.keys(s.assets).length, back: s.docs['meta/settings'] }; });
const wipeLocal = p => p.evaluate(() => new Promise(r => { const q = indexedDB.deleteDatabase('holodex'); q.onsuccess = q.onerror = q.onblocked = () => r(); }));
const leave = async p => { await p.close({ runBeforeUnload: false }); };

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(MOCK, { owner: true });

  console.log('1. saving to the account');
  let p = await page(ctx); await idle(p);
  check(await p.textContent('#syncState') === 'Saved to your account', 'header says the collection is saved to the account');
  await p.click('#menuBtn'); await p.click('#menu [data-m="demo"]'); await p.waitForTimeout(1500); await idle(p);
  const fixture = Buffer.from((await p.evaluate(() => { const c = document.createElement('canvas'); c.width = 630; c.height = 880; const g = c.getContext('2d'); g.fillStyle = '#3a6'; g.fillRect(0, 0, 630, 880); g.fillStyle = '#fff'; g.font = 'bold 70px sans-serif'; g.fillText('MY CARD', 140, 440); return c.toDataURL('image/png'); })).split(',')[1], 'base64');
  await p.click('#addBtn'); await p.click('[data-addtab="upload"]'); await p.setInputFiles('#upFile', { name: 'pikachu-photo.png', mimeType: 'image/png', buffer: fixture });
  await p.waitForFunction(() => document.querySelector('#cropSvg') && !window.__holodex.draft.crop.busy, null, { timeout: 30000 });
  await p.click('#edSave'); await p.waitForTimeout(800); await idle(p);
  let acc = await account(p);
  check(acc.cards === 9, `all 9 cards are in the account (${acc.cards})`);
  check(acc.assets >= 2, `the photo card's image and original photo are in the account's file store (${acc.assets} files)`);
  await p.click('#backBtn'); await p.setInputFiles('#backFile', { name: 'back.png', mimeType: 'image/png', buffer: fixture }); await p.waitForTimeout(1500); await idle(p); await p.click('#backDone');
  check(!!(await account(p)).back?.backAsset, 'the card back is saved to the account');
  await p.evaluate(() => { const c = window.__holodex.state.cards.find(x => x.name === 'Emberkit'); c.qty = 3; }); await p.evaluate(() => window.__holodex.state.cards.find(x => x.name === 'Emberkit')).then(() => {});
  await p.click('#grid .thumb'); await p.waitForTimeout(400);
  check(p.errors.length === 0, 'no page errors' + (p.errors.length ? ' — ' + p.errors.join(' | ') : ''));

  console.log('2. exit, then come back with this browser’s storage wiped (cleared data / new device)');
  await wipeLocal(p); await leave(p);
  p = await page(ctx); await idle(p); await p.waitForTimeout(1500);
  const names = await p.evaluate(() => window.__holodex.state.cards.map(c => c.name).sort());
  check(names.length === 9 && names.includes('pikachu photo') && names.includes('Obsidrake'), `every card comes back from the account (${names.length})`);
  const img = await p.evaluate(async () => { const c = window.__holodex.state.cards.find(x => x.name === 'pikachu photo'); await window.__holodex.lab.renderFront(c, null); const r = await fetch('/_blob/' + c.imageAsset); return {ok: r.ok, type: (await r.blob()).type, mode: c.mode}; });
  check(img.ok && /image/.test(img.type) && img.mode === 'scan', 'the photo card’s image is restored from the file store');
  await p.waitForTimeout(1500); await p.screenshot({ path: path.join(OUT, 'p01-restored.png') });
  check(await p.$$eval('#grid .thumb img', i => i.length) === 9, 'restored cards render in the collection');
  check(await p.evaluate(async () => !!(await new Promise(r => { const q = indexedDB.open('holodex'); q.onsuccess = () => { const g = q.result.transaction('meta').objectStore('meta').get('back'); g.onsuccess = () => r(g.result); }; }))), 'the card back is restored from the account');
  await p.click('#grid .thumb'); await p.click('#detailPanel [data-act="edit"]'); await p.waitForTimeout(2500);
  check(await p.isVisible('#cropSvg'), 'the original photo comes back too, so the card can still be re-cropped');
  await p.click('#edCancel');

  console.log('3. cards saved only on this device are uploaded');
  await p.evaluate(() => localStorage.removeItem('mock-account')); await leave(p);
  p = await page(ctx); await idle(p); await p.waitForTimeout(2500); await idle(p);
  acc = await account(p);
  check(acc.cards === 9, `the 9 cards kept on this device are uploaded to an empty account (${acc.cards})`);

  console.log('4. an unsaved card survives closing the page');
  await p.click('#addBtn'); await p.click('[data-addtab="manual"]'); await p.waitForTimeout(500);
  await p.fill('#ed-name', 'Half-finished Mew'); await p.waitForTimeout(1200);
  check(await p.evaluate(() => { let fired = false; const ev = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(ev); return ev.defaultPrevented; }), 'leaving with the editor open asks before closing');
  await leave(p);
  p = await page(ctx); await p.waitForSelector('#confirmOk', { timeout: 20000 }).catch(() => {});
  check(/Half-finished Mew/.test(await p.textContent('#modalBody').catch(() => '')), 'reopening offers to resume the unsaved card');
  await p.click('#confirmOk'); await p.waitForTimeout(1500);
  check(await p.inputValue('#ed-name').catch(() => '') === 'Half-finished Mew', 'Resume brings the card back into the editor');
  await p.click('#edSave'); await p.waitForTimeout(800); await idle(p);
  check((await account(p)).cards === 10, 'the resumed card saves to the account');

  console.log('5. deletes reach the account');
  await p.click('#grid .thumb'); await p.click('#detailPanel [data-act="del"]'); await p.click('#confirmOk'); await p.waitForTimeout(800); await idle(p);
  check((await account(p)).cards === 9, 'deleting a card removes it from the account');
  await leave(p);

  console.log('6. someone the page is shared with');
  const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx2.addInitScript(MOCK, { owner: false });
  await ctx2.addInitScript(s => { if (!localStorage.getItem('mock-account')) localStorage.setItem('mock-account', s); }, JSON.stringify({ docs: { 'cards/x1': { id: 'x1', name: 'Shared Snorlax', types: ['Colorless'], category: 'Pokemon', attacks: [], rev: 1, addedAt: 1, updatedAt: 1, mode: 'template', finish: 'holo', qty: 1 } }, assets: {} }));
  const v = await page(ctx2); await v.waitForTimeout(2000);
  check(await v.evaluate(() => document.body.classList.contains('readonly')) && await v.isHidden('#addBtn'), 'a viewer who isn’t the owner gets a view-only Pokédex');
  check(await v.textContent('#syncState') === 'View only', 'and the header says so');
  check((await v.evaluate(() => window.__holodex.state.cards.map(c => c.name))).includes('Shared Snorlax'), 'they see the owner’s cards');

  await browser.close();
  console.log(failures.length ? `\n${failures.length} FAILED` : '\nALL PERSISTENCE CHECKS PASSED');
  process.exit(failures.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
