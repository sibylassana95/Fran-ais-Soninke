import json
import requests
import logging
from django.db.models import Q
from django.http import JsonResponse
from .models import Traduction, Contribution
from django.shortcuts import render, redirect
from django.contrib import messages
from django.conf import settings
from groq import Groq as GroqClient
from .traduction_helpers import (
    get_traduction_exacte,
    get_exemples_similaires,
    get_exemples_aleatoires,
)
from .traduction_prompts import get_system_prompt_traduction, get_user_prompt_traduction

logger = logging.getLogger(__name__)


# ── Chargement initial du JSON GitHub en mémoire ─────────────────────────────
# Utilisé comme cache rapide en plus de la BD
_traductions_cache = {}

def _charger_cache():
    global _traductions_cache
    if _traductions_cache:
        return  # Déjà chargé
    try:
        url = "https://raw.githubusercontent.com/sibylassana95/Fran-ais-Soninke/main/data/langue.json"
        resp = requests.get(url, timeout=5)
        data = json.loads(resp.text)
        for item in data:
            fr = list(item.keys())[0].capitalize()
            sn = list(item.values())[0]
            _traductions_cache[fr] = sn
    except Exception as e:
        logger.warning(f"Cache JSON GitHub non chargé : {e}")

_charger_cache()


# ── Traduction via Groq IA ────────────────────────────────────────────────────
def _traduire_avec_ia(texte: str, direction: str) -> tuple[str, bool]:
    """
    Traduit un texte via Groq en utilisant des exemples de la BD comme contexte.

    Returns:
        (traduction, ia_utilisee) — bool indique si l'IA a été appelée
    """
    try:
        # On cherche des exemples similaires pour guider l'IA
        exemples = get_exemples_similaires(texte, direction, max_exemples=15)
        if len(exemples) < 5:
            # Compléter avec des exemples aléatoires si peu de similaires
            exemples += get_exemples_aleatoires(n=15)

        system = get_system_prompt_traduction(exemples, direction)
        user_msg = get_user_prompt_traduction(texte, direction)

        client = GroqClient(api_key=settings.GROQ_API_KEY)
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=150,
            temperature=0.2,  # Faible température = plus précis pour la traduction
        )
        resultat = completion.choices[0].message.content.strip()
        return resultat, True

    except Exception as e:
        logger.error(f"Traduction IA - erreur Groq : {e}")
        return "Traduction indisponible pour l'instant", False


def suggestions(request):
    """
    Retourne des suggestions d'autocomplétion enrichies.
    Chaque suggestion contient le mot source + sa traduction pour l'affichage.
    """
    phrase = request.GET.get('phrase', '')
    direction = request.GET.get('direction', 'fr-sn')
    suggestions = []

    if phrase and len(phrase) >= 2:
        if direction == 'fr-sn':
            # Priorité aux mots qui commencent par la phrase (istartswith en premier)
            starts = list(Traduction.objects.filter(
                francais__istartswith=phrase
            ).values('francais', 'soninke')[:6])
            contains = list(Traduction.objects.filter(
                francais__icontains=phrase
            ).exclude(
                francais__istartswith=phrase
            ).values('francais', 'soninke')[:4])
            resultats = starts + contains
            suggestions = [
                {'mot': r['francais'], 'traduction': r['soninke']}
                for r in resultats
            ]
        else:
            starts = list(Traduction.objects.filter(
                soninke__istartswith=phrase
            ).values('soninke', 'francais')[:6])
            contains = list(Traduction.objects.filter(
                soninke__icontains=phrase
            ).exclude(
                soninke__istartswith=phrase
            ).values('soninke', 'francais')[:4])
            resultats = starts + contains
            suggestions = [
                {'mot': r['soninke'], 'traduction': r['francais']}
                for r in resultats
            ]

    return JsonResponse(suggestions, safe=False)


def traduction(request):
    word_count = Traduction.objects.count()
    direction = request.POST.get('direction', 'fr-sn')
    ia_utilisee = False  # Pour afficher un badge dans le template

    if request.method == 'POST':
        if direction == 'fr-sn':
            phrase_input = request.POST.get('phrase_francaise', '').strip()
            phrase_clean = ' '.join(phrase_input.split()).capitalize()
            traduction_output = ''

            if phrase_clean:
                # ── Niveau 1 : cache JSON GitHub ──────────────────────────────
                if phrase_clean in _traductions_cache:
                    traduction_output = _traductions_cache[phrase_clean]

                # ── Niveau 2 : base de données Django ─────────────────────────
                elif (result := get_traduction_exacte(phrase_clean, 'fr-sn')):
                    traduction_output = result

                # ── Niveau 3 : IA Groq ────────────────────────────────────────
                else:
                    traduction_output, ia_utilisee = _traduire_avec_ia(phrase_clean, 'fr-sn')

            return render(request, 'index.html', {
                'traduction_soninke': traduction_output,
                'phrase_francaise': phrase_input,
                'word_count': word_count,
                'direction': direction,
                'ia_utilisee': ia_utilisee,
            })

        else:  # sn-fr
            phrase_soninke = request.POST.get('phrase_soninke', '').strip()
            phrase_clean = ' '.join(phrase_soninke.split())
            traduction_francaise = ''

            if phrase_clean:
                # ── Niveau 1 : cache JSON GitHub ──────────────────────────────
                for fr, sn in _traductions_cache.items():
                    if sn.lower() == phrase_clean.lower():
                        traduction_francaise = fr
                        break

                # ── Niveau 2 : base de données Django ─────────────────────────
                if not traduction_francaise:
                    result = get_traduction_exacte(phrase_clean, 'sn-fr')
                    if result:
                        traduction_francaise = result

                # ── Niveau 3 : IA Groq ────────────────────────────────────────
                if not traduction_francaise:
                    traduction_francaise, ia_utilisee = _traduire_avec_ia(phrase_clean, 'sn-fr')

            return render(request, 'index.html', {
                'traduction_francaise': traduction_francaise,
                'phrase_soninke': phrase_soninke,
                'word_count': word_count,
                'direction': direction,
                'ia_utilisee': ia_utilisee,
            })

    # GET — page vide
    return render(request, 'index.html', {
        'word_count': word_count,
        'direction': direction,
    })

def traductionauto(request):
    url = "https://raw.githubusercontent.com/sibylassana95/Fran-ais-Soninke/main/data/langue.json"
    response = requests.get(url)
    data = json.loads(response.text)
    for traduction in data:
        francais = list(traduction.keys())[0].capitalize()
        soninke = list(traduction.values())[0]
        if not Traduction.objects.filter(francais=francais).exists():
            Traduction.objects.create(francais=francais, soninke=soninke)
    
    contributions = Contribution.objects.all()
    for contrib in contributions:
        francais = contrib.francais.strip().capitalize()
        soninke = contrib.soninke.strip()
        if not Traduction.objects.filter(francais=francais).exists():
            Traduction.objects.create(francais=francais, soninke=soninke)
    
    messages.success(request, 'Traductions ajoutées avec succès.')
    return redirect('traduction')



def contribution(request):
    if request.method == 'POST':
        nom_complet = request.POST.get('nom_complet')
        francais = request.POST.get('francais')
        soninke = request.POST.get('soninke')
        if len(nom_complet) > 30 or len(francais) > 30 or len(soninke) > 30:
            messages.error(request, 'Les mots ne doivent pas dépasser 30 caractères.')
        else:
            contribution = Contribution.objects.create(nom_complet=nom_complet, francais=francais, soninke=soninke)
            messages.success(request, 'Votre contribution a été ajoutée avec succès.')
            return redirect('contribution')
    return render(request, 'contribution.html')


def about(request):
    return render(request, 'about.html')

# Error handlers
def handler400(request, exception):
    return render(request, '400.html', status=400)

def handler403(request, exception):
    return render(request, '403.html', status=403)

def handler404(request, exception):
    return render(request, '404.html', status=404)

def handler500(request):
    return render(request, '500.html', status=500)

def handler503(request):
    return render(request, '503.html', status=503)