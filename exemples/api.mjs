// Node 18 ou plus. Votre application garde son propre appel au service externe : node exemples/api.mjs
const S = 'http://127.0.0.1:8790', post = async (u, d) => { const r = await fetch(S + u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) }); const j = await r.json(); if (!r.ok) throw new Error(j.bloque || j.erreur); return j; };
const m = await post('/v1/masquer', { question: 'Écris un rappel poli.', document: 'Henri Lacroix doit 84 000 F. Tél. 78 45 12.' });
console.log('À envoyer :', m.texte);
const reponse = 'Bonjour [PERSONNE_1], merci de régler 84 000 F.';   // réponse de votre service externe, appelé avec m.consigne et m.texte
console.log((await post('/v1/remettre', { suivi: m.suivi, reponse })).reponse);
