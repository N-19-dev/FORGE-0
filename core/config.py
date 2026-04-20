"""
FORGE-0 :: Config
Mapping node → modèle Groq (modèles actifs Mars 2026).
"""

MODELS = {
    "master":    "llama-3.3-70b-versatile",         # Architecte  — planification, suivi d'instructions
    "smith":     "moonshotai/kimi-k2-instruct",        # Forgeron    — excellence en génération de code
    "judge":     "llama-3.1-8b-instant",             # Juge        — raisonnement rapide et compact
    "librarian": "meta-llama/llama-4-scout-17b-16e-instruct",  # Bibliothécaire — indexation et mémoire
}
