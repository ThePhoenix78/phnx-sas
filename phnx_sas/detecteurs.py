"""Détecteurs de noms, entreprises, lieux : même interface pour chaque modèle candidat. Tout est lu sur le disque, sans réseau."""
import os, re, json
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
from .reglages import MODELES
D = str(MODELES) + "/"
def genre(l):
    l = re.sub(r"^[BIESLU]-", "", l).upper().replace("-", "_")
    for t, r in (("DATE_NAISSANCE", r"DOB|BIRTH|NAISS"), ("DATE", r"DATE|TIME|AGE$|YEAR"), ("EMAIL", "MAIL"), ("TELEPHONE", r"PHONE|TEL|FAX|CONTACT"), ("IBAN", "IBAN|BIC|SWIFT"), ("CARTE", r"CARD|CARTE|CVV|CCV"), ("SECRET", r"PASS(?!PORT)|SECRET|PIN|KEY|TOKEN|CREDENTIAL|CODE_RECOV"), ("URL", r"URL|WEB|LINK"), ("IP", r"^IP|MAC_|IPV|MACADD"),
                 ("PERSONNE", r"PERSON|NAME(?!.*(COMPANY|ORG))|PRENOM|^NOM|GIVEN|^PER$|USER|SIGNAT"), ("ORGANISATION", r"ORG|COMPAN|EMPLOY|ENTREPR|SOCIET"), ("ADRESSE", r"ADDR|STREET|ZIP|POST|BUILDING|ADRESSE|SECONDARY"), ("LIEU", r"CITY|LOC|STATE|COUNTY|REGION|VILLE|COUNTRY|GPS|COORD|PLACE"), ("NUMERO", r"NUM|ID|SSN|TAX|IBAN|ACCOUNT|VEHICLE|PLATE|VIN|IMEI|LICEN|PASSPORT|SECU|SIRE")):
        if re.search(r, l): return ("ORGANISATION" if t == "PERSONNE" and re.search("COMPANY|ORG", l) else t)
    return None
class Jetons:
    """Classement de chaque mot, par morceaux de 480 jetons qui se recouvrent."""
    def __init__(self, nom, onnx=None, seuil=.5, carte=False, fils=4):
        from tokenizers import Tokenizer
        d = D + nom; self.tok = Tokenizer.from_file(d + "/tokenizer.json"); self.tok.no_truncation(); self.tok.no_padding(); self.seuil = seuil
        c = json.load(open(d + "/config.json", encoding="utf8")); self.lab = {int(k): v for k, v in c["id2label"].items()}; self.g = {i: None if l == "O" else genre(l) for i, l in self.lab.items()}
        if onnx:
            import onnxruntime as o; s = o.SessionOptions(); s.intra_op_num_threads = fils; self.s = o.InferenceSession(d + "/" + onnx, s, providers=["CPUExecutionProvider"]); self.n = [i.name for i in self.s.get_inputs()]; self.f = self._onnx
        else:
            import torch; from transformers import AutoModelForTokenClassification as A
            torch.set_num_threads(fils); self.t = torch; self.dev = "cuda" if carte else "cpu"; self.m = A.from_pretrained(d, local_files_only=True, trust_remote_code=False, use_safetensors=True, dtype=torch.float32).eval().to(self.dev); self.f = self._torch
    def _onnx(self, ids):
        import numpy as np; x = np.array([ids], "int64"); e = {"input_ids": x, "attention_mask": np.ones_like(x), "token_type_ids": np.zeros_like(x)}
        l = self.s.run(None, {k: e[k] for k in self.n})[0][0].astype("float64"); l = np.exp(l - l.max(-1, keepdims=True)); return l / l.sum(-1, keepdims=True)
    def _torch(self, ids):
        with self.t.inference_mode(): return self.m(self.t.tensor([ids], device=self.dev)).logits[0].float().softmax(-1).cpu().numpy()
    def __call__(self, t):
        v = self.tok.encode("a"); sp = [i for i, m in zip(v.ids, v.special_tokens_mask) if m]; av, ap = (sp[:1], sp[-1:]) if len(sp) > 1 else (sp, [])
        e = self.tok.encode(t, add_special_tokens=False); S = []; o = [i for i, g in self.g.items() if g is None and self.lab[i] == "O"]
        for d in range(0, max(1, len(e.ids)), 380):
            ids = e.ids[d:d + 480]
            if not ids: break
            p = self.f(av + ids + ap)[len(av):len(av) + len(ids)]
            for k, q in enumerate(p):
                if 1 - q[o].sum() < self.seuil: continue
                q = q.copy(); q[o] = 0; g = self.g[int(q.argmax())]; a, b = e.offsets[d + k]
                if g in (None, "DATE") or a == b: continue
                if S and S[-1][2] == g and a - S[-1][1] <= 1 and "\n" not in t[S[-1][1]:a]: S[-1][1] = max(b, S[-1][1])
                else: S.append([a, b, g, "modèle"])
            if d + 480 >= len(e.ids): break
        return [tuple(s) for s in S]
def union(*M): return lambda t: [s for m in M for s in m(t)]
DEFAUT = "callmedoe@0.2+eu-pii@0.2"; LEGER = "callmedoe@0.05"      # deux modèles : trois fois moins d'oublis qu'un seul
RENFORCE = DEFAUT + "+openai-privacy-filter@0.2"      # troisième avis facultatif : un peu moins d'oublis, trois fois plus lent
def charger(n=None):
    """'a+b' = les deux ; 'a@0.2' = seuil ; '!' à la fin d'un nom = carte graphique"""
    def un(x):
        c = x.endswith("!"); x = x.rstrip("!"); x, _, s = x.partition("@"); x, _, o = x.partition(":"); s = float(s or .5)
        return Jetons(next(d for d in os.listdir(D) if x in d), "onnx/" + next(f for f in os.listdir(D + next(d for d in os.listdir(D) if x in d) + "/onnx")) if o else None, s, c)
    n = n or (RENFORCE if os.environ.get("SAS_RENFORCE") == "1" else DEFAUT)
    M = [un(x) for x in n.split("+")]; return M[0] if len(M) == 1 else union(*M)
