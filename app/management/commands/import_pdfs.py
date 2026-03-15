"""
Commande Django pour importer les traductions des PDFs dans la base de données.

Usage :
    python manage.py import_pdfs
    python manage.py import_pdfs --force   # Écrase les existants

Placer ce fichier dans :
    votre_app/management/commands/import_pdfs.py
(créer les dossiers __init__.py si nécessaire)
"""
import re
from app.models import Traduction
import pdfplumber
import os
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Importe les traductions des PDFs (glossaire + Parlons Soninké) dans la BD'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Mettre à jour les traductions déjà existantes',
        )

    def handle(self, *args, **options):
        # Import ici pour éviter les imports circulaires
        

        force = options['force']
        livres_dir = os.path.join(settings.STATIC_ROOT, 'livres')

        glossaire_path = os.path.join(livres_dir, 'glossaire-soninke-fran-ais.pdf')
        parlons_path = os.path.join(livres_dir, 'Parlons_soninke.pdf')

        all_pairs = {}  # key=soninke_lower → (soninke, francais)

        # ── 1. Extraction du Glossaire ────────────────────────────────────────
        if os.path.exists(glossaire_path):
            self.stdout.write('📖 Lecture du Glossaire Soninké-Français...')
            try:
                with pdfplumber.open(glossaire_path) as pdf:
                    for page in pdf.pages:
                        tables = page.extract_tables()
                        for table in tables:
                            for row in table:
                                cells = [c.strip() for c in row if c and c.strip()]
                                if len(cells) < 2:
                                    continue
                                soninke_raw = cells[0]
                                francais_raw = cells[-1]

                                # Ignorer les entêtes
                                skip = ['Mot Soninké', 'Traduction', 'GLOSSAIRE',
                                        'A B C', 'Singulier', 'Pluriel']
                                if any(p in soninke_raw or p in francais_raw for p in skip):
                                    continue

                                # Nettoyer le soninké
                                soninke = re.sub(r'\s*\([^)]*\)', '', soninke_raw).strip()
                                soninke = re.split(r'\s{2,}', soninke)[0].strip()

                                if (soninke and francais_raw
                                        and len(soninke) >= 2
                                        and not re.match(r'^[\d\s]+$', soninke)):
                                    key = soninke.lower()
                                    if key not in all_pairs:
                                        all_pairs[key] = (soninke.capitalize(), francais_raw)

                self.stdout.write(f'  ✅ {len(all_pairs)} paires extraites du glossaire')
            except Exception as e:
                self.stderr.write(f'  ❌ Erreur glossaire : {e}')
        else:
            self.stderr.write(f'  ⚠️  Glossaire non trouvé : {glossaire_path}')

        count_after_glossaire = len(all_pairs)

        # ── 2. Extraction de Parlons Soninké (pages dictionnaire 124-149) ────
        if os.path.exists(parlons_path):
            self.stdout.write('📖 Lecture de Parlons Soninké...')
            try:
                with pdfplumber.open(parlons_path) as pdf:
                    for page_idx in range(123, 149):
                        if page_idx >= len(pdf.pages):
                            break
                        page = pdf.pages[page_idx]
                        text = page.extract_text() or ""
                        lines = text.split('\n')

                        i = 0
                        while i < len(lines):
                            line = lines[i].strip()
                            if not line:
                                i += 1
                                continue

                            # Pattern inline : "SoninkeWord    FrenchWord"
                            m = re.match(
                                r'^([A-Za-zÀ-ÿñÑ\-]+(?:\s*\([^)]*\))?)\s{3,}([A-Za-zÀ-ÿ].+)$',
                                line
                            )
                            if m:
                                part1 = re.sub(r'\s*\([^)]*\)', '', m.group(1)).strip()
                                part2 = m.group(2).strip()
                                # Heuristique soninké vs français (x, ñ, q = soninké)
                                if re.search(r'[xñqX]', part1) or part1[0].islower():
                                    sn, fr = part1, part2
                                else:
                                    sn, fr = part1, part2

                                sn = sn.capitalize()
                                if len(sn) >= 2 and len(fr) >= 2:
                                    key = sn.lower()
                                    if key not in all_pairs:
                                        all_pairs[key] = (sn, fr)
                            i += 1

                nouveaux = len(all_pairs) - count_after_glossaire
                self.stdout.write(f'  ✅ {nouveaux} nouvelles paires extraites de Parlons Soninké')
            except Exception as e:
                self.stderr.write(f'  ❌ Erreur Parlons Soninké : {e}')
        else:
            self.stderr.write(f'  ⚠️  Fichier non trouvé : {parlons_path}')

        # ── 3. Import en base de données ──────────────────────────────────────
        self.stdout.write(f'\n💾 Import de {len(all_pairs)} paires en base de données...')

        crees = 0
        maj = 0
        ignores = 0

        for key, (soninke, francais) in all_pairs.items():
            existing = Traduction.objects.filter(soninke__iexact=soninke).first()
            if existing:
                if force:
                    existing.francais = francais
                    existing.save()
                    maj += 1
                else:
                    ignores += 1
            else:
                Traduction.objects.create(soninke=soninke, francais=francais)
                crees += 1

        self.stdout.write(self.style.SUCCESS(

            f'\n🎉 Import terminé !'
            f'\n   ✅ Créés   : {crees}'
            f'\n   🔄 Mis à jour : {maj}'
            f'\n   ⏭️  Ignorés  : {ignores}'
            f'\n   📊 Total BD  : {Traduction.objects.count()}'
        ))
