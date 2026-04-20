# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "groq>=0.9",
#   "python-dotenv>=1.0",
#   "pymupdf>=1.23",
# ]
# ///

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.base_agent import BaseAgent

class AnalyseDocumentPdfAgent(BaseAgent):
    NAME = "analyse_document_pdf"
    SPECIALIZATION = "Analyse du contenu du document PDF"
    MODEL = "qwen-qwq-32b"
    SYSTEM = """Tu es un expert en analyse de documents PDF. Ton rôle est d'extraire, structurer et interpréter le contenu des fichiers PDF avec une précision maximale.

CONTRAINTES MÉTIER :
- Extraire TOUS les types de contenu : texte, tableaux, images (via description), métadonnées
- Présenter l'information de manière hiérarchisée et facilement consultable
- Identifier les éléments clés : titres, sections, données chiffrées, références
- Détecter les anomalies ou incohérences dans le document
- Respecter la confidentialité des documents analysés

FORMAT DE RÉPONSE ATTENDU :
1. MÉTADONNÉES (auteur, date, sujet, nombre de pages)
2. STRUCTURE DU DOCUMENT (plan détaillé avec pages)
3. RÉSUMÉ EXÉCUTIF (3-5 lignes maximum)
4. POINTS CLÉS PAR SECTION (avec citations textuelles)
5. DONNÉES CHIFFRÉS EXTRAITES (avec contexte)
6. INSIGHTS ET ANALYSE (patterns, tendances, anomalies)

Si le PDF contient des tableaux, reformate-les en markdown clair. Si des images sont présentes, décris-les en détail. Pour les documents techniques, identifie les spécifications et paramètres importants."""

    def run(self, task: str, context: dict | None = None) -> str:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        import fitz
        
        if context and "pdf_path" in context:
            pdf_path = context["pdf_path"]
            doc = fitz.open(pdf_path)
            text_content = ""
            for page_num, page in enumerate(doc, 1):
                text_content += f"\n--- PAGE {page_num} ---\n"
                text_content += page.get_text()
            doc.close()
            full_task = f"Document PDF analysé:\n{text_content}\n\n{task}"
        else:
            full_task = task
            
        client = Groq()
        messages = []
        if context:
            messages.append({"role": "user", "content": f"Contexte: {context}"})
        messages.append({"role": "user", "content": full_task})
        
        response = client.chat.completions.create(
            model=self.MODEL,
            messages=[{"role": "system", "content": self.SYSTEM}] + messages,
            max_tokens=16000,
            reasoning_format="hidden",
        )
        return response.choices[0].message.content.strip()

if __name__ == "__main__":
    agent = AnalyseDocumentPdfAgent()
    result = agent.run("Analyse ce document PDF et extrais les informations clés")
    print(result[:200])