# Sas de confidentialité (SAS : Service d’Anonymisation Sortante)
Version 1.6. Il masque les données personnelles d'un texte **sur votre machine**, avant l'envoi à un service d'IA externe, puis remet les vraies valeurs dans la réponse.

```
« Rappelle Henri Lacroix au 78 45 12 »  ->  « Rappelle [PERSONNE_1] au [TELEPHONE_1] »  ->  service externe
« Cher [PERSONNE_1]… »                  ->  « Cher Henri Lacroix… »
```
**À savoir avant tout.** C'est une pseudonymisation, pas un anonymat. Le masquage oublie parfois quelque chose, et le contexte peut suffire à reconnaître quelqu'un. Faites toujours relire l'aperçu par une personne. Les règles visent surtout le français.

**Aucun modèle d'IA n'est inclus** : la commande `installer` les télécharge (1,4 Go) et contrôle leur empreinte.

## Démarrage
Python 3.11 ou plus, 64 bits. Aucune carte graphique nécessaire.
```
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt        (Linux : venv/bin/python)
venv\Scripts\python sas.py installer
venv\Scripts\python sas.py verifier
venv\Scripts\python sas.py serveur
```
Ouvrez http://127.0.0.1:8790/ : sans service externe, la réponse est simulée et rien ne part.
Sous Debian et Ubuntu, il faut le paquet `python3-venv`. Sous Linux sans carte graphique, installez d'abord `torch` depuis https://download.pytorch.org/whl/cpu : c'est bien plus léger.

## Quatre façons de l'intégrer
| Votre cas | Utilisez | Relecture par une personne |
|---|---|---|
| Application Python | `phnx_sas.creer(...)` : voir `exemples/python_direct.py` | oui, par l'aperçu |
| Autre langage, vous appelez déjà le service externe | `/v1/masquer` puis `/v1/remettre` : voir `exemples/api.mjs` | à vous de montrer l'aperçu |
| Le sas appelle le service externe | `/v1/preparer` puis `/v1/envoyer` | aperçu obligatoire ; à vous de le montrer à une personne |
| Logiciel existant compatible « chat/completions » | relais `/v1/chat/completions` : changez seulement l'adresse | **non** |

### Brancher un service externe
```
set SAS_CLE_EXTERNE=votre clé            (Linux : export)
python sas.py serveur --externe https://service.example/v1 --modele nom-du-modele
```
La clé n'est lue que dans l'environnement, jamais écrite. `https` est obligatoire, sauf vers cette machine. Les redirections sont refusées.

### Relais
Ajoutez `--relais`, puis donnez à votre logiciel l'adresse `http://127.0.0.1:8790/v1`. Texte seulement : images, fichiers et appels d'outils sont refusés, car ils ne passeraient pas par le masquage. La réponse peut arriver par morceaux (`"stream": true`). **Personne ne relit** : réservez-le à des textes peu sensibles.

### Avec phnx-rag (questions sur vos documents)
```
vos documents -> recherche (chez vous) -> question + passages -> SAS : masque -> IA externe
                                             vraie réponse <- SAS : remet les valeurs <-
```
La recherche, l'index et la lecture des pages scannées restent sur votre machine. Seuls la question et les passages trouvés sortent, masqués. Rien n'est à modifier dans phnx-rag.

**1. Lancer le sas** (première fenêtre, à laisser ouverte), dans le dossier du sas :
```
Windows PowerShell :  $env:SAS_CLE_EXTERNE = "votre clé"
Invite de commandes : set SAS_CLE_EXTERNE=votre clé
Linux :               export SAS_CLE_EXTERNE="votre clé"

python sas.py serveur --externe https://service.example/v1 --modele nom-du-modele --relais
```
**2. Vérifier** : http://127.0.0.1:8790/sante doit afficher `"relais": true`.

**3. Dire à phnx-rag de passer par le sas** (seconde fenêtre), dans le dossier de phnx-rag :
```
Windows PowerShell :  $env:RAG_LLM_URL = "http://127.0.0.1:8790/v1"
Invite de commandes : set RAG_LLM_URL=http://127.0.0.1:8790/v1
Linux :               export RAG_LLM_URL=http://127.0.0.1:8790/v1
```
**4. S'en servir comme d'habitude** :
```
python rag.py demander "Quel est le loyer ?" --dossier mes-documents
python rag.py discuter --dossier mes-documents
python rag.py serveur --dossier mes-documents
```
- Le modèle utilisé est celui donné au sas (`--modele`) ; `RAG_LLM_MODELE` est ignoré. La clé reste dans le sas : phnx-rag ne la connaît pas.
- **Revenir au modèle local** : fermez la fenêtre de phnx-rag, ou effacez `RAG_LLM_URL`.
- **Sas arrêté** : phnx-rag affiche « modèle indisponible » et rien ne part.
- **« Modèle indisponible » alors que le sas tourne** : regardez sa fenêtre. `422` : contenu refusé (santé, justice, banque, mot de passe) ; gardez un modèle local pour ces documents. `502` : le service externe ne répond pas ou refuse la clé.
- Une question donne plusieurs appels : recherche, réponse, relecture. `--no-relecture` en retire un.
- Les montants, les dates ordinaires et les titres de fichiers sans nom restent visibles. Personne ne relit avant l'envoi : essayez d'abord avec des documents inventés.
- Ces réglages valent aussi pour tout autre logiciel qui parle à un modèle par `/v1/chat/completions`.

### API
Tout est en JSON. Un refus répond `422` avec `{"bloque": "raison"}`, sans contenu du document.
| Route | Envoyez | Recevez |
|---|---|---|
| `POST /v1/preparer` | `question`, `document`, `public`, `reveler` et `cacher` (listes), `indications` (vrai par défaut), `source` | `texte`, `choix`, `jeton`, `empreinte` |
| `POST /v1/envoyer` | `jeton`, `empreinte` | `reponse`, `inconnus`. Un accord sert une seule fois, pour ce texte exact |
| `POST /v1/masquer` | comme `preparer` | `texte`, `choix`, `suivi` (1 heure), `consigne` à donner au modèle |
| `POST /v1/remettre` | `suivi`, `reponse` | `reponse`, `inconnus` |
| `GET /sante` | | état |

- `document` : texte privé. `public` : page web ouverte à tous ; on n'y masque que les données déjà vues dans le texte privé, les e-mails, téléphones, IBAN, cartes et mots de passe.
- `cacher` : noms publics à masquer quand même.
- `reveler` : noms que la personne accepte d'envoyer. Un e-mail, un téléphone, un numéro ou un mot de passe ne peut jamais être révélé ainsi.
- `source` : `mail`, `agenda`, `contacts`, `image` et `scan` sont toujours refusés.
- La table des correspondances reste en mémoire dans le sas. Elle n'est jamais renvoyée ni écrite. Un redémarrage l'efface. Un seul processus à la fois.

### Ouvrir à d'autres machines
`--adresse 0.0.0.0` exige alors un jeton, créé dans `donnees/jeton.txt` : `Authorization: Bearer …`. Placez un serveur HTTPS devant : sans lui, les textes circulent en clair. Le jeton donne accès à tout le service : il n'y a pas de comptes séparés.

### Réponse qui arrive par morceaux, en Python
`phnx_sas.Flux(table)` remet les valeurs au fil de l'eau, même si un repère est coupé en deux : `flux.ajouter(morceau)` à chaque morceau, puis `flux.finir()`. La table est dans `apercu.table`.

### Conversation avec un agent, en Python
Un agent renvoie tout l'historique à chaque étape. `Conversation` garde les mêmes repères du début à la fin et n'analyse chaque texte qu'une fois :
```python
from phnx_sas import creer
from phnx_sas.conversation import Conversation, CONSIGNE_AGENT
conv = Conversation(creer(None))
textes = conv.masquer([("question", "Résume ce contrat"), ("document", contenu)])     # tout l'historique, à chaque appel
reponse = conv.remettre(reponse_externe)            # ou conv.flux() si elle arrive par morceaux
arguments = conv.json_remis(arguments_json)         # appel d'outil : vraies valeurs, avant de l'exécuter chez vous
```
Genres : `question`, `document` (lu par un outil), `reponse` (texte ou appel d'outil passé ; `json_masque` pour les arguments), `fixe` (vos consignes, sans donnée personnelle). Un document sur un sujet interdit est remplacé par un avertissement. Pour une recherche web, passez les arguments sans les remettre.

## Sans serveur
```
python sas.py masquer exemples/facture.txt --sortie a_envoyer.txt --table secret.json
python sas.py remettre reponse.txt --table secret.json
```
`secret.json` contient les vraies valeurs : gardez-le pour vous, puis effacez-le.

## Ce qui est masqué
Personnes, organisations, lieux, adresses, e-mails, téléphones, IBAN, cartes, numéros (dossier, sécurité sociale, SIRET, plaque…), dates de naissance, âges, sites, adresses IP, mots de passe. Un nom trouvé une fois est cherché partout, même avec d'autres accents, tirets ou majuscules. Vos propres mots : `--mots fichier.txt`, un par ligne.

**Indications larges**, pour que la réponse reste utile : « entre 30 et 39 ans », « lieu, Nouvelle-Calédonie, province Sud ». Elles s'éteignent avec `"indications": false`.

**Villes et personnes connues.** Dans une question seule, un nom public part en clair : sinon le service externe ne pourrait pas répondre. Il redevient masqué si la question parle d'une personne inconnue, d'un numéro ou de « j'habite à… », ou si le nom figure aussi dans le document. Un nom peu connu, partagé par plusieurs personnes ou introuvable est masqué ; la personne peut choisir de l'envoyer.
Le contrôle se fait **sur votre machine** : répertoire mondial des lieux (téléchargé par `installer`) et, si vous l'avez, Wikipédia hors ligne. Pour l'ajouter : `pip install libzim`, puis placez `wikipedia_fr_all_*.zim` (https://library.kiwix.org) dans `encyclopedies/`. Sans lui, aucune personne n'est jugée connue.
Les logiciels et marques informatiques connus restent visibles, sauf après « chez », « employeur »… Un employeur cité autrement peut donc rester visible : vérifiez l'aperçu. Sans cela, un CV perdait ses compétences et la réponse devenait fausse. Il faut Wikipédia hors ligne.

**Ce que le sas refuse d'envoyer** : sujet de santé, de justice ou de banque lié à une personne ou à un document, mot de passe annoncé, texte illisible ou de plus de 60 000 caractères, panne du détecteur. Ces filtres se fondent sur des mots : ils peuvent bloquer à tort ou laisser passer.

## Mesures
70 documents inventés, 535 données, jamais vus pendant la mise au point des règles de détection :
| Réglage | Données masquées | Personnes | Documents sans aucun oubli | Mots masqués à tort | Temps pour 1 000 caractères |
|---|---|---|---|---|---|
| **Deux modèles (par défaut)** | 98,3 % | 244 sur 245 | 61 sur 70 | 3,6 % | 0,24 s |
| Trois modèles (`--renforce`, facultatif) | 98,7 % | 244 sur 245 | 63 sur 70 | 3,9 % | 0,75 s |
| Un modèle (`--leger`, 281 Mo) | 95,3 % | 244 sur 245 | 53 sur 70 | 2,9 % | 0,10 s |

Oublis fréquents : morceaux de noms d'organisations, dates et téléphones en toutes lettres, noms coupés par un scan. Le chargement prend environ 15 secondes, et la mémoire 1,5 à 3 Go. Annotations non relues par une personne. **Mesurez sur vos propres textes** :
```
python essais/mesurer.py essais/jeu_exemple.jsonl "callmedoe@0.2+eu-pii@0.2" --voir
```
Format : une ligne JSON par document, avec `⟦PERSONNE|Henri Lacroix⟧` autour de chaque donnée.

## Contrôle renforcé (facultatif)
Un troisième détecteur, OpenAI Privacy Filter, relit le texte après les deux autres. Il fonctionne aussi sur votre machine : rien n'est envoyé à OpenAI.
```
python sas.py installer --renforce        (2,8 Go de plus)
python sas.py serveur --renforce …
```
Sur nos 70 documents, il évite 2 oublis sur 9, triple le temps de masquage et demande environ 6 Go de mémoire en plus. Seul, il ne masque que 72 % des données de nos textes français : il complète les deux autres, il ne les remplace pas. En Python ou pour un autre programme : `SAS_RENFORCE=1`.

## Réglages
| Variable | Rôle | Par défaut |
|---|---|---|
| `SAS_MODELES` | dossier des modèles | `modeles/` |
| `SAS_DONNEES` | lieux, jeton | `donnees/` |
| `SAS_ENCYCLOPEDIES` | dossiers des fichiers Wikipédia | `encyclopedies/` |
| `SAS_RENFORCE` | `1` : troisième détecteur | éteint |
| `SAS_CLE_EXTERNE` | clé du service externe | vide |

## Fichiers
`phnx_sas/conversation.py` : agents. `coeur.py` : règles, masquage, contrôle de sortie, remise en clair. `detecteurs.py` : modèles. `notoriete.py`, `lieux.py` : noms publics. `serveur.py` : API et relais. `installation.py` : téléchargements. `sas.py` : commandes. Essais : `pip install pytest`, puis `python -m pytest essais`.

Un autre détecteur ? Donnez à `Sas(detecteur, envoi)` toute fonction `texte -> [(début, fin, "PERSONNE", "modèle"), …]`. Si elle échoue, rien ne part.

Les lieux viennent de GeoNames (geonames.org).
