"""
Prompts pour le moteur de traduction IA Français ↔ Soninké.
L'IA est guidée par des exemples réels de la BD + connaissance des PDFs.
"""

# Connaissances extraites des PDFs pour enrichir le prompt
PDF_CONTEXT = """
📚 CONNAISSANCES LINGUISTIQUES (extraites de "Parlons Soninké" et du Glossaire)

Caractéristiques phonétiques du soninké :
- Lettres spéciales : ñ, x (guttural), q (uvulaire)
- Voyelles longues doublées : aa, ee, ii, oo, uu
- Consonnes géminées : nn, tt, kk (prononciation forte)
- Le "x" soninké = son similaire au "ch" allemand dans "Bach"

Structure grammaticale :
- Prédicatifs : "wa" (présent), "da" (passé affirmatif), "ma" (passé négatif)
- Postpositions : "di" (dans), "ra" (à), "yi" (à/dans), "ña" (à/pour)
- Noms : singulier et pluriel distinct

Salutations :
- Matin : Beeta | Soir : Sunka | Après-midi : Lella
- Oui : Iyo/Yabo | Non : Feti | D'accord : Ayiwa
- Merci : Maama | Bienvenue : Bissimilla | S'il vous plaît : Sooxo

Nombres : 1=baane, 2=fillo, 3=sikko, 4=naani, 5=karago, 6=tumu, 7=ñeru, 8=segu, 9=kabu, 10=tanmu, 100=kame
"""


def get_system_prompt_traduction(exemples: list[dict], direction: str) -> str:
    """
    Génère le prompt système pour la traduction IA.

    Args:
        exemples: Liste de dicts {francais, soninke} issus de la BD
        direction: 'fr-sn' (Français → Soninké) ou 'sn-fr' (Soninké → Français)
    """
    if direction == 'fr-sn':
        mission = """Tu es un expert en traduction Français → Soninké (Soninkara).
Le soninké est une langue mandée parlée au Sénégal, Mali, Gambie et Mauritanie.
Ta mission : traduire du français vers le soninké avec précision."""
    else:
        mission = """Tu es un expert en traduction Soninké → Français.
Le soninké (Soninkara) est une langue mandée parlée au Sénégal, Mali, Gambie et Mauritanie.
Ta mission : traduire du soninké vers le français avec précision."""

    exemples_text = ""
    if exemples:
        exemples_text = "\n📖 EXEMPLES DU DICTIONNAIRE (style de référence)\n"
        for ex in exemples[:20]:
            fr = ex.get('francais', '')
            sn = ex.get('soninke', '')
            if fr and sn:
                exemples_text += f"  {fr} → {sn}\n"

    rules = """
🎯 RÈGLES STRICTES
1. Réponds UNIQUEMENT avec la traduction — aucune explication
2. Mot seul → mot traduit uniquement
3. Phrase → phrase complète traduite
4. Respecte l'orthographe soninké : ñ, x, q, voyelles longues (aa, ee, ii, oo, uu)
5. Inspire-toi du style des exemples ci-dessus
6. Donne toujours une traduction, même approximative — ne dis jamais "je ne sais pas"
7. Aucune parenthèse ni commentaire dans la réponse

FORMAT : traduction uniquement, rien d'autre.
"""

    return mission + PDF_CONTEXT + exemples_text + rules


def get_user_prompt_traduction(texte: str, direction: str) -> str:
    if direction == 'fr-sn':
        return f"Traduis en soninké : {texte}"
    else:
        return f"Traduis en français : {texte}"