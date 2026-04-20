# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys
import json

def definition_format(collected_info: dict) -> str:
    """
    Définit le format d'entrée et de sortie attendu à partir des informations collectées.
    
    Args:
        collected_info: dictionnaire contenant les informations collectées
        
    Returns:
        chaîne formatée décrivant le format d'entrée et de sortie
    """
    # Par défaut, format d'entrée JSON et format de sortie Markdown
    format_entree = "JSON"
    format_sortie = "Markdown"
    
    # Analyse des informations collectées pour adapter les formats si nécessaire
    if isinstance(collected_info, dict):
        # Vérification de la présence d'informations spécifiques
        if 'type_donnees' in collected_info:
            type_donnees = collected_info['type_donnees'].lower()
            if 'texte' in type_donnees:
                format_entree = "Texte brut"
            elif 'csv' in type_donnees:
                format_entree = "CSV"
            elif 'xml' in type_donnees:
                format_entree = "XML"
        
        if 'format_sortie_souhaite' in collected_info:
            format_sortie = collected_info['format_sortie_souhaite']
    
    return f"format d'entrée : {format_entree}, format de sortie : {format_sortie}"

def main():
    # Récupération des données d'entrée
    if len(sys.argv) > 1:
        try:
            collected_info = json.loads(sys.argv[1])
        except json.JSONDecodeError:
            # Si ce n'est pas du JSON, considérer comme texte simple
            collected_info = {"informations": sys.argv[1]}
    else:
        # Valeur par défaut pour test
        collected_info = {"informations": "informations collectées"}
    
    # Application du skill
    resultat = definition_format(collected_info)
    
    # Affichage du résultat
    print(resultat)

if __name__ == "__main__":
    main()