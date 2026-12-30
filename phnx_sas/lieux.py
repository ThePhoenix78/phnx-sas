"""Répertoire local des lieux : GeoNames (CC BY 4.0) -> lieux.sqlite. Monde : villes de 500 habitants et plus ; tous les lieux habités de France, Belgique, Suisse, Nouvelle-Calédonie, Polynésie, Wallis-et-Futuna."""
import zipfile, sqlite3, io, os
from .coeur import plat
FICHIERS = ["NC.zip", "FR.zip", "BE.zip", "CH.zip", "PF.zip", "WF.zip", "cities500.zip", "admin1CodesASCII.txt", "countryInfo.txt"]
def construire(G, S):
    """G : dossier des fichiers GeoNames ; S : base à créer."""
    G = str(G) + "/"; T = str(S) + ".part"
    if os.path.exists(T): os.remove(T)
    reg = {l.split("\t")[0]: l.split("\t")[1] for l in open(G + "admin1CodesASCII.txt", encoding="utf8")}
    FR = {"NC": "Nouvelle-Calédonie", "FR": "France", "BE": "Belgique", "CH": "Suisse", "PF": "Polynésie française", "WF": "Wallis-et-Futuna", "VU": "Vanuatu", "AU": "Australie", "NZ": "Nouvelle-Zélande", "CA": "Canada", "GB": "Royaume-Uni", "US": "États-Unis", "DE": "Allemagne", "ES": "Espagne", "IT": "Italie", "JP": "Japon", "VN": "Viêt Nam", "ID": "Indonésie"}
    EN = {"New Aquitaine": "Nouvelle-Aquitaine", "Nouvelle-Aquitaine": "Nouvelle-Aquitaine", "Brittany": "Bretagne", "Normandy": "Normandie", "Corsica": "Corse", "Occitanie": "Occitanie", "Grand Est": "Grand Est", "South Province": "province Sud", "North Province": "province Nord", "Loyalty Islands": "îles Loyauté", "Burgundy-Franche-Comté": "Bourgogne-Franche-Comté", "Brussels Capital": "Bruxelles", "Flanders": "Flandre", "Wallonia": "Wallonie", "Quebec": "Québec"}
    pays = {l.split("\t")[0]: FR.get(l.split("\t")[0], l.split("\t")[4]) for l in open(G + "countryInfo.txt", encoding="utf8") if l[0] != "#"}
    d = sqlite3.connect(T); d.execute("create table l(n text, pays text, region text, pop int)"); vu = set()
    for z in ("NC", "FR", "BE", "CH", "PF", "WF", "cities500"):
        for l in io.TextIOWrapper(zipfile.ZipFile(G + z + ".zip").open(z + ".txt"), "utf8"):
            c = l.rstrip("\n").split("\t")
            if c[0] in vu or not (c[6] == "P" or c[6] == "A" and c[7] in ("ADM2", "ADM3", "ADM4") or c[6] == "T" and c[7] == "ISL"): continue
            vu.add(c[0]); r = reg.get(f"{c[8]}.{c[10]}", ""); r = EN.get(r, r); p = int(c[14] or 0)
            for n in {plat(x).replace("-", " ") for x in [c[1], c[2]] + (c[3].split(",") if p > 5000 or z == "NC" else []) if 1 < len(x) < 60}: d.execute("insert into l values(?,?,?,?)", (n, pays.get(c[8], c[8]), r, p))
    d.execute("create index i on l(n)"); d.commit(); n = d.execute("select count(*) from l").fetchone()[0]; d.close(); os.replace(T, S); return n
