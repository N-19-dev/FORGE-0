# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import email
import email.policy
import os
import sys
from pathlib import Path


def extraire_pdf(message_raw: str, chemin_acces: str) -> str:
    """
    Extrait le fichier PDF joint depuis l'email brut (RFC 822) et le copie vers chemin_acces.
    Retourne le chemin absolu du fichier extrait.
    """
    msg = email.message_from_string(message_raw, policy=email.policy.default)

    for part in msg.walk():
        if part.get_content_disposition() == "attachment":
            filename = part.get_filename()
            if filename and filename.lower().endswith(".pdf"):
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                dest = Path(chemin_acces) / filename
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(payload)
                return str(dest.resolve())

    raise ValueError("Aucun fichier PDF trouvé dans le message")


def main() -> None:
    # Exemple par défaut : message minimal avec un PDF en pièce jointe
    exemple_email = """\
From: sender@example.com
To: recipient@example.com
Subject: Test avec PDF
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="frontier"

--frontier
Content-Type: text/plain

Ci-joint le fichier PDF demandé.

--frontier
Content-Type: application/pdf
Content-Disposition: attachment; filename="document.pdf"

%PDF-1.4
1 0 obj
<<
/Type /Catalog
/Pages 2 0 R
>>
endobj
2 0 obj
<<
/Type /Pages
/Kids [3 0 R]
/Count 1
>>
endobj
3 0 obj
<<
/Type /Page
/Parent 2 0 R
/MediaBox [0 0 612 792]
>>
endobj
xref
0 4
0000000000 65535 f 
0000000010 00000 n 
0000000053 00000 n 
0000000100 00000 n 
trailer
<<
/Size 4
/Root 1 0 R
>>
startxref
179
%%EOF
--frontier--
"""

    # Récupération des arguments ou valeurs par défaut
    if len(sys.argv) > 2:
        message_raw = sys.argv[1]
        chemin_acces = sys.argv[2]
    else:
        message_raw = exemple_email
        chemin_acces = "/tmp/extraction_test"

    chemin_fichier = extraire_pdf(message_raw, chemin_acces)
    print(chemin_fichier)


if __name__ == "__main__":
    main()