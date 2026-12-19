// App-Auswahl und ausstehende Adapterabfragen. Nur lokale Funktionsmodelle,
// keine Browserprofile, keine Netzwerkzugriffe.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function section(name, start, end) {
  const text = fs.readFileSync(path.join(__dirname, '..', 'src', name + '.js'), 'utf8');
  const a = text.indexOf(start), b = end ? text.indexOf(end, a) : text.length;
  assert(a >= 0 && b > a, name);
  return text.slice(a, b);
}

const output = [
  section('080-helper-app', '  async function finalUrl('),
  section('090-oeffnen-download', '  async function sendVideoToApp(', '  function openExternal('),
  section('180-player-bedienung', '    let appPending', "    vid.addEventListener('loadeddata'"),
  section('270-links-teilen', '  let ttLog', '  function fbVideoId('),
  section('270-links-teilen', '  const IG_ALPHA', '  function onDownload('),
  section('060-quellen-zuordnung', '  const hdCache', '  let lastVia'),
].join('\n');

const target = 'https://media.test/clip.mp4';
const id = '7123456789123456789';
function model(site) {
  const net = [], sent = [];
  const st = { mode: 'capture', cur: '' };
  const ctx = {
    st, vp: st, orig: { duration: 10 }, playerGeneration: 1, generation: 1,
    IG: site === 'ig', TT: site === 'tt', IS_KADRI: true, DOWNLOAD_ONLY: false,
    CONFIG: {}, rawFetch: null, location: { origin: 'https://page.test', hostname: 'facebook.com' },
    IG_POST_RE: /\/p\/(\w+)/, postUrlFor: () => '/p/abcde/', ttInfo: () => ({ id }),
    playerOutputContext: current => current, mediaOutputFor: (u, current) => current,
    playbackAllowed: () => true, needsResolve: () => true, gmXhr: () => null,
    toast() {}, closePlayer() { ctx.vp = null; },
    openExternal(u, v, pkg, msg, fallback, allowed) { if (allowed(u)) sent.push(u); },
    startAt: new Map(), assetFor: () => ({ asset: id, sure: true }), metaFor: (v, ids) => ids.push(id),
    fetch(url, init) {
      net.push({ url, init });
      return new Promise(resolve => { ctx.reply = resolve; });
    },
  };
  vm.runInNewContext(output, ctx);
  return { ctx, net, sent };
}

async function run() {
  for (const site of ['ig', 'tt']) {
    const { ctx, net, sent } = model(site);
    const item = ctx.appMenuItem();
    assert.equal(item.trusted, true);
    assert.equal(net.length, 0);
    const pending = item.fn();
    await ctx.appMenuItem().fn();
    assert.equal(net.length, 1);
    assert.equal(new URL(net[0].url).origin, ctx.location.origin);
    assert.equal(net[0].init.credentials, 'same-origin');
    assert.equal(net[0].init.redirect, 'error');
    ctx.reply({ ok: true, json: () => ({ items: [{ video_url: target, video_duration: 10 }] }),
      text: () => '<script id="SIGI_STATE">' + JSON.stringify({ id, video: { playAddr: target } }) + '</script>' });
    await pending;
    assert.deepEqual(sent, [target]);
    assert.equal(ctx.vp, null);
    console.log('PASS', site, 'explicit only, single request and output');

    const late = model(site);
    const request = late.ctx.appMenuItem().fn();
    late.ctx.closePlayer();
    late.ctx.reply({ ok: false, status: 404 });
    await request;
    assert.equal(late.net.length, 1);
    assert.deepEqual(late.sent, []);
    console.log('PASS', site, 'no retry or output after close');
  }
  {
    const { ctx, net, sent } = model('');
    ctx.st.mode = 'own';
    ctx.st.cur = target;
    await ctx.appMenuItem().fn();
    assert.equal(net.length, 0);
    assert.deepEqual(sent, []);
    assert.equal(ctx.vp, ctx.st);
    console.log('PASS missing bridge stops before fetch and handoff');
  }
  {
    const { ctx, net } = model('');
    ctx.vp = null;
    const request = ctx.fetchHD(ctx.orig);
    assert.equal(net.length, 1);
    assert.equal(net[0].init.redirect, 'error');
    ctx.playerGeneration++;
    ctx.reply({ ok: false, status: 404 });
    await request;
    assert.equal(net.length, 1);
    console.log('PASS no late HD retry after another opening');
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
