import json, os, sys, threading, pytest; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from phnx_sas import coeur, serveur; import re
from http.server import BaseHTTPRequestHandler, HTTPServer
NOMS = lambda t: [(m.start(), m.end(), "PERSONNE", "modèle") for m in re.finditer("Marie Dupont|Jean Kabar", t)]
class Faux(BaseHTTPRequestHandler):
    recu = []; mode = "ok"
    def log_message(s, *a): pass
    def do_POST(s):
        d = json.loads(s.rfile.read(int(s.headers["Content-Length"]))); Faux.recu.append(d); t = "Oui, [PERSONNE_1] : " + d["messages"][-1]["content"][:80]
        if Faux.mode == "json": t = '{"adresse": "[ADRESSE_1]", "nom": "[PERSONNE_1]"}'
        if Faux.mode == "redirige": s.send_response(307); s.send_header("Location", "http://127.0.0.1:1/"); s.end_headers(); return
        if Faux.mode == "casse": b = b"<html>"
        elif d.get("stream"): b = b"".join(b"data: " + json.dumps({"choices": [{"delta": {"content": t[i:i + 3]}}]}).encode() + b"\n\n" for i in range(0, len(t), 3)) + (b"" if Faux.mode == "coupe" else b'data: {"error": {"message": "x"}}\n\n' if Faux.mode == "erreur" else b"data: [DONE]\n\n")
        else: b = json.dumps({"choices": [{"message": {"role": "assistant", "content": t}}]}).encode()
        s.send_response(200); s.end_headers(); s.wfile.write(b)
@pytest.fixture
def faux(): h = HTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=h.serve_forever, daemon=True).start(); Faux.recu.clear(); Faux.mode = "ok"; yield f"http://127.0.0.1:{h.server_port}/v1"; h.shutdown()
def client(envoi=serveur.simule, **k): return serveur.application(coeur.Sas(NOMS, envoi), **k).test_client()
P = lambda c, u, d, **k: c.post(u, json=d, base_url="http://127.0.0.1:8790", **k)
def test_apercu_puis_envoi(faux):
    c = client(serveur.amont(faux, "", "m")); r = P(c, "/v1/preparer", {"question": "Écris à Marie Dupont"}).json; assert "Dupont" not in r["texte"] and not Faux.recu
    x = P(c, "/v1/envoyer", {"jeton": r["jeton"], "empreinte": r["empreinte"]}).json; assert "Marie Dupont" in x["reponse"] and "Dupont" not in json.dumps(Faux.recu)
    assert P(c, "/v1/envoyer", {"jeton": r["jeton"], "empreinte": r["empreinte"]}).status_code == 422
def test_masquer_remettre():
    c = client(); r = P(c, "/v1/masquer", {"document": "Marie Dupont, 06 12 34 56 78"}).json; assert "Dupont" not in r["texte"] and "table" not in r and "06 12" not in json.dumps(r["texte"])
    assert P(c, "/v1/remettre", {"suivi": r["suivi"], "reponse": "Cher [Personne 1]"}).json["reponse"] == "Cher Marie Dupont"; assert P(c, "/v1/remettre", {"suivi": "x", "reponse": "a"}).status_code == 404
@pytest.mark.parametrize("flux", [False, True])
def test_relais(faux, flux):
    c = client(serveur.amont(faux, "", "m"), relais=True); M = [{"role": "system", "content": "Aide Marie Dupont."}, {"role": "user", "content": "Bonjour, ici Jean Kabar"}, {"role": "assistant", "content": "Bonjour"}, {"role": "user", "content": "Et Marie Dupont ?"}]
    r = P(c, "/v1/chat/completions", {"model": "x", "messages": M, "stream": flux}); assert r.status_code == 200, r.data
    t = "".join(json.loads(l[6:])["choices"][0]["delta"].get("content", "") for l in r.get_data(as_text=True).split("\n\n") if l.startswith("data: {")) if flux else r.json["choices"][0]["message"]["content"]
    assert t.startswith("Oui, Marie Dupont : Et Marie Dupont ?") and not re.search("Dupont|Kabar", json.dumps(Faux.recu)) and [m["role"] for m in Faux.recu[0]["messages"]] == ["system", "system", "user", "assistant", "user"]
def test_relais_eteint_par_defaut(faux): assert P(client(serveur.amont(faux, "", "m")), "/v1/chat/completions", {"messages": [{"role": "user", "content": "a"}]}).status_code == 404 and not Faux.recu
def test_relais_refuse_images_et_outils(faux):
    c = client(serveur.amont(faux, "", "m"), relais=True)
    for d in ({"messages": [{"role": "user", "content": [{"type": "image_url"}]}]}, {"messages": [{"role": "user", "content": "a"}], "tools": [{}]}, {"messages": [{"role": "tool", "content": "a"}]}, {}): assert P(c, "/v1/chat/completions", d).status_code == 400
    assert not Faux.recu
def test_redirection_et_panne(faux):
    for m in ("redirige", "casse"):
        Faux.mode = m; c = client(serveur.amont(faux, "secret", "m"), relais=True); assert P(c, "/v1/chat/completions", {"messages": [{"role": "user", "content": "a"}]}).status_code == 502
        r = P(c, "/v1/preparer", {"question": "a b"}).json; assert P(c, "/v1/envoyer", {"jeton": r["jeton"], "empreinte": r["empreinte"]}).status_code == 422
def test_acces():
    c = client(); assert c.get("/sante", base_url="http://pirate.example").status_code == 403; assert P(c, "/v1/masquer", {"document": "a"}, headers={"Origin": "http://pirate.example"}).status_code == 403
    assert c.post("/v1/masquer", data="{}", base_url="http://127.0.0.1:8790").status_code == 415
    c = client(jeton="abc"); assert P(c, "/v1/masquer", {"document": "a b"}).status_code == 401 and P(c, "/v1/masquer", {"document": "a b"}, headers={"Authorization": "Bearer abc"}).status_code == 200 and P(c, "/v1/masquer", {"document": "a"}, headers={"Authorization": "Bearer é"}).status_code == 401
def test_demandes_fausses():
    c = client()
    for d in ([], "x", {"question": 3}, {"document": None}, {"question": "a", "reveler": "b"}): assert P(c, "/v1/preparer", d).status_code in (200, 422)
def test_http_externe_refuse():
    with pytest.raises(SystemExit): serveur.amont("http://exemple.example/v1", "", "m")
def test_relais_sans_texte_a_cote(faux):
    c = client(serveur.amont(faux, "", "m"), relais=True); P(c, "/v1/chat/completions", {"messages": [{"role": "user", "content": "a", "name": "Marie Dupont"}], "temperature": "Marie Dupont", "max_tokens": {"x": "Marie Dupont"}, "stop": "Marie Dupont", "metadata": {"a": "Marie Dupont"}}); assert Faux.recu and "Dupont" not in json.dumps(Faux.recu)
def test_en_parallele():
    from concurrent.futures import ThreadPoolExecutor; a = serveur.application(coeur.Sas(NOMS, serveur.simule))
    def f(i): c = a.test_client(); r = P(c, "/v1/masquer", {"document": f"Marie Dupont {i}"}); x = P(c, "/v1/remettre", {"suivi": r.json["suivi"], "reponse": "[PERSONNE_1]"}); return x.json.get("reponse") or (i, x.status_code, str(x.json))
    with ThreadPoolExecutor(16) as x: assert set(x.map(f, range(1500))) <= {"Marie Dupont"}
def test_mandataire_ignore_en_local(faux, monkeypatch): monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1"); monkeypatch.setenv("http_proxy", "http://127.0.0.1:1"); assert serveur.amont(faux, "", "m")("a").startswith("Oui")
def test_relais_demande_json_du_rag(faux):
    c = client(serveur.amont(faux, "", "m"), relais=True); q = json.dumps({"question": "Qui ?", "passages": [{"texte": "Locataire : Marie Dupont, tél. 06 12 34 56 78."}]}, ensure_ascii=False)
    r = P(c, "/v1/chat/completions", {"messages": [{"role": "system", "content": "Réponds."}, {"role": "user", "content": q}], "response_format": {"type": "json_object"}}); m = Faux.recu["messages"] if isinstance(Faux.recu, dict) else Faux.recu[-1]["messages"]
    assert r.status_code == 200 and "Dupont" not in str(m) and json.loads(m[-1]["content"])["question"] == "Qui ?"
def test_relais_sujet_sensible(faux): c = client(serveur.amont(faux, "", "m"), relais=True); assert P(c, "/v1/chat/completions", {"messages": [{"role": "user", "content": "Diagnostic du patient Marie Dupont, maladie"}]}).status_code == 422 and not Faux.recu
def lire_flux(r): return [json.loads(l[6:]) for l in r.get_data(as_text=True).split("\n\n") if l.startswith("data: {")]
@pytest.mark.parametrize("flux", [False, True])
def test_relais_json_reste_lisible(faux, flux):
    Faux.mode = "json"; c = client(serveur.amont(faux, "", "m"), relais=True); q = "Marie Dupont\n14 rue des Flamboyants\n98800 Nouméa"
    r = P(c, "/v1/chat/completions", {"messages": [{"role": "user", "content": q}], "response_format": {"type": "json_object"}, "stream": flux}); t = "".join(x["choices"][0]["delta"].get("content", "") for x in lire_flux(r)) if flux else r.json["choices"][0]["message"]["content"]
    d = json.loads(t); assert d["nom"] == "Marie Dupont" and "\n" in d["adresse"] and "Flamboyants" in d["adresse"] and "Flamboyants" not in json.dumps(Faux.recu)
def test_relais_sujet_sensible_quel_que_soit_le_role(faux):
    c = client(serveur.amont(faux, "", "m"), relais=True)
    for role in ("system", "user", "assistant"): assert P(c, "/v1/chat/completions", {"messages": [{"role": role, "content": "Diagnostic de Marie Dupont : diabète, hôpital"}, {"role": "user", "content": "Suite"}]}).status_code == 422
    assert not Faux.recu
@pytest.mark.parametrize("mode", ["coupe", "erreur"])
def test_relais_flux_interrompu_est_dit(faux, mode):
    Faux.mode = mode; r = P(client(serveur.amont(faux, "", "m"), relais=True), "/v1/chat/completions", {"messages": [{"role": "user", "content": "a"}], "stream": True}); X = lire_flux(r); assert "error" in X[-1] and "[DONE]" not in r.get_data(as_text=True)
def test_meme_adresse_courte_ou_complete(faux):
    c = client(serveur.amont(faux, "", "m"), relais=True); P(c, "/v1/chat/completions", {"messages": [{"role": "user", "content": "Logement : 14 rue des Flamboyants, 98800 Nouméa."}, {"role": "user", "content": "Qui habite 14 rue des Flamboyants ? Et au 15 rue des Flamboyants ?"}]})
    a, b = [m["content"] for m in Faux.recu[0]["messages"][1:]]; assert "[ADRESSE_1]" in a and re.fullmatch(r"Qui habite \[ADRESSE_1a?\] \? Et au \[ADRESSE_2\] \?", b), (a, b)
