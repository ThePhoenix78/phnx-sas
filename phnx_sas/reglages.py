"""Emplacements et réglages. Chaque valeur se change par une variable d'environnement."""
import os
from pathlib import Path
RACINE = Path(__file__).resolve().parent.parent
MODELES = Path(os.environ.get("SAS_MODELES", RACINE / "modeles"))                       # les deux détecteurs
DONNEES = Path(os.environ.get("SAS_DONNEES", RACINE / "donnees"))                       # répertoire des lieux, jeton d'accès
ENCYCLOPEDIES = [x for x in os.environ.get("SAS_ENCYCLOPEDIES", str(RACINE / "encyclopedies")).split(os.pathsep) if x and os.path.isdir(x)]   # fichiers Kiwix wikipedia_fr_all_*.zim, facultatifs
