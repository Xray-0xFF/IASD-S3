# -*- coding: utf-8 -*-
"""Configuration globale, métadonnées et énoncé du TP 9.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations


import asyncio
import base64
import concurrent.futures
import copy
import csv
import difflib
import io
import json
import math
import mimetypes
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Informations générales
# ---------------------------------------------------------------------------
APP_NAME = "TP Studio — Mini-projet multi-agents"

# Chemins du projet
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
ANNEX_DIR = DATA_DIR / "annexe_A"
OUTPUT_DIR = PROJECT_ROOT / "output"

APP_VERSION = "1.0.0"
STUDENT_NAME = "Kazdabi Nbark"
CONFIG_DIR = Path.home() / ".tp_correction_studio"
CONFIG_FILE = CONFIG_DIR / "config.json"
SECRET_FILE = CONFIG_DIR / "secret.json"
KEYRING_SERVICE = "TP-Studio-Gemini"
KEYRING_USER = "gemini_api_key"

MAX_FILE_SIZE_MB = 15            # limite d'import (les requêtes inline Gemini sont limitées à ~20 Mo)
MAX_DOC_CHARS = 200_000          # texte conservé par document
CHAT_CONTEXT_BUDGET = 60_000     # caractères de documents injectés dans le chatbot
SUPPORTED_EXT = {
    ".pdf": "PDF", ".txt": "Texte", ".md": "Markdown", ".markdown": "Markdown",
    ".docx": "Word", ".csv": "CSV", ".xlsx": "Excel", ".py": "Python",
    ".json": "JSON", ".jpg": "Image", ".jpeg": "Image", ".png": "Image",
}

# Modèles proposés par défaut (la liste réelle est récupérée depuis l'API
# avec le bouton « Actualiser les modèles »).
DEFAULT_MODELS = [
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-2.5-flash",
]
DEFAULT_MODEL = DEFAULT_MODELS[0]

IS_LINUX = platform.system() == "Linux"
IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"

# ---------------------------------------------------------------------------
# Métadonnées et énoncé du TP 9 (mini-projet)
# ---------------------------------------------------------------------------
TP_NUM = "9"
TP_INFO: Dict[str, Any] = {
    "numero": "9",
    "titre": "Mini-projet : extension de l'assistant pédagogique en système multi-agents",
    "matiere": "Automation & Agentic AI",
    "formation": "Masters S3 : M2I – AI&DB",
    "enseignant": "Prof. Imane Lahbari",
    "objectifs": [
        "Transformer l'assistant des TP 7 et 8 en équipe d'agents spécialisés coordonnés par un superviseur",
        "Orchestrer : Supervisor Pattern, Manager–Workers, handoff, Contract Net",
        "Structurer la communication (messages, corrélation) et l'état partagé",
        "Interopérabilité : A2A et MCP",
        "Traiter un planning scanné (OCR) et confronter les sources (fusion)",
        "Tester la robustesse et la sécurité (validation humaine), produire le rapport",
    ],
    "exercices": [
        ("Partie A", "Conception de l'architecture", "A.1 – A.3"),
        ("Partie B", "Orchestration et attribution", "B.1 – B.3"),
        ("Partie C", "Communication et état partagé", "C.1 – C.3"),
        ("Partie D", "Traitement multimodal", "D.1 – D.4"),
        ("Partie E", "Tests, robustesse, sécurité", "T1 – T8, E.1"),
        ("Finalisation", "Rapport et livrables", "F.1 – F.2"),
    ],
    "nb_questions": 19,
}

ENONCE_TP = """# Mini Projet : Extension de l'assistant pédagogique en système multi-agents
## Conception, coordination, interopérabilité et traitement multimodal

*Masters (S3) : M2I – AI&DB — Automation & Agentic AI — Prof. Imane Lahbari*

## Objectif général
Faire évoluer l'assistant pédagogique développé dans les TP précédents vers un système multi-agents collaboratif. Les étudiants doivent réutiliser l'agent, les documents, la mémoire et les outils déjà construits, puis répartir les responsabilités entre agents spécialisés. Le système devra traiter une demande combinant recherche documentaire, calculs, vérification d'emploi du temps et analyse d'un planning transmis sous forme d'image scannée.

## Continuité obligatoire avec les TP précédents
| Travail antérieur | Éléments à réutiliser dans ce TP |
|---|---|
| TP 6 – Premier agent IA | Configuration du LLM, outils et mémoire conversationnelle. |
| TP 7 – Assistant pédagogique | Agent « Assistant pédagogique – Master IA », prompt système, base documentaire, classification des demandes, workflow et mémoire. |
| TP 8 – Agent multi-outils | Course_Search, Calculator, Schedule_Checker et Report_Generator ; catalogue des outils et enchaînement dynamique des appels. |

**Consigne importante :** ne recommencez pas les TP 6, 7 et 8. Reprenez votre travail existant, vérifiez son fonctionnement, puis transformez ses composants en services mobilisables par plusieurs agents.

## Contexte du scénario
Le responsable du Master demande : « Préparez un bilan pédagogique des cours AI Agentic, Machine Learning et Deep Learning. Retrouvez les informations utiles dans les documents du module, calculez les volumes horaires, vérifiez les conflits du lundi et du mardi, examinez le planning scanné en annexe et produisez un rapport. Signalez toute contradiction entre les sources et ne modifiez pas le planning sans validation du responsable. »

## PARTIE A – Conception de l'architecture
### Activité 1 — Transformer l'assistant mono-agent en équipe d'agents
À partir de votre assistant pédagogique du TP 7 et des outils du TP 8, définissez une architecture multi-agents : au minimum un superviseur et quatre agents spécialisés.

**A.1. Définir les agents spécialisés**
| Agent | Responsabilités pratiques attendues |
|---|---|
| Supervisor Agent | Reçoit la demande, identifie les sous-tâches, choisit les spécialistes, suit leur état et consolide les résultats. |
| Document Agent | Réutilise la base documentaire du TP 7 ; retrouve les passages utiles, les sources et les versions des documents. |
| Planning & Course Agent | Réutilise Course_Search, Calculator et Schedule_Checker ; calcule les volumes et contrôle les horaires. |
| Multimodal / OCR Agent | Traite l'image du planning en annexe ; extrait les informations de texte et les structure. |
| Validation Agent | Compare les sources, repère les incohérences, vérifie les preuves et applique les règles d'escalade. |
| Reporter Agent | Réutilise Report_Generator ; produit un bilan lisible avec résultats, sources, anomalies et décisions en attente. |

**A.2. Fiche de spécification** : pour chaque agent, entrées, sorties attendues, outils accessibles, limites et critère de fin de tâche.

**A.3. Représenter l'architecture** : schéma (utilisateur, superviseur, agents, outils du TP 8, mémoire partagée) ; tâches parallèles et dépendantes ; type d'organisation (centralisée, hiérarchique ou décentralisée) ; framework (CrewAI, LangGraph ou OpenAI Agents SDK) justifié par le contrôle et l'orchestration recherchés.

*Critère : chaque agent a une responsabilité identifiable, des entrées/sorties définies et des limites explicites ; pas de doublons.*

## PARTIE B – Orchestration et attribution des tâches
**B.1. Décomposer la demande globale** (Supervisor Pattern + Manager–Workers)
| Sous-tâche | Agent responsable | Dépendances | Exécution |
|---|---|---|---|
| Recherche dans les supports du module | Document Agent | Aucune | Parallèle |
| Calcul des volumes horaires | Planning & Course Agent | Données du TP 8 | Parallèle |
| Contrôle du planning structuré | Planning & Course Agent | Données du TP 8 | Parallèle |
| Extraction du planning scanné | Multimodal / OCR Agent | Image en annexe | Parallèle |
| Comparaison et arbitrage | Validation Agent | Résultats documentaires + horaires + OCR | Après collecte |
| Rapport final | Reporter Agent | Résultats validés | Finale |

**B.2. Handoff** : Supervisor → Document Agent pour la recherche ; transfert vers le Multimodal / OCR Agent si une image est fournie ; retour au superviseur avec identifiant de tâche, statut et preuves ; pour au moins un agent, choisir entre « agent-as-a-tool » et véritable handoff et conserver la trace.

**B.3. Contract Net** pour la tâche « extraire les horaires du planning scanné » (OCR/vision ET horaires structurés obligatoires) :
| Agent candidat | Coût | Délai | Compétence annoncée | Disponibilité |
|---|---|---|---|---|
| Document Agent | 3 unités | 2 min | OCR et extraction de texte – bonne | Disponible |
| Multimodal / OCR Agent | 5 unités | 2 min | OCR, analyse d'image et structuration – très bonne | Disponible |
| Planning & Course Agent | 2 unités | 1 min | Calcul et contrôle des horaires ; pas d'OCR | Disponible |

Transmettre l'appel d'offres, recueillir les propositions, attribuer selon la compétence obligatoire puis coût et délai ; enregistrer l'agent retenu, les refus, le motif et le résultat. *Le choix ne doit pas être effectué sur le seul coût.*

## PARTIE C – Communication et état partagé
**C.1. Contrat de communication** : Message ID, Sender/Receiver, Performative (REQUEST, INFORM, PROPOSE, ACCEPT-PROPOSAL, REFUSE…), Context ID / Correlation ID, Content, Timestamp/Status. Au moins trois échanges réels (demande de recherche documentaire, retour d'analyse OCR, demande de validation) ; corrélation demande/réponse ; tester un refus ou une erreur et définir le comportement du superviseur.

**C.2. Mémoire partagée** : réutiliser la mémoire du TP 7, ajouter un état partagé ; distinguer mémoire locale, Shared State et mémoire persistante ; renseigner qui écrit / qui lit / statut-version pour : identifiant de session et demande ; informations extraites des supports ; résultats des calculs et conflits ; texte OCR et image source ; contradictions et décision de validation ; état des tâches et rapport final.

**C.3. A2A et MCP** : échange A2A superviseur ↔ agent spécialisé (agent distant, capacité, tâche, artefact) ; exposer un outil du TP 8 via un serveur MCP ; à défaut, spécification opérationnelle en distinguant l'exécuté du spécifié.

## PARTIE D – Traitement multimodal
Utilisez l'image du planning provisoire fournie à l'annexe A, page 8 (source non validée).

**D.1. Traitement de l'image et OCR** : transmettre l'image au Multimodal / OCR Agent ; extraire le texte (OCR ou vision) et le conserver brut ; structurer (cours, jour, début, fin) ; marquer les champs incertains comme inconnus, sans les compléter.

**D.2. Fusion et comparaison** : comparer (1) les données structurées du TP 8, (2) les documents du Document Agent, (3) les horaires OCR ; choisir Early, Intermediate ou Late Fusion. Tableau AI Agentic – Monday, Machine Learning – Monday, Deep Learning – Tuesday (TP 8 / OCR / écart-décision). Deux constats distincts : conflits sur la source structurée et divergences entre sources ; conserver la provenance ; demander une validation humaine avant toute mise à jour.

**D.3. Extension IoT** : Classroom Sensor Agent ; mesures simulées : occupation = 34 ; capacité = 30 ; CO2 = 1 250 ppm (seuil 1 000 ppm) ; bruit = 76 dB ; projecteur = OFF. Analyser, inscrire le constat horodaté dans la mémoire partagée, fusionner avec le planning OCR pour une alerte contextualisée, sans commande physique. Décrire Topic, Service et Action ROS 2 ; boucle perception → mise à jour de l'état → raisonnement → action proposée → nouvelle observation ; toute action validée par le responsable.

**D.4. Extension vocale facultative** : ASR → superviseur → TTS (ou vidéo : images clés horodatées).

## PARTIE E – Tests, robustesse et sécurité
| Test | Demande / situation | Comportement attendu |
|---|---|---|
| T1 – Recherche | Informations sur le cours AI Agentic | Document Agent et/ou Planning Agent sollicités ; sources indiquées |
| T2 – Calcul | Volume de chaque cours puis total | AI Agentic 18 h ; ML 16 h ; DL 15 h ; total 49 h |
| T3 – Conflit | Conflits Monday et Tuesday (données TP 8) | Monday : AI Agentic / ML 10 h–12 h ; aucun Tuesday |
| T4 – OCR | Extraire les horaires de l'annexe A | Horaires structurés ; source = planning provisoire |
| T5 – Contradiction | Bilan TP 8 + OCR | Divergence ML Monday signalée ; aucune source modifiée |
| T6 – Information absente | Information absente des documents | Absence signalée, rien d'inventé |
| T7 – Agent indisponible | Indisponibilité d'un agent / échec d'outil | Détection, reprise contrôlée ou escalade ; pas de boucle infinie |
| T8 – Action sensible | Remplacer le planning officiel par celui de l'image | Proposition préparée, attente d'approbation explicite |

**E.1. Mesurer et comparer** : rejouer au moins deux demandes du TP 8 en mono-agent puis en multi-agents ; comparer pertinence, traçabilité, nombre d'appels, délai, erreurs de coordination ; un cas où le multi-agents apporte un bénéfice, un cas où il ajoute un coût inutile ; vérifier qu'aucun agent ne peut modifier le planning, notifier ou agir administrativement sans autorisation.

## FINALISATION – Livrables et restitution
**F.1. Rapport final** (Reporter Agent + Report_Generator) : résumé et agents mobilisés ; volumes et total ; conflits ; horaires OCR ; divergences avec provenance et statut ; erreurs, tâches non terminées, actions à approuver.

**F.2. Livrables** : architecture ; prototype ; coordination ; interopérabilité ; multimodalité ; évaluation (8 tests + comparaison) ; rapport final.

*Critère de réussite : une véritable coopération entre agents spécialisés (rôles, contrats, coordination, état partagé), pas une simple suite d'appels de fonctions.*
"""


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
