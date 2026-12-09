# -*- coding: utf-8 -*-
"""Interface : classe de base des pages.

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from ui.widgets import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# APPLICATION PRINCIPALE
# ===========================================================================
_Base = ctk.CTk if GUI_AVAILABLE else object
_Frame = ctk.CTkFrame if GUI_AVAILABLE else object


class Page(_Frame):
    title = ""
    subtitle = ""

    def __init__(self, app: "App"):
        super().__init__(app.content, fg_color="transparent")
        self.app = app

    def on_show(self):
        pass


MAS_NAME = "Équipe d'agents — Assistant pédagogique (TP 9)"
MAS_MISSION = ("Un Supervisor Agent coordonne les cinq agents spécialisés de l'énoncé (Document, Planning & Course, "
               "Multimodal / OCR, Validation, Reporter) qui réutilisent la base documentaire du TP 7 et les outils "
               "du TP 8, avec état partagé, Contract Net, handoff, A2A, MCP et validation humaine.")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
