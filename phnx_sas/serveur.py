"""Service HTTP local : page de relecture, API JSON, et relais au format « chat/completions »."""
import hmac, http.client, json, os, secrets, threading, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from flask import Flask, Response, jsonify, request, send_from_directory
from .conversation import CONSIGNE_AGENT, Conversation
from . import __version__, coeur
ICI = str(Path(__file__).resolve().parent); LOCAL = ("127.0.0.1", "localhost", "[::1]")
class Suiveur(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None                     # une redirection emporterait le texte et la clé ailleurs
DIRECT = urllib.request.build_opener(Suiveur, urllib.request.ProxyHandler({})); OUVRE = urllib.request.build_opener(Suiveur)     # vers cette machine : jamais par un mandataire
def amont(url, cle, modele, delai=300):
    """Fonction d'envoi vers un service au format « chat/completions »."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" and u.hostname not in ("127.0.0.1", "localhost", "::1"): raise SystemExit("Le service externe doit être en https.")
    def appel(corps):
        r = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(corps).encode(), {"Content-Type": "application/json", **({"Authorization": "Bearer " + cle} if cle else {})}); return (DIRECT if u.scheme == "http" else OUVRE).open(r, timeout=delai)
    def envoi(t):
        try:
            with appel({"model": modele, "messages": [{"role": "system", "content": coeur.CONSIGNE}, {"role": "user", "content": t}]}) as r: return json.load(r)["choices"][0]["message"]["content"] or ""
        except (urllib.error.URLError, OSError, KeyError, ValueError, IndexError): raise coeur.Bloque("Le service externe ne répond pas correctement.") from None
    envoi.appel, envoi.modele = appel, modele; return envoi
def simule(t): r = list(dict.fromkeys(m[0] for m in coeur.REP.finditer(t))); return "Réponse simulée, rien n’est parti. Repères reçus : " + (", ".join(r) or "aucun") + "."

def application(sas, jeton=None, port=8790, relais=False):
    """jeton=None : seulement cette machine, sans jeton. relais=True : /v1/chat/completions, SANS relecture par une personne."""
    app = Flask(__name__, static_folder=None); app.config["MAX_CONTENT_LENGTH"] = 2_000_000; tables = {}; verrou = threading.Lock()
    @app.after_request
    def entetes(r): r.headers.update({"Content-Security-Policy": "default-src 'self'; img-src data:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}); return r
    @app.before_request
    def garde():
        o = request.headers.get("Origin")
        if o and o != request.host_url.rstrip("/"): return jsonify(erreur="Origine refusée"), 403
        if jeton is None:
            if request.host.rsplit(":", 1)[0] not in LOCAL: return jsonify(erreur="Adresse refusée"), 403
        elif request.path not in ("/", "/sas.js", "/sas.css", "/sante") and not hmac.compare_digest(request.headers.get("Authorization", "").encode(), b"Bearer " + jeton.encode()): return jsonify(erreur="Jeton absent ou faux"), 401
        if request.method == "POST" and request.mimetype != "application/json": return jsonify(erreur="JSON attendu"), 415
    @app.errorhandler(coeur.Bloque)
    def bloque(x): return jsonify(bloque=x.raison), 422
    def D():
        d = request.get_json(silent=True)
        if not isinstance(d, dict): raise coeur.Bloque("Demande illisible.")
        return d
    T = lambda d, k: d[k] if isinstance(d.get(k), str) else ""; L = lambda d, k: [x for x in d.get(k) or [] if isinstance(x, str)][:200] if isinstance(d.get(k), list) else []
    @app.get("/")
    def page(): return send_from_directory(ICI, "sas.html")
    @app.get("/<any('sas.js','sas.css'):f>")
    def fichier(f): return send_from_directory(ICI, f)
    @app.get("/sante")
    def sante(): return jsonify(ok=True, version=__version__, jeton=jeton is not None, relais=relais)
    def vue(e, **k): return jsonify(texte=e.texte, empreinte=e.empreinte, masques=len(e.table), choix=[{x: c[x] for x in ("valeur", "type", "statut", "raison", "revelable", "visible")} for c in e.choix], **k)
    @app.post("/v1/preparer")
    def preparer():
        d = D(); j, e = sas.preparer(T(d, "question"), T(d, "document"), T(d, "source") or "document", L(d, "reveler"), d.get("indications") is not False, T(d, "public"), L(d, "cacher")); return vue(e, jeton=j)
    @app.post("/v1/envoyer")
    def envoyer(): d = D(); t, i = sas.envoyer(T(d, "jeton"), T(d, "empreinte")); return jsonify(reponse=t, inconnus=i)
    @app.post("/v1/masquer")
    def masquer():
        """Pour une application qui appelle elle-même le service externe. La table reste ici ; « suivi » sert à remettre les valeurs (1 heure)."""
        d = D(); j, e = sas.preparer(T(d, "question"), T(d, "document"), T(d, "source") or "document", L(d, "reveler"), d.get("indications") is not False, T(d, "public"), L(d, "cacher"))
        with sas.verrou: sas.attente.pop(j, None)
        s = secrets.token_urlsafe(24)
        with verrou:
          for k in [k for k, v in tables.items() if v[0] < time.time() - 3600] + list(tables)[:max(0, len(tables) - 5000)]: tables.pop(k, None)
          tables[s] = (time.time(), e.table)
        return vue(e, suivi=s, consigne=coeur.CONSIGNE)
    @app.post("/v1/remettre")
    def remettre():
        d = D(); v = tables.get(T(d, "suivi"))
        if not v or v[0] < time.time() - 3600: return jsonify(erreur="Suivi inconnu ou expiré"), 404
        t, i = coeur.remettre(T(d, "reponse"), v[1], True); return jsonify(reponse=t, inconnus=i)
    @app.post("/v1/chat/completions")
    def completions():
        if not relais or not hasattr(sas.envoi, "appel"): return jsonify(error={"message": "Relais éteint : lancez le serveur avec --relais et un service externe."}), 404
        d = D(); M = d.get("messages")
        if not isinstance(M, list) or not M or not all(isinstance(m, dict) and isinstance(m.get("content"), str) and m.get("role") in ("system", "user", "assistant") for m in M) or d.get("tools") or d.get("functions"): return jsonify(error={"message": "Texte seulement : images, fichiers et outils ne passent pas par le sas."}), 400
        conv = Conversation(sas); conv.indications = False                                                             # chaque message à part, avec les mêmes repères
        try:
            C = conv.masquer([("document", m["content"]) for m in M])
            if conv.retenus(): raise coeur.Bloque("Sujet sensible (" + ", ".join(conv.retenus()) + ") : ce contenu reste sur le serveur.")
        except coeur.Bloque as x: return jsonify(error={"message": x.raison, "type": "sas_bloque"}), 422
        corps = {k: d[k] for k in ("temperature", "top_p", "max_tokens", "max_completion_tokens", "stream") if isinstance(d.get(k), (int, float))}; corps.update({"stream": True} if d.get("stream") is True else {"stream": False})       # nombres seulement : aucun texte ne passe à côté du masquage
        corps.update(model=sas.envoi.modele, messages=[{"role": "system", "content": CONSIGNE_AGENT}] + [{"role": m["role"], "content": c} for m, c in zip(M, C)])
        en_json = d.get("response_format") == {"type": "json_object"}
        if en_json: corps["response_format"] = {"type": "json_object"}
        rendre = conv.json_remis if en_json else conv.remettre
        try: r = sas.envoi.appel(corps)
        except (urllib.error.URLError, OSError): return jsonify(error={"message": "Le service externe ne répond pas."}), 502
        if d.get("stream") is not True:
            with r:
                try: x = json.load(r); [c["message"].update(content=rendre(c["message"].get("content") or "")) for c in x["choices"]]; return jsonify(x)
                except (ValueError, KeyError, TypeError): return jsonify(error={"message": "Réponse illisible du service externe."}), 502
        def flux():
            F = conv.flux(); entier = []; fin = None; base = {"object": "chat.completion.chunk", "model": sas.envoi.modele}
            part = lambda t, fin=None: ("data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {"content": t} if t else {}, "finish_reason": fin}]}, ensure_ascii=False) + "\n\n").encode()
            try:
                with r:
                    for l in r:
                        if not l.startswith(b"data:"): continue
                        if l[5:].strip() == b"[DONE]": fin = fin or "stop"; break
                        x = json.loads(l[5:])
                        if x.get("error"): fin = None; break
                        if not x.get("choices"): continue
                        c = x["choices"][0]; t = (c.get("delta") or {}).get("content"); fin = c.get("finish_reason") or fin
                        if t and en_json: entier.append(t)                         # un JSON n'est remis qu'entier : une valeur peut contenir un retour à la ligne
                        elif t and (o := F.ajouter(t)): yield part(o)
            except (OSError, ValueError, AttributeError, TypeError, http.client.HTTPException): fin = None
            reste = F.finir()
            if reste: yield part(reste)
            if fin is None: yield ("data: " + json.dumps({"error": {"message": "Le service externe s'est interrompu : réponse incomplète."}}, ensure_ascii=False) + "\n\n").encode(); return
            if entier: yield part(rendre("".join(entier)))
            yield part("", fin if fin in ("stop", "length", "content_filter") else "stop"); yield b"data: [DONE]\n\n"
        return Response(flux(), mimetype="text/event-stream")
    return app
