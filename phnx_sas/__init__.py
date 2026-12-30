"""Sas de confidentialité : masque un texte avant un service externe, remet les vraies valeurs dans la réponse."""
from .coeur import Sas, Bloque, Flux, CONSIGNE, masquer, remettre
__version__ = "1.3"
def creer(envoi, mots=(), detecteur=None):
    """Sas prêt à l'emploi. envoi(texte) -> réponse du service externe ; mots : noms à toujours masquer."""
    from . import detecteurs, notoriete
    return Sas(detecteurs.charger(detecteur or detecteurs.DEFAUT), envoi, mots, notoriete.Notoriete())
