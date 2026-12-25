"""Exemple complet pour l'API de Tamis. Aucune installation : Python 3.10 ou plus suffit.

    TAMIS_CLE=tamis_… python exemple_api.py ventes.csv "Quels produits dois-je arrêter ?"

Mode automatique : seules les corrections sans risque sont appliquées.
"""

import json
import mimetypes
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = os.environ.get("TAMIS_API", "https://tamis-api-production.up.railway.app")
CLE = os.environ.get("TAMIS_CLE", "")


def appeler(methode: str, chemin: str, corps: bytes | None = None, **entetes: str) -> bytes:
    """Un appel, avec de nouveaux essais si le serveur se réveille ou demande d'attendre."""
    entetes = {nom.replace("_", "-"): valeur for nom, valeur in entetes.items()}
    demande = urllib.request.Request(
        API + chemin, corps, {"Authorization": f"Bearer {CLE}", **entetes}, method=methode
    )
    for essai in range(6):
        try:
            with urllib.request.urlopen(demande, timeout=120) as reponse:
                return reponse.read()
        except urllib.error.HTTPError as erreur:
            attente = int(erreur.headers.get("Retry-After", 5))
            if erreur.code not in (429, 502, 503) or attente > 120 or essai == 5:
                sys.exit(f"Erreur {erreur.code} : {erreur.read().decode()}")
        except OSError:  # réseau coupé ou délai dépassé
            if essai == 5:
                sys.exit("Le serveur ne répond pas.")
            attente = 5
        time.sleep(attente)
    raise AssertionError


def formulaire(fichier: Path, champs: dict[str, str]) -> tuple[bytes, str]:
    limite = uuid.uuid4().hex
    parties = [
        f'--{limite}\r\nContent-Disposition: form-data; name="{nom}"\r\n\r\n{valeur}\r\n'.encode()
        for nom, valeur in champs.items()
    ]
    genre = mimetypes.guess_type(fichier.name)[0] or "application/octet-stream"
    parties.append(
        f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="{fichier.name}"\r\n'
        f"Content-Type: {genre}\r\n\r\n".encode()
    )
    parties += [fichier.read_bytes(), f"\r\n--{limite}--\r\n".encode()]
    return b"".join(parties), f"multipart/form-data; boundary={limite}"


def lisible(objet: dict[str, object]) -> dict[str, object]:
    """Un fichier piégé peut contenir des caractères qui commandent le terminal : on les retire."""
    return {
        cle: "".join(c for c in v if unicodedata.category(c)[0] != "C") if isinstance(v, str) else v
        for cle, v in objet.items()
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # sinon Windows refuse certains caractères
    if not CLE or len(sys.argv) < 2:
        sys.exit(__doc__)
    fichier, objectif = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else ""
    corps, genre = formulaire(fichier, {"objective": objectif, "mode": "auto"})
    # La même Idempotency-Key à chaque essai : une coupure ne crée pas deux analyses.
    envoi = appeler(
        "POST", "/v1/jobs", corps, Content_Type=genre, Idempotency_Key=str(uuid.uuid4())
    )
    chemin = f"/v1/jobs/{json.loads(envoi)['id']}"

    while (tache := json.loads(appeler("GET", chemin)))["status"] in ("queued", "running"):
        print(f"{tache['status']} : {tache['step']}")
        time.sleep(3)
    if tache["status"] != "completed":
        sys.exit(f"Échec : {tache['error']}")

    resultat = json.loads(appeler("GET", chemin + "/result"), object_hook=lisible)
    print(f"\nQualité : {tache['quality']['before']} → {tache['quality']['after']} sur 100")
    print(resultat["message"] or resultat["answer"] or "")
    for decision in resultat["decisions"]:
        print(f"\n[{decision['confidence']}] {decision['title']}\n  {decision['evidence']}")
        if decision["explanation"]:
            print(f"  {decision['explanation']}")
        print(f"  → {decision['action']}")
    rapport = fichier.with_name(f"{fichier.stem}-rapport.pdf")
    rapport.write_bytes(appeler("GET", chemin + "/files/pdf"))
    print(f"\nRapport enregistré : {rapport}")


if __name__ == "__main__":
    main()
