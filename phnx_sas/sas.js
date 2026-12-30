'use strict';
const $ = i => document.getElementById(i); let cours = null, reveler = [], cacher = [], n = 0;
const post = async (u, d) => (await fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json', ...($('cle').value ? { Authorization: 'Bearer ' + $('cle').value } : {}) }, body: JSON.stringify(d) })).json();
fetch('/sante').then(r => r.json()).then(r => { $('acces').hidden = !r.jeton; });
function perime() { n++; cours = null; $('envoyer').disabled = true; $('rt').hidden = true; $('rep').textContent = ''; }
async function voir() {
  perime(); const k = n; $('msg').textContent = 'Analyse…'; let r;
  try { r = await post('/v1/preparer', { question: $('q').value, document: $('d').value, reveler, cacher, indications: $('ind').checked }); } catch { r = { bloque: 'Le sas ne répond pas : rien n’a été envoyé.' }; }
  if (k !== n) return;                                       // le texte a changé entre-temps
  if (r.erreur) r.bloque = r.erreur; $('res').hidden = !!r.bloque; $('msg').textContent = r.bloque || (r.masques ? r.masques + ' élément(s) masqué(s).' : 'Rien à masquer trouvé. Relisez quand même.'); if (r.bloque) return;
  cours = r; $('envoyer').disabled = false; const T = $('texte'); T.replaceChildren(); let i = 0;
  for (const m of r.texte.matchAll(/\[[A-Z_]+_\d+[a-z]?\]/g)) { T.append(r.texte.slice(i, m.index)); const e = document.createElement('mark'); e.textContent = m[0]; T.append(e); i = m.index + m[0].length; } T.append(r.texte.slice(i));
  $('bloc').hidden = !r.choix.length; $('choix').replaceChildren(...r.choix.map(c => {
    const li = document.createElement('li'), l = document.createElement('label'), x = document.createElement('input'), s = document.createElement('span'), p = document.createElement('small');
    x.type = 'checkbox'; x.checked = c.visible; x.disabled = !c.revelable; s.textContent = c.valeur; p.textContent = (c.visible ? 'Visible. ' : 'Masqué. ') + c.raison; s.append(p); l.append(x, s); li.append(l);
    x.onchange = () => { const sans = L => L.filter(v => v !== c.valeur); reveler = sans(reveler); cacher = sans(cacher); (x.checked ? reveler : cacher).push(c.valeur); voir(); }; return li; }));
}
$('ind').onchange = () => { if (!$('res').hidden) voir(); }; $('voir').onclick = () => { reveler = []; cacher = []; voir(); }; for (const i of ['q', 'd']) $(i).oninput = () => { perime(); $('res').hidden = true; $('msg').textContent = ''; };
$('envoyer').onclick = async () => { const c = cours; if (!c) return; $('envoyer').disabled = true; const r = await post('/v1/envoyer', { jeton: c.jeton, empreinte: c.empreinte }); if (c !== cours) return; $('rt').hidden = !!r.bloque; $('rep').textContent = r.reponse || ''; $('msg').textContent = r.bloque || 'Réponse reçue.'; };
