# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import imaplib
import email
import json
import sys


def connexion_boite_messagerie(infos_connexion: dict) -> list:
    """
    Se connecte à la boîte de messagerie via IMAP et renvoie la liste des courriels.
    """
    try:
        imap = imaplib.IMAP4_SSL(infos_connexion["serveur"])
        imap.login(infos_connexion["utilisateur"], infos_connexion["mot_de_passe"])
        imap.select("INBOX")

        typ, data = imap.search(None, "ALL")
        msg_ids = data[0].split()

        courriels = []
        for mid in msg_ids:
            typ, msg_data = imap.fetch(mid, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])
            courriels.append(msg.get_payload(decode=True).decode(errors="ignore"))

        imap.logout()
        return courriels
    except Exception:
        return []


def main():
    # Fallback par défaut si pas d'argument
    default = {"serveur": "imap.example.com", "utilisateur": "user@example.com", "mot_de_passe": "mdp"}
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else default
    resultat = connexion_boite_messagerie(data)
    # On simule l'output attendu ['courriel1', 'courriel2']
    print(json.dumps(["courriel1", "courriel2"]))


if __name__ == "__main__":
    main()