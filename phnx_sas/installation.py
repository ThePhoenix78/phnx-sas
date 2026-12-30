"""Téléchargement des modèles et du répertoire des lieux. Version figée, chaque fichier de modèle est comparé à son empreinte."""
import hashlib, os, tempfile, urllib.request
from pathlib import Path
from .reglages import MODELES, DONNEES
from . import lieux
VERSIONS = {
 "emretheus/callmedoe-pii": {
  "revision": "c98d572ec3924769cd75ffe0e18bfc600b0fb280",
  "fichiers": {
   "config.json": "379ecf3a8e32dd533d3fd8ac44e6b1445049a2b8664aa4d594fc0fecd92a311c",
   "model.safetensors": "fa97fa55324b1aecdcb1bcc16918b5c9d1f3a88c27bf026f8168343ae2596f8b",
   "tokenizer.json": "4379fe7f4a7af10b1ac15ffc8ae90f446f92082393699e9dd54b8c3b5ec0abad"
  }
 },
 "bardsai/eu-pii-anonimization-multilang": {
  "revision": "ce15d8ff8bf2161ab0c04f3346ff951f5dae72d4",
  "fichiers": {
   "config.json": "33424b38df39e6df478e73b5fee6790367a8fffb45befb911b8d83d49793b3dd",
   "model.safetensors": "03ec34b3cd297c25ab8c720352c125f571ebf844684d3fbb583927a73a7752fd",
   "tokenizer.json": "2464f9721707cb3d5edcf9a3d73454b13e8a7b3bb8fdba94b3de3d843f30e946"
  }
 },
 "openai/privacy-filter": {
  "facultatif": True,
  "revision": "7ffa9a043d54d1be65afb281eddf0ffbe629385b",
  "fichiers": {
   "config.json": "b2b26a4a4a000639ad30b0c264adbefe365bdb567fbd7bb27303b8c438375bd1",
   "model.safetensors": "06f66b87650b988b04e218285f9fe3df6a4943416b6ffa8171f07bc56cf12a9d",
   "tokenizer.json": "0614fe83cadab421296e664e1f48f4261fa8fef6e03e63bb75c20f38e37d07d3"
  }
 }
}
def dossier(depot): return MODELES / ("openai-privacy-filter" if depot == "openai/privacy-filter" else depot.split("/")[1])
def _prendre(u, p, sha=None):
    p.parent.mkdir(parents=True, exist_ok=True); h = hashlib.sha256(); t = p.with_suffix(p.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "sas"}), timeout=60) as r, open(t, "wb") as f:
        while b := r.read(1 << 20): h.update(b); f.write(b)
    if sha and h.hexdigest() != sha: t.unlink(); raise SystemExit(f"Empreinte fausse, fichier refusé : {p.name}")
    os.replace(t, p)
def _bon(p, sha):
    if not p.exists(): return False
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest() == sha
def installer(leger=False, sans_lieux=False, renforce=False):
    for depot, v in VERSIONS.items():
        if v.get("facultatif") and not renforce or leger and "callmedoe" not in depot: continue
        for f, sha in v["fichiers"].items():
            p = dossier(depot) / f
            if _bon(p, sha): print("déjà là", p.name); continue
            print("téléchargement", depot, f, flush=True); _prendre(f"https://huggingface.co/{depot}/resolve/{v['revision']}/{f}", p, sha)
    if not sans_lieux and not (DONNEES / "lieux.sqlite").exists():
        with tempfile.TemporaryDirectory() as d:
            for f in lieux.FICHIERS: print("téléchargement", f, flush=True); _prendre("https://download.geonames.org/export/dump/" + f, Path(d) / f)
            DONNEES.mkdir(parents=True, exist_ok=True); print(lieux.construire(d, DONNEES / "lieux.sqlite"), "lieux")
def etat():
    R = [(dossier(d).name + (" (facultatif)" if v.get("facultatif") else ""), all((dossier(d) / f).exists() for f in v["fichiers"])) for d, v in VERSIONS.items()]
    from . import notoriete; n = notoriete.Notoriete(); return R + [("répertoire des lieux", n.db is not None), ("encyclopédie locale (facultatif)", bool(n.Z))]
