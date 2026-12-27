// Kadri – Menü hinter dem Puzzle-Symbol: an/aus für die Seite, Diagnose, Einstellungen, Zustand von Kadri Helper.
'use strict';
(async () => {
  const app = document.getElementById('app');
  document.getElementById('ver').textContent = api.runtime.getManifest().version;
  let s = await store.settings();
  applyLang(s);
  let tab = null;
  try {
    const qt = +new URLSearchParams(location.search).get('tab');   // (Tests: Menü für einen bestimmten Tab)
    tab = qt ? await api.tabs.get(qt) : (await api.tabs.query({ active: true, currentWindow: true }))[0];
  } catch (e) {}
  let host = '';
  try { const u = new URL(tab && tab.url || ''); if (/^https?:$/.test(u.protocol)) host = u.hostname.toLowerCase(); } catch (e) {}

  const card = el('div', { class: 'card' });
  app.append(card);
  // an/aus für diese Seite (über die Liste „Kadri ganz aus auf“)
  if (host) {
    const off = () => (eff(s, 'disabledSites') || []).some((d) => hostMatches(host, d));
    const cb = el('input', { type: 'checkbox', id: 'siteOn' });
    cb.checked = !off();
    const hint = el('div', { class: 'note', style: 'display:none' }, t('Seite neu laden, damit es gilt'));
    const reload = el('button', { class: 'wide', style: 'display:none;margin-top:8px', onclick: () => { try { api.tabs.reload(tab.id); } catch (e) {} window.close(); } }, t('Seite neu laden'));
    cb.addEventListener('change', async () => {
      s = await store.settings();
      let list = (eff(s, 'disabledSites') || []).slice();
      if (cb.checked) list = list.filter((d) => !hostMatches(host, d));
      else list.push(host.replace(/^www\./, ''));
      s.disabledSites = list;
      await store.saveSettings(s);
      hint.style.display = ''; reload.style.display = '';
    });
    card.append(el('div', { class: 'row' }, el('div', { class: 'lab' }, t('Kadri auf dieser Seite'), el('small', {}, host)), el('label', { class: 'sw' }, cb, el('span'))));
    app.append(hint, reload);
  } else {
    card.append(el('div', { class: 'row' }, el('div', { class: 'lab' }, t('Hier läuft keine Webseite'))));
  }
  // Kadri Helper
  const hs = el('div', { class: 'row', id: 'helper' }, el('div', { class: 'lab' }, el('span', { class: 'dot' }), '…'));
  card.append(hs);
  // Kadri Helper spricht nur noch den sicheren Kanal, den die Firefox-Fassung noch nicht hat.
  hs.firstChild.replaceChildren(el('span', { class: 'dot' }), t('Kadri Helper: in Firefox vorübergehend nicht verfügbar'));
  // „Im Browser speichern“ auf dieser Seite (src/095): Stand und Abbrechen, wie in chrome/popup.js
  const svs = el('div', { class: 'card', id: 'saving', style: 'display:none' });
  app.append(svs);
  async function saving(op) {
    let r = null;
    try { if (host) r = await api.tabs.sendMessage(tab.id, { t: 'kadri-save', op: op || '' }, { frameId: 0 }); } catch (e) {}
    const j = r && r.save, run = !!j && j.state === 'run', show = !!j && (run || ((j.state === 'done' || j.state === 'fail') && Date.now() - j.end < 600000));
    svs.style.display = show ? '' : 'none';
    if (show) svs.replaceChildren(el('div', { class: 'row' }, el('div', { class: 'lab' }, t('Speichern im Browser'))),
      el('div', { class: 'row dl', 'data-state': j.state }, el('div', { class: 'lab' }, String(j.name || 'Video'), el('small', {}, run
        ? t('Wird gespeichert – Seite offen lassen') + (j.total > 0 ? ' · ' + (+j.pct || 0) + ' % · ' + (j.got / 1e6).toFixed(1) + ' / ' + (j.total / 1e6).toFixed(1) + ' MB' : '')
        : j.state === 'done' ? t('Gespeichert in den Downloads des Browsers') : t('Speichern fehlgeschlagen') + ': ' + t(String(j.why)))),
      run ? el('button', { onclick: async () => { await saving('cancel'); } }, t('Abbrechen')) : null));
    return run;
  }
  (async function loop() {
    let run = false;
    try { run = await saving(''); } catch (e) {}
    setTimeout(loop, run ? 1500 : 5000);
  })();
  // Knöpfe
  const btns = el('div', { class: 'btns' });
  if (host) {
    btns.append(el('button', { class: 'wide', onclick: async () => {
      try { await api.tabs.sendMessage(tab.id, { t: 'kadri-menu' }, { frameId: 0 }); } catch (e) {}
      window.close();
    } }, t('Diagnose anzeigen')));
  }
  btns.append(el('button', { class: 'wide primary', onclick: () => { try { api.runtime.openOptionsPage(); } catch (e) {} window.close(); } }, t('Einstellungen')));
  app.append(btns);
})();
