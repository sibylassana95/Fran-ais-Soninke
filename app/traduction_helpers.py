"""
Helper pour récupérer le contexte de traduction pour l'IA.
Fournit des exemples de la BD pour guider Groq sur le style soninké.
"""
from .models import Traduction
import logging

logger = logging.getLogger(__name__)


def get_traduction_exacte(mot: str, direction: str) -> str | None:
    """
    Cherche une traduction exacte dans la base de données.
    Retourne la traduction ou None si introuvable.
    """
    try:
        mot_clean = mot.strip().capitalize() if direction == 'fr-sn' else mot.strip()
        if direction == 'fr-sn':
            t = Traduction.objects.filter(francais__iexact=mot_clean).first()
            return t.soninke if t else None
        else:
            t = Traduction.objects.filter(soninke__iexact=mot_clean).first()
            return t.francais if t else None
    except Exception as e:
        logger.error(f"Traduction exacte - erreur : {e}")
        return None


def get_exemples_similaires(mot: str, direction: str, max_exemples: int = 10) -> list[dict]:
    """
    Cherche des traductions similaires dans la BD pour donner des exemples à l'IA.
    Retourne une liste de paires {francais, soninke}.
    """
    try:
        if direction == 'fr-sn':
            resultats = Traduction.objects.filter(
                francais__icontains=mot[:4]  # préfixe de 4 lettres
            ).values('francais', 'soninke')[:max_exemples]
        else:
            resultats = Traduction.objects.filter(
                soninke__icontains=mot[:4]
            ).values('francais', 'soninke')[:max_exemples]

        return list(resultats)
    except Exception as e:
        logger.error(f"Exemples similaires - erreur : {e}")
        return []


def get_exemples_aleatoires(n: int = 20) -> list[dict]:
    """
    Retourne des exemples aléatoires de la BD pour donner du contexte à l'IA
    sur le style et les patterns de la langue soninké.
    """
    try:
        return list(
            Traduction.objects.order_by('?')[:n].values('francais', 'soninke')
        )
    except Exception as e:
        logger.error(f"Exemples aléatoires - erreur : {e}")
        return []


def get_stats_traduction() -> dict:
    """Retourne les statistiques de la base de traduction."""
    try:
        return {
            'total': Traduction.objects.count(),
        }
    except Exception as e:
        logger.error(f"Stats traduction - erreur : {e}")
        return {'total': 0}
