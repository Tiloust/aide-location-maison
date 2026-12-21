/* Locus - couche API (api.js). Branche locus.html sur FastAPI sans toucher au design.
   - Serveur allumé : l'état vient de SQLite (GET /api/state) et chaque modification est synchronisée (PUT /api/state).
   - Serveur éteint : bandeau d'alerte, l'application continue sur le cache du navigateur (non synchronisé). */
(function () {
  'use strict';
  const BASE = location.protocol.startsWith('http') ? location.origin : 'http://127.0.0.1:8765';
  let online = false, pushTimer = null, banner = null;

  function showBanner(msg, kind) {
    if (!banner) {
      banner = document.createElement('div');
      banner.className = 'no-print';
      banner.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:90;padding:8px 14px;font-size:13px;text-align:center;font-weight:500;';
      document.body.appendChild(banner);
    }
    banner.style.display = msg ? 'block' : 'none';
    banner.textContent = msg || '';
    banner.style.background = kind === 'ok' ? 'var(--ok-soft)' : 'var(--warn-soft)';
    banner.style.color = kind === 'ok' ? 'var(--ok)' : 'var(--warn)';
    banner.style.borderBottom = '1px solid ' + (kind === 'ok' ? 'var(--ok-border)' : 'var(--warn-border)');
  }

  async function api(path, opts) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 8000);
    try {
      const r = await fetch(BASE + path, Object.assign({ signal: ctl.signal }, opts || {}));
      if (!r.ok) { let d = ''; try { d = (await r.json()).detail; } catch (e) {} throw new Error(d || ('HTTP ' + r.status)); }
      const ct = r.headers.get('content-type') || '';
      return ct.includes('json') ? r.json() : r;
    } finally { clearTimeout(t); }
  }
  const J = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

  function setOffline(why) {
    online = false;
    showBanner('Serveur local éteint (' + why + '). Lancez lancer_locus.bat : en attendant, vos changements restent dans ce navigateur et ne sont PAS enregistrés dans la base.', 'warn');
  }

  async function pull(renderAfter) {
    const st = await api('/api/state');
    state = st; online = true; showBanner('', 'ok');
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) {}
    if (renderAfter) { populateSidebarProps(); initTheme(); render(); }
  }

  function push() {
    clearTimeout(pushTimer);
    pushTimer = setTimeout(async () => {
      if (!online) { try { await pull(false); } catch (e) { return; } }
      try {
        const copy = JSON.parse(JSON.stringify(state));
        if (copy.mcpConfig) copy.mcpConfig.token = '';
        await api('/api/state', J('PUT', copy));
        const fresh = await api('/api/state');
        const changed = JSON.stringify([fresh.chargeItems, fresh.receipts]) !== JSON.stringify([state.chargeItems, state.receipts]);
        if (changed) { state.chargeItems = fresh.chargeItems; state.receipts = fresh.receipts; render(); }
        showBanner('', 'ok');
      } catch (e) { setOffline(e.message); }
    }, 400);
  }

  const _save = saveState;
  saveState = function () {
    if (state.mcpConfig) state.mcpConfig.token = '';
    _save();
    push();
  };

  // ---- Documents & Muse : endpoints dédiés ----
  ingestDocument = async function (file, jump) {
    if (!online) return toast('Serveur éteint : impossible de déposer un fichier.', 'urgent');
    const fd = new FormData(); fd.append('file', file);
    try {
      const r = await api('/api/documents/upload', { method: 'POST', body: fd });
      await pull(false);
      if (jump) { state.view = 'muse'; state.museTab = 'boite'; }
      render();
      toast(r.duplicate ? 'Document déjà présent (doublon ignoré).' : 'Fichier ' + file.name + ' reçu par Muse.', r.duplicate ? 'warn' : 'muse');
    } catch (e) { toast('Dépôt refusé : ' + e.message, 'urgent'); }
  };
  replyMuse = async function (text, docId) {
    if (!online) return toast('Serveur éteint : réponse non enregistrée.', 'urgent');
    try {
      if (docId) await api('/api/documents/' + String(docId).replace('doc-', '') + '/respond', J('POST', { answer: text }));
      else await api('/api/muse/memory', J('POST', { title: 'Consigne enregistrée', text }));
      await pull(true); toast('Réponse enregistrée en mémoire Muse.', 'muse');
    } catch (e) { toast(e.message, 'urgent'); }
  };
  saveMemory = async function (e) {
    e.preventDefault(); const fd = new FormData(e.target);
    if (!online) return toast('Serveur éteint.', 'urgent');
    try { await api('/api/muse/memory', J('POST', { title: fd.get('title'), text: fd.get('text') })); closeModal(); await pull(true); toast('Consigne ajoutée.', 'muse'); }
    catch (err) { toast(err.message, 'urgent'); }
  };
  deleteMemory = async function (id) {
    if (!online) return toast('Serveur éteint.', 'urgent');
    try { await api('/api/muse/memory/' + String(id).replace('mem-', ''), { method: 'DELETE' }); await pull(true); toast('Oublié.', 'muse'); }
    catch (err) { toast(err.message, 'urgent'); }
  };
  runWatchNow = async function () {
    if (!online) return toast('Serveur éteint : veille indisponible.', 'urgent');
    toast('Veille en cours…', 'muse');
    try { const r = await api('/api/watch/run', { method: 'POST' }); await pull(true); toast(r.new + ' nouvelle(s) alerte(s) sur ' + r.checked + ' éléments lus.', 'muse'); }
    catch (err) { toast(err.message, 'urgent'); }
  };

  // ---- Loyers : paiement partiel, art. 21, libellés avis/reçu/quittance ----
  window.partialPay = function (id) {
    const r = state.receipts.find(x => x.id === id); if (!r) return;
    const total = r.rentHC + r.charges;
    const v = parseFloat(String(prompt('Montant reçu (€) sur ' + total.toFixed(2) + ' € dus :', '') || '').replace(',', '.'));
    if (!(v > 0)) return;
    r.paid = Math.min(v, total); r.payDate = TODAY_ISO; r.status = r.paid >= total ? 'Payé' : 'Partiel';
    saveState(); render(); toast(r.status === 'Partiel' ? 'Paiement partiel : un reçu (pas une quittance) sera émis.' : 'Loyer soldé.');
  };
  window.toggleArt21 = function (pid) {
    const p = state.properties.find(x => x.id === pid); if (!p) return;
    p.art21Consent = !p.art21Consent;
    p.art21Date = p.art21Consent ? TODAY_ISO : '';
    p.art21Proof = p.art21Consent ? 'Accord exprès enregistré dans Locus le ' + fmtDateFR(TODAY_ISO) : '';
    saveState(); render(); toast(p.art21Consent ? 'Accord exprès Art. 21 enregistré (daté).' : 'Accord retiré : envoi par courrier.', p.art21Consent ? 'ok' : 'warn');
  };
  window.getClauseDelay = function (leaseDate) {
    const isNew = !leaseDate || new Date(leaseDate) >= new Date('2023-07-29');
    return { label: isNew ? '6 semaines' : '2 mois', isNew };
  };

  // ---- Validations humaines (actions MCP en pending_approval) ----
  async function renderApprovals() {
    if (!online || state.view !== 'muse') return;
    let list = [];
    try { list = (await api('/api/approvals')).filter(a => a.status === 'pending_approval'); } catch (e) { return; }
    if (!list.length) return;
    const main = document.getElementById('app-main');
    const box = document.createElement('section');
    box.className = 'panel p-5 mb-6 space-y-2';
    box.style.borderColor = 'var(--muse-border)';
    box.innerHTML = '<h3 class="font-serif text-xl font-medium">Validations en attente (' + list.length + ')</h3>' + list.map(a =>
      '<div class="flex flex-wrap items-center justify-between gap-2 py-2 border-t hr-line text-sm"><div><strong>' + escapeHtml(a.tool) + '</strong> <span class="text-xs" style="color:var(--muted)">' +
      escapeHtml(JSON.stringify(a.payload)).slice(0, 160) + '</span></div><div class="flex gap-2"><button class="btn-sm" style="color:var(--ok)" onclick="decideApproval(' + a.id + ',\'approve\')">Valider</button>' +
      '<button class="btn-sm" style="color:var(--urgent)" onclick="decideApproval(' + a.id + ',\'reject\')">Refuser</button></div></div>').join('');
    main.prepend(box);
  }
  window.decideApproval = async function (id, d) {
    try { await api('/api/approvals/' + id + '/' + d, { method: 'POST' }); await pull(true); toast(d === 'approve' ? 'Action validée.' : 'Action refusée.', 'muse'); }
    catch (e) { toast(e.message, 'urgent'); }
  };
  const _render = render;
  render = function () { _render(); renderApprovals(); };

  window.locusApi = { api, pull, base: BASE, isOnline: () => online };

  window.addEventListener('DOMContentLoaded', async () => {
    try { await pull(true); }
    catch (e) { setOffline(e.name === 'AbortError' ? 'délai dépassé' : 'connexion impossible'); }
  });
})();
