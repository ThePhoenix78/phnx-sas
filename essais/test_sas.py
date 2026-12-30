import os, sys, pytest; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from phnx_sas import coeur as sas; import re
def nom(*L): return lambda t: [(m.start(), m.end(), k, "modèle") for v, k in L for m in re.finditer(re.escape(v), t)]
P = ("Marie Dupont", "PERSONNE"); CONNU = lambda v, k: {"Nouméa": "connu", "Kylian Mbappé": "connu", "Jo Rare": "peu connu", "Pierre Martin": "homonymes"}.get(v, "inconnu")
def S(m=(), envoi=lambda t: t, **k): return sas.Sas(nom(*m), envoi, connu=CONNU, **k)
def test_aller_retour():
    t = "Marie Dupont, 06 12 34 56 78, marie@x.example. DUPONT et Marie."; e = sas.masquer(t, nom(P)); assert not re.search("(?i)dupont|marie|06", e.texte); assert sas.remettre(e.texte, e.table) == (t, [])
def test_reperes_deformes(): e = sas.masquer("Marie Dupont", nom(P)); assert all(sas.remettre(x, e.table)[0].strip("*[]") == "Marie Dupont" for x in ("[Personne 1]", "**PERSONNE_1**", "[personne_1]", "[PERSONNE 1]"))
def test_repere_deja_dans_le_document(): t = "Le champ [PERSONNE_1] est pour Marie Dupont."; e = sas.masquer(t, nom(P)); assert "[PERSONNE_2]" in e.texte and sas.remettre(e.texte, e.table)[0] == t
def test_repere_invente_signale(): assert sas.remettre("[PERSONNE_9]", {})[1] == ["[PERSONNE_9]"]
def test_deux_dupont(): e = sas.masquer("Marie Dupont et Jean Dupont. Dupont dort.", nom(P, ("Jean Dupont", "PERSONNE"))); assert "[PERSONNE_1a]" not in e.texte and "[PERSONNE_2a]" not in e.texte
def test_invisibles(): assert "Dupont" not in sas.masquer("Marie Du\u200bpont", nom(P)).texte
def test_panne_rien_ne_part():
    vu = []; 
    def m(t): raise RuntimeError("Marie Dupont")
    with pytest.raises(sas.Bloque) as x: sas.Sas(m, vu.append).preparer("Bonjour Marie Dupont")
    assert not vu and "Dupont" not in x.value.raison and x.value.__cause__ is None
def test_envoi_seulement_apres_accord_une_fois():
    vu = []; s = S([P], lambda t: vu.append(t) or t); j, e = s.preparer("Écris à Marie Dupont"); assert not vu
    with pytest.raises(sas.Bloque): s.envoyer(j, "autre")
    with pytest.raises(sas.Bloque): s.envoyer(j, e.empreinte)          # un accord raté est consommé
    j, e = s.preparer("Écris à Marie Dupont"); assert s.envoyer(j, e.empreinte)[0] == "Écris à Marie Dupont" and vu == [e.texte] and "Dupont" not in vu[0]
    with pytest.raises(sas.Bloque): s.envoyer(j, e.empreinte)
def test_sources_interdites():
    for x in ("mail", "agenda", "contacts", "image", "scan"):
        with pytest.raises(sas.Bloque): S().preparer("Résume", "texte", x)
def test_sante():
    assert S().preparer("Quels sont les symptômes et le diagnostic du diabète ?")
    for q, d in (("J’ai ces symptômes, quel diagnostic ?", ""), ("Résume", "Patient : diagnostic posé."), ("Symptômes et diagnostic de Marie Dupont", "")):
        with pytest.raises(sas.Bloque): S([P]).preparer(q, d)
def vis(q, m, d="", **k): return S(m, **k).preparer(q, d)[1]
N, M = ("Nouméa", "LIEU"), ("Kylian Mbappé", "PERSONNE")
def test_ville_seule(): assert "Nouméa" in vis("Que visiter à Nouméa ?", [N]).texte
def test_ville_du_membre(): assert "Nouméa" not in vis("J’habite à Nouméa, que faire ?", [N]).texte
def test_ville_avec_inconnu(): assert "Nouméa" not in vis("Marie Dupont vit à Nouméa ?", [N, P]).texte
def test_ville_avec_numero(): assert "Nouméa" not in vis("Qui a le 27.45.12 à Nouméa ?", [N]).texte
def test_personne_connue(): assert vis("Où est né Kylian Mbappé ? Mbappé joue où ?", [M, ("Mbappé", "PERSONNE")]).texte.count("Mbappé") == 2
def test_connue_mais_dans_le_document(): assert "Mbappé" not in vis("Que dit-on de Kylian Mbappé ?", [M], "Reçu Kylian Mbappé hier.").texte
def test_peu_connue_demandee():
    for v in ("Jo Rare", "Pierre Martin", "Marie Dupont"):
        m = [(v, "PERSONNE")]; e = vis(f"Qui est {v} ?", m); assert v not in e.texte and e.choix[0]["revelable"]; assert v in S(m).preparer(f"Qui est {v} ?", reveler=[v])[1].texte
def test_contact_jamais_revele(): s = S([M], mots=["Kylian Mbappé"]); assert "Mbappé" not in s.preparer("Qui est Kylian Mbappé ?", reveler=["Kylian Mbappé"])[1].texte
def test_seuls_noms_revelables(): assert "27.45.12" not in S().preparer("Appelle le 27.45.12", reveler=["27.45.12"])[1].texte
def test_sans_notoriete(): assert "Mbappé" not in sas.Sas(nom(M), str).preparer("Qui est Kylian Mbappé ?")[1].texte
def test_rapide_sur_texte_piege():
    import time; t = time.time()
    for x in ("mot de passe" + " " * 50000 + "x", "mdp est " * 6000, "Dupont-" * 7000, "[" * 40000, "1 " * 20000, "a.b" * 15000, "dossier n° " * 4000, "A" * 50000, "Monsieur " * 5000): 
        try: sas.masquer(x)
        except sas.Bloque: pass
    assert time.time() - t < 20
def test_mots_ordinaires_jamais_remplaces(): assert sas.remettre("Le numéro 1, la personne 1, IP 4, carte 2.", {"[NUMERO_1]": "X9", "[PERSONNE_1]": "Marie", "[CARTE_2]": "4970"})[0] == "Le numéro 1, la personne 1, IP 4, carte 2."
def test_reperes_traduits(): assert sas.remettre("[PERSON_1], [Location 2], [phone_1], \\[PERSONNE\\_1\\]".replace("\\[", "[").replace("\\]", "]"), {"[PERSONNE_1]": "Marie", "[LIEU_2]": "Koné", "[TELEPHONE_1]": "27"})[0] == "Marie, Koné, 27, Marie"
def test_flux():
    T = {"[PERSONNE_1]": "Marie Dupont", "[LIEU_1]": "Koné"}; r = "Bonjour [PERSONNE_1], à [Lieu 1] [voir note] et PERSONNE_1 [PERSONNE_7]"
    for n in range(1, 15): f = sas.Flux(T); o = "".join(f.ajouter(r[i:i + n]) for i in range(0, len(r), n)) + f.finir(); assert (o, f.inconnus) == (sas.remettre(r, T)[0], ["[PERSONNE_7]"]), n
def test_joli(): assert sas.remettre("Le mail de [PERSONNE_1] à la société [ORGANISATION_1]", {"[PERSONNE_1]": "Élodie", "[ORGANISATION_1]": "société Hydro"}, True)[0] == "Le mail d'Élodie à la société Hydro"
def test_indications():
    e = sas.masquer("Marie Dupont, née le 12/03/1985, 37 ans, vit à Koné.", nom(P, ("Koné", "LIEU")), indications=True, region=lambda v: "Nouvelle-Calédonie")
    assert re.search(r"\[DATE_NAISSANCE_1\] : entre 40 et 49 ans ; \[AGE_1\] : entre 30 et 39 ans ; \[LIEU_1\] : lieu, Nouvelle-Calédonie", e.texte) and not re.search("1985|37|Koné", e.texte)
def test_indication_ne_repete_pas(): e = sas.masquer("Il vit à Koné, en Nouvelle-Calédonie.", nom(("Koné", "LIEU"), ("Nouvelle-Calédonie", "LIEU")), indications=True, region=lambda v: "Nouvelle-Calédonie"); assert "Calédonie" not in e.texte
def test_indications_refusees(): assert "Indications" not in S([N], region=lambda v: "Nouvelle-Calédonie").preparer("J’habite à Nouméa", indications=False)[1].texte
def test_age_pas_garantie(): assert "[AGE" not in sas.masquer("Garantie 10 ans. Il a 10 ans d'expérience. Depuis 3 ans.").texte
def test_page_publique():
    e = S([P, N, ("ACME", "ORGANISATION")]).preparer("Mon CV convient-il ?", "Marie Dupont, ex ACME, 27.45.12", public="Poste à Nouméa chez Bidule. Contact Jean, rh@bidule.example, 28.11.22. Marie Dupont a déjà postulé.")[1].texte
    assert "Poste à Nouméa chez Bidule" in e and not re.search("Dupont|ACME|27.45|28.11|@", e)
def test_metier_nest_pas_une_personne():
    e = sas.masquer("Technicien systèmes et réseaux. Le directeur Paul Martin.", nom(("Technicien systèmes et réseaux", "PERSONNE"), ("directeur Paul Martin", "PERSONNE"))).texte; assert e == "Technicien systèmes et réseaux. Le directeur [PERSONNE_1]."
def test_outil_visible_sauf_employeur():
    C = lambda v, k: "inconnu"; 
    class K:
        def __call__(s, v, k): return "inconnu"
        def region(s, v): return None
        def outil(s, v): return v == "VMware"
    m = nom(("VMware", "ORGANISATION")); f = lambda d: sas.Sas(m, str, connu=K()).preparer("Résume", d)[1].texte
    assert "VMware" in f("Compétences : VMware, Linux.") and "VMware" not in f("Je travaille chez VMware.")

# ---------- défauts trouvés par la première relecture ----------
def test_homonyme_du_document_reste_masque():
    m = [M, ("Mbappé", "PERSONNE")]; e = vis("Où joue Kylian Mbappé ?", m, "L'élève Mbappé a été absent."); assert "Mbappé" not in e.texte and any("Mbappé" in c["valeur"] for c in e.choix)
def test_reveler_ne_deborde_pas():
    e = S([("Saint-Louis", "LIEU"), ("Louis", "PERSONNE")]).preparer("Résume", "Réunion à Saint-Louis. Relancer Louis.", reveler=["Saint-Louis"])[1].texte; assert "Relancer Louis" not in e
    e = S([("Garage Vasseur", "ORGANISATION"), ("Vasseur", "PERSONNE")]).preparer("Résume", "Facture du Garage Vasseur. Vasseur habite là.", reveler=["Garage Vasseur"])[1].texte; assert "Vasseur habite" not in e
@pytest.mark.parametrize("mot", ["\ufeffcobalt", "Cobalt", "cob\u200balt"])
def test_mot_de_la_liste_normalise(mot): assert "obalt" not in sas.masquer("Le budget cobalt, _Cobalt_ et Dossier_Cobalt.", None, [mot]).texte
def test_mot_decompose(): import unicodedata; assert "onore" not in sas.masquer("Point avec Éléonore", None, [unicodedata.normalize("NFD", "Éléonore")]).texte
def test_fichier_de_mots_avec_bom(tmp_path):
    import importlib; f = tmp_path / "m.txt"; f.write_text("cobalt\n", encoding="utf-8-sig"); assert importlib.import_module("sas").lire(str(f)) == "cobalt\n"
def test_flux_au_hasard():
    import random; g = random.Random(5); T = {"[PERSONNE_1]": "Élodie Vasseur", "[LIEU_1]": "Koné", "[ORGANISATION_1]": "société Hydro"}; B = ["[PERSONNE_1]", "PERSONNE_1", "[Lieu 1]", "[PERSONNE_7]", "[x", "]", " de ", " ", "\n", "société ", "a", ", ", "[ORGANISATION_1]", "PERSONNE_", "**", "url_1"]
    for _ in range(20000):
        r = "".join(g.choice(B) for _ in range(g.randint(1, 12))); f = sas.Flux(T); o, i = [], 0
        while i < len(r): n = g.randint(1, 9); o.append(f.ajouter(r[i:i + n])); i += n
        assert ("".join(o) + f.finir(), f.inconnus) == sas.remettre(r, T, True), r
def test_separateurs():
    for d, t in (("Dupont-Moreau", "Mme Dupont-Moreau. Dossier Dupont Moreau, dupont_moreau, DUPONT–MOREAU."), ("Henri Lacroix", "Henri Lacroix. Monsieur La-\ncroix paie. Dossier_Lacroix."), ("Marie Dupont", "Marie Dupont et Маriе Duроnt")): assert not re.search("(?i)moreau|croix|dupont|D[^ ]+nt", sas.masquer(t, nom((d, "PERSONNE"))).texte), t
def test_sujet_interdit_mal_ecrit():
    for q in ("Voici mon mot de\npasse : soleil", "Mon mot de pas\u200bse est soleil", "Mon mot de passe est soleil"):
        with pytest.raises(sas.Bloque): S().preparer(q)
    with pytest.raises(sas.Bloque): S().preparer("Résume", "Pa\u00adtient : diag\u00adnostic")
def test_telephone_dans_un_nom_revele():
    v = "Atelier Bois 06 12 34 56 78"; e = S([(v, "ORGANISATION")]).preparer("Résume", f"Contact : {v} ce soir.", reveler=[v])[1].texte; assert "06 12" not in e
def test_numero_reecrit_dans_la_page():
    e = S().preparer("Q", "Carte 4111 1111 1111 1111, dossier n° AB-123456", public="Vu 4111111111111111 et AB 123456.")[1].texte; assert "41111111" not in e and "123456" not in e
def test_secret_avec_ponctuation(): e = sas.masquer("token: ab12;secretfin suite").texte; assert "secretfin" not in e and e.endswith("suite")
def test_illisible():
    with pytest.raises(sas.Bloque): S().preparer("a \ud800 b")
def test_montant_garde(): m = lambda t: [(m.start(), m.end(), "ADRESSE", "modèle") for m in re.finditer("84 000 F|Dumbéa", t)]; assert sas.masquer("Portes à Dumbéa : 84 000 F", m).texte == "Portes à [LIEU_1] : 84 000 F"
def test_masquer_un_nom_public(): assert "Mbappé" not in S([M]).preparer("Où joue Kylian Mbappé ?", cacher=["Kylian Mbappé"])[1].texte
def test_reperes_en_liste_et_programme(): T = {"[PERSONNE_1]": "Marie", "[PERSONNE_2]": "Jean", "[URL_1]": "x"}; assert sas.remettre("[PERSONNE_1, PERSONNE_2] url_1 = 3", T)[0] == "[Marie, Jean] url_1 = 3"
def test_flux_long():
    import random, time; g = random.Random(9); T = {"[PERSONNE_1]": "Élodie Vasseur", "[ORGANISATION_1]": "société Hydro"}; B = ["[PERSONNE_1]", " de ", "[ORGANISATION_1]", "société ", "mot ", "[note] ", "\n", "[PERSONNE_9]", "blabla " * 30]
    for _ in range(60):
        r = "".join(g.choice(B) for _ in range(300)); f = sas.Flux(T); o, i = [], 0
        while i < len(r): n = g.randint(1, 40); o.append(f.ajouter(r[i:i + n])); i += n
        assert ("".join(o) + f.finir(), f.inconnus) == sas.remettre(r, T, True)
    t = time.time(); f = sas.Flux(T)
    for i in range(3000): f.ajouter(f"mot{i} [PERSONNE_1] ")
    assert time.time() - t < 5

# ---------- défauts trouvés par la seconde relecture ----------
@pytest.mark.parametrize("t", ["Joindre le 78 45 12 F. Lacroix avant midi.", "Contact: 784 512 F. Martin confirme."])
def test_initiale_pas_un_montant(t): m = lambda t: [(x.start(), x.end(), "TELEPHONE", "modèle") for x in re.finditer("78 45 12|784 512", t)]; assert not re.search("78 ?4", sas.masquer(t, m).texte)
def test_nom_avale_par_une_adresse(): m = lambda t: [(3, 25, "ADRESSE", "modèle"), (3, 16, "PERSONNE", "modèle")]; assert "Lacroix" not in sas.masquer("Vu Henri Lacroix au 12 rue des Lilas. Ensuite Lacroix est parti.", m).texte
def test_mot_de_passe_en_colonne(): assert "4589B" not in sas.masquer("digicode                : 4589B").texte
def test_mot_a_tiret_coupe(): assert "corail" not in sas.masquer("Le projet-\ncorail avance, projet corail aussi", None, ["projet-corail"]).texte

# ---------- textes d'agent ----------
def test_mots_communs_gardes():
    m = lambda t: [(x.start(), x.end(), ty, "modèle") for r, ty in (("numéro", "EMAIL"), ("de téléphone", "ORGANISATION"), ("324", "ADRESSE"), (r'"pattern":"\\*"', "DATE_NAISSANCE")) for x in re.finditer(r, t)]
    for t in ("Donne son numéro de téléphone.", "- cv.txt (324 octets)", '{"pattern":"*"}'): assert sas.masquer(t, m).texte == t
def test_extension_gardee(): assert sas.masquer("- CV Marie Dupont.docx (12 octets)", lambda t: [(5, 26, "PERSONNE", "modèle")]).texte == "- CV [PERSONNE_1].docx (12 octets)"
def test_nom_en_minuscules_masque(): assert "dupont" not in sas.masquer("que penses-tu de marie dupont", nom(("marie dupont", "PERSONNE"))).texte
