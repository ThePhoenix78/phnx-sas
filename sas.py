"""Commandes du sas de confidentialité. python sas.py --help"""
import argparse, json, os, secrets, sys
def lire(x): return (sys.stdin.read() if x == "-" else open(x, encoding="utf-8-sig").read()).lstrip("\ufeff")
def ecrire(p, t):
    f = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)          # jamais d'écrasement ; lisible par ce compte seulement (Linux, macOS)
    with os.fdopen(f, "w", encoding="utf-8") as h: h.write(t)
def main():
    for s in (sys.stdout, sys.stdin, sys.stderr): s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="sas.py", description="Masque un texte avant un service externe, puis remet les vraies valeurs."); c = p.add_subparsers(dest="c", required=True)
    a = c.add_parser("installer", help="télécharge les modèles et le répertoire des lieux"); a.add_argument("--leger", action="store_true", help="un seul modèle (281 Mo)"); a.add_argument("--sans-lieux", action="store_true"); a.add_argument("--renforce", action="store_true", help="ajoute le troisième détecteur, facultatif (2,8 Go)")
    c.add_parser("verifier", help="dit ce qui est prêt")
    a = c.add_parser("masquer", help="masque un fichier texte"); a.add_argument("fichier", help="fichier UTF-8, ou - pour l'entrée"); a.add_argument("--sortie", required=True); a.add_argument("--table", required=True, help="correspondances : à garder secrètes"); a.add_argument("--question", default=""); a.add_argument("--mots", help="fichier de noms à toujours masquer, un par ligne"); a.add_argument("--reveler", action="append", default=[]); a.add_argument("--sans-indications", action="store_true"); a.add_argument("--leger", action="store_true"); a.add_argument("--renforce", action="store_true", help="troisième détecteur (OpenAI Privacy Filter), plus lent")
    a = c.add_parser("remettre", help="remet les vraies valeurs dans une réponse"); a.add_argument("fichier"); a.add_argument("--table", required=True)
    a = c.add_parser("serveur", help="page de relecture et API"); a.add_argument("--port", type=int, default=8790); a.add_argument("--adresse", default="127.0.0.1"); a.add_argument("--externe", help="adresse du service, par exemple https://exemple/v1 (sans elle, la réponse est simulée)"); a.add_argument("--modele", default=""); a.add_argument("--relais", action="store_true", help="ouvre /v1/chat/completions, SANS relecture"); a.add_argument("--mots"); a.add_argument("--leger", action="store_true"); a.add_argument("--renforce", action="store_true", help="troisième détecteur (OpenAI Privacy Filter), plus lent"); a.add_argument("--jeton", action="store_true", help="exige un jeton, même sur cette machine")
    o = p.parse_args(); mots = [x.strip() for x in lire(o.mots).splitlines() if x.strip()] if getattr(o, "mots", None) else []
    if o.c == "installer": from phnx_sas import installation; installation.installer(o.leger, o.sans_lieux, o.renforce); return
    if o.c == "verifier":
        from phnx_sas import installation
        for n, b in installation.etat(): print(("prêt    " if b else "absent  ") + n)
        return
    from phnx_sas import coeur, creer, detecteurs
    if o.c == "remettre":
        t, i = coeur.remettre(lire(o.fichier), json.loads(lire(o.table)), True); print(t); i and print("Repères inconnus :", ", ".join(i), file=sys.stderr); return
    d = detecteurs.RENFORCE if o.renforce else detecteurs.LEGER if o.leger else None
    if o.renforce or d is None and os.environ.get("SAS_RENFORCE") == "1":
        from phnx_sas import installation
        if not (installation.dossier("openai/privacy-filter") / "model.safetensors").exists(): sys.exit("Troisième détecteur absent : python sas.py installer --renforce")
    if o.c == "masquer":
        try: _, e = creer(None, mots, d).preparer(o.question, lire(o.fichier), reveler=o.reveler, indications=not o.sans_indications)
        except coeur.Bloque as x: sys.exit("Rien n'a été écrit. " + x.raison)
        ecrire(o.sortie, e.texte); ecrire(o.table, json.dumps(e.table, ensure_ascii=False, indent=1)); print(len(e.table), "élément(s) masqué(s). Relisez", o.sortie, "avant tout envoi."); return
    from phnx_sas import serveur, reglages
    distant = o.adresse not in ("127.0.0.1", "localhost", "::1"); jeton = None
    if distant or o.jeton:
        f = reglages.DONNEES / "jeton.txt"; reglages.DONNEES.mkdir(parents=True, exist_ok=True)
        if not f.exists(): ecrire(f, secrets.token_urlsafe(32))
        jeton = f.read_text(encoding="utf-8").strip(); print("Jeton d'accès dans", f)
    if o.relais and not o.externe: sys.exit("--relais demande --externe.")
    if o.externe and not o.modele: sys.exit("--externe demande --modele.")
    envoi = serveur.amont(o.externe, os.environ.get("SAS_CLE_EXTERNE", ""), o.modele) if o.externe else serveur.simule
    app = serveur.application(creer(envoi, mots, d), jeton, o.port, o.relais); print(f"Sas prêt : http://{o.adresse}:{o.port}/", "" if o.externe else "(réponse simulée, rien ne part)"); o.relais and print("ATTENTION : le relais envoie sans relecture par une personne.")
    from werkzeug.serving import run_simple; run_simple(o.adresse, o.port, app, threaded=True)
if __name__ == "__main__": main()
