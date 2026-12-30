"""Personne ou lieu public ? Tout est lu EN LOCAL : Wikipédia française puis anglaise (Kiwix), répertoire mondial des lieux (GeoNames). Aucune recherche ne sort."""
import glob, os, re, sqlite3, threading
from .coeur import plat
from .reglages import DONNEES, ENCYCLOPEDIES
def ouvrir():
    A = []
    if not ENCYCLOPEDIES: return A
    try: from libzim.reader import Archive
    except ImportError: return A
    for m in ("wikipedia_fr_all_*.zim", "wikipedia_en_all_*.zim"):
        for f in sorted((x for d in ENCYCLOPEDIES for x in glob.glob(os.path.join(d, m))), key=os.path.basename, reverse=True):
            try: A.append(Archive(f)); break
            except Exception: continue                                        # fichier incomplet : on prend le précédent
    return A
class Notoriete:
    SEUIL = 40_000      # taille de l'article ; en dessous, on demande au membre
    def __init__(self, zims=None, lieux=None): lieux = lieux or DONNEES / "lieux.sqlite"; self.Z = ouvrir() if zims is None else zims; self.db = sqlite3.connect(f"file:{lieux}?mode=ro", uri=True, check_same_thread=False) if os.path.exists(lieux) else None; self.c = {}; self.v = threading.Lock()
    def _page(self, z, n):
        """Encyclopédie illisible : comme si le nom n'y était pas, donc masqué."""
        try: return self._page_(z, n)
        except Exception: return None
    def _page_(self, z, n):
        for p in dict.fromkeys((n, n.title(), n[:1].upper() + n[1:])):
            for q in (p.replace(" ", "_"), p):
                if z.has_entry_by_path(q):
                    e = z.get_entry_by_path(q); return (e.get_redirect_entry() if e.is_redirect else e).get_item()
        from libzim.suggestion import SuggestionSearcher                     # accents ou majuscules oubliés : même nom, à cela près
        if z.has_title_index:
            x = SuggestionSearcher(z).suggest(n)
            for q in (x.get_results if hasattr(x, "get_results") else x.getResults)(0, 8):      # nom changé selon la version de libzim
                e = z.get_entry_by_path(q)
                if plat(e.title).replace("-", " ") == plat(n).replace("-", " "): return (e.get_redirect_entry() if e.is_redirect else e).get_item()
    def __call__(self, nom, typ):
        """'connu' | 'peu connu' | 'homonymes' | 'inconnu'"""
        n = re.sub(r"\s+", " ", nom.strip()); k = (n.lower(), typ)
        with self.v:
            if k not in self.c:
                if len(self.c) > 5000: self.c.clear()
                self.c[k] = self._voir(n, typ)
            return self.c[k]
    def _voir(self, n, typ):
        if typ == "PERSONNE" and " " not in n and "-" not in n: return "homonymes"      # un prénom ou un nom seul désigne trop de monde
        if typ == "LIEU" and any(p >= 2000 for _, _, p in self._geo(n)): return "connu"
        mieux = "inconnu"
        for z in self.Z:
            r = self._wiki(z, n, typ)
            if r in ("connu", "homonymes"): return r
            if r == "peu connu": mieux = r
        return "peu connu" if mieux == "inconnu" and typ == "LIEU" and self._geo(n) else mieux
    def _wiki(self, z, n, typ):
        i = self._page(z, n)
        if not i: return "inconnu"
        h = bytes(i.content[:4_000_000]).decode("utf8", "replace"); x = re.sub(r"<style.*?</style>|<[^>]+>", " ", h, flags=re.S)
        if re.search(r"peut désigner|peut faire référence|page d.homonymie|patronyme|nom de famille|may (?:also )?refer to|surname", x[:1500]) or typ == "PERSONNE" and any(z.has_entry_by_path((n + s).replace(" ", "_")) for s in (" (homonymie)", " (disambiguation)")): return "homonymes"
        if typ == "PERSONNE" and not re.search(r"\bné(?:e)?\b|\bmort(?:e)?\b|naissance|nationalité|\bborn\b|\bdied\b", x[:12000], re.I): return "peu connu"
        return "connu" if i.size >= (self.SEUIL if typ == "PERSONNE" else 15_000) else "peu connu"
    def outil(self, n):
        """Logiciel, matériel ou technique informatique connus : les masquer rendrait la réponse fausse sans protéger personne."""
        k = ("outil", n.lower())
        with self.v:
            if k not in self.c:
                o = False
                for z in self.Z:
                    i = self._page(z, n)
                    if i:
                        x = re.sub(r"\s+", " ", re.sub(r"<style.*?</style>|<table.*?</table>|<[^>]+>", " ", bytes(i.content[:400_000]).decode("utf8", "replace"), flags=re.S))[:2500]
                        o = bool(re.search(r"logiciel|syst[èe]me d.exploitation|langage de|informatique|cybers[ée]curit|[ée]quipement r[ée]seau|protocole|virtualisation|base de donn[ée]es|software|operating system|programming language|networking|database", x, re.I)) and i.size > 8000 and not re.search(r"services? (?:du num[ée]rique|informatiques|et d.ing)|SSII|\bESN\b|soci[ée]t[ée] de (?:conseil|services)|op[ée]rateur (?:de|mobile|t[ée]l)|fournisseur d.acc[èe]s|IT services|consulting company|telecommunications operator", x[:1500], re.I)       # une société de services est souvent un employeur
                    if o: break
                self.c[k] = o
            return self.c[k]
    def _geo(self, n): return [] if not self.db else self.db.execute("select pays, region, pop from l where n=?", (plat(n).replace("-", " "),)).fetchall()
    def region(self, lieu):
        """Zone large d'un lieu, ou None s'il y a un doute (plusieurs lieux du même nom, dans des pays différents et de taille comparable)."""
        R = sorted(self._geo(lieu), key=lambda x: -x[2])
        if not R: return None
        P = {p for p, _, q in R if q * 5 >= R[0][2]}
        if len(P) > 1: return None
        G = {r for p, r, q in R if p == R[0][0] and q * 5 >= R[0][2]}
        return f"{R[0][0]}, {G.pop()}" if len(G) == 1 and R[0][1] and R[0][0] in ("France", "Nouvelle-Calédonie", "Belgique", "Canada") else R[0][0]
