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

const directUrl = section('180-player-bedienung', '    const directUrl = ', '\n');
const output = [
  directUrl,
  section('045-media-source', '  const MEDIA_LIMITS', '  function mediaKindOf'),
  section('080-helper-app', '  function finalUrlGM('),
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
    playbackAllowed: () => true, PLAYLIST_RE: /\.m3u8(\?|#|$)/i, mediaIsDashManifest: () => false, needsResolve: () => true, gmXhr: () => null,
    toast() {}, closePlayer() { ctx.vp = null; },
    openExternal(u, v, pkg, msg, fallback, allowed) { if (allowed(u)) sent.push(u); },
    startAt: new Map(), assetFor: () => ({ asset: id, sure: true }), metaFor: (v, ids) => ids.push(id),
    origLen: o => o.duration,
    fetch(url, init) {
      net.push({ url, init });
      return new Promise(resolve => { ctx.reply = resolve; });
    },
  };
  vm.runInNewContext(output, ctx);
  return { ctx, net, sent };
}

async function run() {
  const ok = { readyState: 4, status: 206, finalUrl: target };
  for (const [name, result] of Object.entries({
    'identical': ok, 'redirect': { ...ok, status: 200, finalUrl: target + '?final' },
    'zero': { ...ok, status: 0 }, 'redirect only': { ...ok, status: 302 }, 'http': { ...ok, status: 403 },
    'empty': { ...ok, status: 204 }, 'no URL': { status: 200 }, 'no status': { finalUrl: target },
    'invalid': { ...ok, finalUrl: 'data:,no' }, 'partial': { ...ok, readyState: 2 },
    'error': { ...ok, error: 'network' }, 'protection': { ...ok, kadriError: 'protection' },
    'abort': 'onabort', 'timeout': 'ontimeout', 'boundary': 'onerror', 'throw': 'throw',
    'watchdog': 'watchdog', 'delayed': 'delayed', 'changed': 'changed',
  })) {
    const { ctx, net, sent } = model('');
    let order, alarm, now = 0, calls = 0, active = true;
    const notes = [];
    Object.assign(ctx, { URL, lastResolve: '', ownSite: () => true, sessionWish: () => true, mediaReferrer: () => '',
      hostOf: u => new URL(u).hostname, performance: { now: () => now },
      setTimeout: fn => { alarm = fn; }, clearTimeout() {}, toast: t => notes.push(t),
      gmXhr: () => o => {
        calls++;
        order = o;
        if (result === 'throw') throw Error('closed');
        return { abort() { o.onabort(); } };
      },
    });
    const promise = ctx.sendVideoToApp(ctx.orig, () => active, { url: target });
    assert.equal(calls, 1);
    for (const readyState of [2, 4]) order.onreadystatechange?.({ ...ok, readyState });
    if (result === 'watchdog') alarm();
    else if (result === 'delayed') { now = 4001; order.onload(ok); }
    else if (result === 'changed') { active = false; order.onload(ok); }
    else if (typeof result !== 'string') order.onload(result);
    else if (result !== 'throw') order[result]({ ...ok, kadriError: 'boundary' });
    order.onload(ok); // spät, auch nach Fehler oder Zeitgrenze
    await promise;
    const success = name === 'identical' || name === 'redirect';
    assert.deepEqual(sent, success ? [result.finalUrl] : [], name);
    assert.equal(net.length, 0);
    assert.equal(notes.length, success || !active ? 1 : 2);
    console.log('PASS completion', name);
  }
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
  // Firefox, große Datei: Kadri zeigt das Video der Seite selbst (src/170 pageTake) – dieselbe Auflösung vor der Übergabe, gebunden an genau diese Datei
  for (const change of ['', 'other source', 'refused']) {
    const { ctx, net, sent } = model('');
    let order;
    ctx.st.mode = 'direct'; ctx.st.pageSrc = target; ctx.orig.currentSrc = target;
    Object.assign(ctx, { URL, lastResolve: '', ownSite: () => true, sessionWish: () => true, mediaReferrer: () => '',
      hostOf: u => new URL(u).hostname, performance: { now: () => 0 }, setTimeout: () => 0, clearTimeout() {}, gmXhr: () => o => { order = o; return { abort() {} }; } });
    const request = ctx.appMenuItem().fn();
    assert.equal(order.url, target);
    if (change === 'other source') ctx.orig.currentSrc = target + '?2';
    order.onload(change === 'refused' ? { ...ok, status: 403 } : ok);
    await request;
    assert.deepEqual(sent, change ? [] : [target]);
    assert.equal(net.length, 0);
    console.log('PASS page video', change || 'resolved and handed over');
  }
  for (const st of [{ pageSrc: '' }, { pageSrc: target + '?old' }]) {
    const { ctx } = model('');
    Object.assign(ctx.st, { mode: 'direct' }, st); ctx.orig.currentSrc = target;
    assert.equal(ctx.appMenuItem(), null);
    console.log('PASS page video without proof offers no app');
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
