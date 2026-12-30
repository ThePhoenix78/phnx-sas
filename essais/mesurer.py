"""python essais/mesurer.py essais/jeu_exemple.jsonl "callmedoe@0.2+eu-pii@0.2" : part des données masquées, oublis, masquage inutile, vitesse."""
import sys, json, re, time, os, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from phnx_sas import coeur as sas
def lire(f):
    for l in open(f, encoding="utf8"):
        d = json.loads(l); s, G, o = sas.propre(d["texte"]), [], ""; i = 0
        for m in re.finditer(r"⟦(\w+)\|(.*?)⟧", s, re.S): o += s[i:m.start()]; G.append((len(o), len(o) + len(m[2]), m[1])); o += m[2]; i = m.end()
        yield d, o + s[i:], G
def note(jeu, modele, voir=False, seul=False):
    n, ok, fuite, inutile, mots, sec, bloc, propres, car = collections.Counter(), collections.Counter(), [], 0, 0, [], 0, 0, 0
    vides = [0, 0]
    for d, t, G in lire(jeu):
        t0 = time.perf_counter()
        try: P = sas.fusion(t, modele(t)) if seul else sas.masquer(t, modele).positions
        except sas.Bloque: bloc += 1; P = [(0, len(t))]
        sec.append(time.perf_counter() - t0); car += len(t); M = bytearray(len(t)); 
        for p in P: M[p[0]:p[1]] = b"\1" * (p[1] - p[0])
        g = bytearray(len(t)); f = 0
        for a, b, typ in G:
            n[typ] += 1; g[a:b] = b"\1" * (b - a); r = "".join(t[i] for i in range(a, b) if t[i].isalnum() and not M[i])
            if len(r) < 2: ok[typ] += 1
            else: f += 1; fuite.append((d["id"], typ, t[a:b], r))
        propres += not f; W = [m for m in re.finditer(r"\w+", t) if not any(g[m.start():m.end()])]; k = sum(any(M[m.start():m.end()]) for m in W); inutile += k; mots += len(W)
        if not G: vides[0] += k; vides[1] += len(W)
    N, K = sum(n.values()), sum(ok.values()); D = len(sec)
    r = dict(masque=round(100 * K / N, 1), oublis=N - K, sur=N, personnes=round(100 * ok["PERSONNE"] / max(1, n["PERSONNE"]), 1), docs_sans_oubli=f"{propres}/{D}", bloques=bloc, inutile=round(100 * inutile / mots, 1), inutile_docs_vides=round(100 * vides[0] / max(1, vides[1]), 1), ms_par_1000_car=round(1e6 * sum(sec) / car, 0), types={k: f"{ok[k]}/{n[k]}" for k in n})
    return r, fuite
if __name__ == "__main__":
    from phnx_sas import detecteurs as modeles; jeu, nom = sys.argv[1:3]; m = None if nom == "rien" else modeles.charger(nom)
    r, F = note(jeu, m, seul="--seul" in sys.argv); print(nom, json.dumps(r, ensure_ascii=False))
    if "--voir" in sys.argv: [print("  ", *f, sep=" | ") for f in F]
