"""Dans une application Python : aperçu, accord de la personne, puis envoi."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phnx_sas
def service_externe(texte):                       # remplacez par votre appel ; `texte` ne contient que des repères
    return "Reçu : " + texte
sas = phnx_sas.creer(service_externe, mots=["Projet Corail"])
try:
    jeton, apercu = sas.preparer("Résume ce document.", "Henri Lacroix a appelé le 78 45 12 au sujet du Projet Corail.")
    print("CE QUI PARTIRAIT :\n" + apercu.texte)
    if input("Envoyer ? (oui/non) ") == "oui": print("RÉPONSE :\n" + sas.envoyer(jeton, apercu.empreinte)[0])
except phnx_sas.Bloque as x: print("Rien n'est parti :", x.raison)
