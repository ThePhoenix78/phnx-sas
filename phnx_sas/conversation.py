"""Masquage d'une conversation entière avec un agent : questions, documents lus par les outils, réponses.
Un nom garde le même repère du début à la fin. Chaque texte n'est analysé qu'une fois."""
import hashlib, json, re, threading
from collections import OrderedDict
from .coeur import (Bloque, REP, REVELABLE, MOI, CONSIGNE, Flux, plat, propre, cle, code, regles, liste, sans_metier, fusion, valeurs, chercher, indication, controle, remettre, sensible, Envoi)

CONSIGNE_AGENT = CONSIGNE + " Le même numéro avec une lettre désigne la même personne, la même société ou la même adresse, écrite autrement : [PERSONNE_1] et [PERSONNE_1a] sont une seule personne, [ADRESSE_2] et [ADRESSE_2a] un seul lieu. Traite-les comme identiques, sans le signaler. Fais comme si c'étaient les vraies valeurs : elles sont remises automatiquement et l'utilisateur voit les vrais noms, dans tes réponses comme dans les fichiers créés. Ne lui parle donc jamais de repères, de masquage ni de données manquantes pour cette raison. Dans les appels d'outils aussi, recopie les repères tels quels : ils seront remplacés avant l'exécution. N'envoie jamais de repère à un outil de recherche web."
class Memoire:
    """Garde le résultat du détecteur par texte (empreinte seulement comme clé)."""
    def __init__(self, f, n=4000): self.f, self.n, self.d, self.v = f, n, OrderedDict(), threading.Lock()
    def __call__(self, t):
        k = hashlib.sha256(t.encode()).digest()
        with self.v:
            if k in self.d: self.d.move_to_end(k); return self.d[k]
        r = [tuple(x) for x in self.f(t)]
        with self.v:
            self.d[k] = r
            while len(self.d) > self.n: self.d.popitem(last=False)
        return r

class Conversation:
    """genre d'un texte : 'question' (écrit par le membre), 'document' (lu par un outil), 'reponse' (texte ou appel d'outil déjà écrit par le modèle ; il peut contenir de vraies valeurs, remises entre-temps), 'fixe' (consigne du logiciel, sans donnée du membre)."""
    def __init__(self, sas, mots=()):
        self.sas, self.mots = sas, list(sas.mots) + [propre(m) for m in mots if len(m) > 2]; self.table, self.alias, self.n, self.V = {}, {}, {}, {}
        self.publics, self.prives, self.vus, self.ind, self.rendu, self.verrou = set(), set(), {}, {}, {}, threading.RLock()
    def _analyse(self, t, genre):
        """(zones à masquer, raison de retenue) pour un texte, une seule fois."""
        k = hashlib.sha256((genre + "\0" + t).encode()).hexdigest()
        if k in self.vus: return self.vus[k]
        if len(t) > 200_000: raise Bloque("Texte trop long pour le sas.")
        B = list(regles(t)) + list(liste(t, self.mots)) + list(sans_metier(t, self.sas.modele(t)))      # une réponse passée aussi : un résumé automatique peut être le seul texte qui reste
        C = self.sas._choix(t if genre == "question" else "", "" if genre == "question" else t, (), ())
        self.publics |= {c["_k"] for c in C if c["visible"]}
        if genre == "document": self.prives |= {c["_k"] for c in C if not c["visible"]}
        S = fusion(t, B)
        P = [s for s in B if s[2] == "PERSONNE" and any(x[2] not in REVELABLE and x[0] < s[1] and s[0] < x[1] for x in S)]
        d = sensible(t) if genre != "reponse" else []; retenu = d if d and (genre == "document" or S or MOI.search(plat(t))) else []
        self.vus[k] = (S, P, retenu, k); return self.vus[k]
    indications = True
    def retenus(self): return sorted({r for x in self.vus.values() for r in x[2]})
    def _visible(self, t, s): k = cle(t[s[0]:s[1]]); return s[2] in REVELABLE and k in self.publics and k not in self.prives and k not in {cle(m[1] if isinstance(m, tuple) else m) for m in self.mots}
    def _repere(self, typ, v):
        if (typ, v) in self.alias: return self.alias[typ, v]
        c = cle(v); r = None
        if typ == "PERSONNE":                                                 # « Dupont » suit « Marie Dupont » si un seul nom complet convient
            mots = set(re.findall(r"[^\W_]+", c)); G = {x[1] for (ty, w), x in self.num.items() if ty == typ and (mots <= set(re.findall(r"[^\W_]+", w)) or mots >= set(re.findall(r"[^\W_]+", w)))} if hasattr(self, "num") else set()
            r = next(iter(G)) if len(G) == 1 else None
        if typ == "ADRESSE":                                                  # « 14 rue X » et « 14 rue X, 98800 Nouméa » : la même adresse
            m = re.findall(r"[^\W_]+", c); G = {x[1] for (ty, w), x in getattr(self, "num", {}).items() if ty == typ and (o := re.findall(r"[^\W_]+", w)) and min(len(o), len(m)) >= 3 and m[0][0].isdigit() and o[:len(m)] == m[:len(o)]}
            r = next(iter(G)) if len(G) == 1 else None
        self.num = getattr(self, "num", {}); r = self.num.get((typ, c), [0, r])[1]
        if r is None: r = self.n[typ] = self.n.get(typ, 0) + 1
        self.num.setdefault((typ, c), [0, r]); i = sum(1 for k in self.table if k.startswith(f"[{typ}_{r}") and code(REP.fullmatch(k))[1] == r)
        if i > 26: r = self.n[typ] = self.n.get(typ, 0) + 1; i = 0
        a = f"[{typ}_{r}{chr(96 + i) if i else ''}]"; self.table[a] = v; self.alias[typ, v] = a; return a
    def masquer(self, textes):
        """textes : [(genre, texte)] pour TOUTE la conversation. Renvoie les textes à envoyer, dans le même ordre. Si le détecteur échoue, rien ne part."""
        with self.verrou:
            T = [(g, propre(t) if g != "fixe" else t) for g, t in textes]
            for g, t in T:                                                    # un document ne peut pas se faire passer pour un repère existant
                for m in REP.finditer(t) if g == "document" else (): c = code(m); self.n[c[0]] = max(self.n.get(c[0], 0), min(c[1], 9999))
            try: A = [self._analyse(t, g) if g != "fixe" else None for g, t in T]
            except Bloque: raise
            except Exception: raise Bloque("Le détecteur du sas est en panne : rien n’a été envoyé.") from None
            for (g, t), a in zip(T, A):
                if a: self.V.update({k: v for k, v in valeurs(t, [s for s in a[0] + a[1] if not self._visible(t, s)]).items() if self.V.get(k, "=")[0] == "="})
            return [t if g == "fixe" else self._rendre(g, t, a) for (g, t), a in zip(T, A)]
    def _rendre(self, g, t, a):
        S, _, retenu, k = a; etat = (len(self.V), len(self.publics), len(self.prives))
        if self.rendu.get(k, (None,))[0] == etat: return self.rendu[k][1]
        if retenu:
            r = f"[Contenu retenu par le sas de confidentialité : {', '.join(retenu)}. Il reste sur le serveur du membre. Dis-le-lui et conseille l’assistant local.]"
        else:
            S = [s for s in fusion(t, S + list(chercher(t, self.V))) if not self._visible(t, s)]; o, i, R = [], 0, []
            for x, y, typ, _ in S: r = self._repere(typ, t[x:y]); o += [t[i:x], r]; i = y; R.append(r)
            r = "".join(o) + t[i:]; controle(Envoi(r, {q: self.table[q] for q in R}, []), self.mots)
            if g != "reponse" and self.indications:
                I = []
                for q in dict.fromkeys(R):
                    if self.ind.setdefault(q, k) != k: continue
                    x = indication(code(REP.fullmatch(q))[0], self.table[q], self.sas.region)
                    if x and not any(True for _ in chercher(x, self.V)): I.append(f"{q} : {x}")
                if I: r += "\n(Indications : " + " ; ".join(I) + ")"
        self.rendu[k] = (etat, r); return r
    def remettre(self, t, joli=True): return remettre(t, dict(self.table), joli)[0]
    def flux(self):
        with self.verrou: return Flux(dict(self.table))
    def heriter(self, autres):
        """Suite d'une conversation résumée ou reprise : ce qui était masqué le reste."""
        with self.verrou:
            for c in list(autres)[-20:]: self.V.update(dict(c.V)); self.prives |= set(c.prives)      # les plus récentes suffisent
    def json_masque(self, x):
        """Arguments d'un appel d'outil déjà fait : chaque texte est masqué, la structure reste."""
        try: d = json.loads(x)
        except ValueError: return self.masquer([("reponse", x)])[0]
        L = []
        def texte(v): L.append(("reponse", v)); return (len(L) - 1,)
        def lire(v):
            if isinstance(v, list): return [lire(i) for i in v]
            if isinstance(v, dict): return {"k": [(texte(k), lire(i)) for k, i in v.items()]}
            if isinstance(v, str): return texte(v)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and sum(c.isdigit() for c in str(v)) >= 6: return (texte(str(v))[0], v)      # un téléphone écrit comme un nombre
            return {"v": v}
        s = lire(d); R = self.masquer(L)
        def ecrire(v):
            if isinstance(v, tuple): return R[v[0]] if len(v) == 1 or R[v[0]] != str(v[1]) else v[1]
            if isinstance(v, list): return [ecrire(i) for i in v]
            return v["v"] if "v" in v else {ecrire(k): ecrire(i) for k, i in v["k"]}
        return json.dumps(ecrire(s), ensure_ascii=False)
    def json_remis(self, x):
        try: d = json.loads(x)
        except ValueError: return REP.sub(lambda m: json.dumps(self.remettre(m[0], False), ensure_ascii=False)[1:-1], x)
        def f(v): return self.remettre(v, False) if isinstance(v, str) else [f(i) for i in v] if isinstance(v, list) else {self.remettre(k, False): f(i) for k, i in v.items()} if isinstance(v, dict) else v
        return json.dumps(f(d), ensure_ascii=False)
