# -*- coding: utf-8 -*-
"""TP 8 — agent multi-outils piloté par Gemini (function calling).

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp7.assistant import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# AGENT GEMINI : sélection des outils par le LLM (appel de fonctions natif)
# ===========================================================================
GEMINI_AGENT_SYSTEM = """Tu es un assistant pédagogique pour un responsable de formation de Master.
Tu disposes d'outils (Course_Search, Calculator, Schedule_Checker, Report_Generator). Règles :
1. Toute donnée sur un cours DOIT venir de Course_Search ; tout horaire de Schedule_Checker. N'invente rien.
2. Tout calcul DOIT être fait avec Calculator (une opération par appel), jamais de tête.
   Volume horaire d'un cours = sessions × hours_per_session ; total = somme des volumes.
3. Pour un rapport global : récupère les volumes de tous les cours, le total, les conflits de chaque jour de
   l'emploi du temps (Monday, Tuesday…), puis appelle Report_Generator avec ces résultats.
4. Réutilise les résultats déjà obtenus : ne rappelle jamais un outil avec les mêmes arguments.
5. Si un outil renvoie une erreur (cours introuvable, division par zéro…), ne la masque pas : explique-la
   à l'utilisateur et propose une alternative (suggestions, cours disponibles).
6. Si la demande ne relève d'aucun outil, dis-le simplement sans appeler d'outil.
Réponds en français, de façon concise et exacte. Pour un rapport, renvoie le rapport produit par l'outil.
Jours de l'emploi du temps : """


class GeminiToolAgent:
    """Agent multi-outils dont le raisonnement et le choix des outils sont confiés à Gemini (function calling)."""

    def __init__(self, service: GeminiService, catalog: ToolCatalog = CATALOG, max_iterations: int = 12):
        self.service = service
        self.catalog = catalog
        self.max_iterations = max_iterations

    def _config(self):
        from google.genai import types
        decls = [types.FunctionDeclaration(name=n, description=t["description"],
                                           parameters_json_schema=self.catalog.json_schema(n))
                 for n, t in self.catalog.tools.items()]
        days = sorted({normalize_day(s.get("day", "")) for s in DATA["schedule"]} - {None}, key=WEEK.index)
        return types.GenerateContentConfig(
            system_instruction=GEMINI_AGENT_SYSTEM + ", ".join(days) + ". Cours : " + ", ".join(DATA["courses"]) + ".",
            tools=[types.Tool(function_declarations=decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0)

    def run(self, request: str, log: Optional[Callable[[str], None]] = None,
            max_iterations: Optional[int] = None) -> AgentResult:
        from google.genai import types
        limit = max_iterations or self.max_iterations
        config = self._config()
        contents: List[Any] = [types.Content(role="user", parts=[types.Part.from_text(text=request)])]
        steps: List[Step] = []
        seen: Dict[str, int] = {}
        memory: Dict[str, Any] = {"observations": []}
        for it in range(1, limit + 1):
            resp = self.service.generate_raw(contents, config)
            calls = list(getattr(resp, "function_calls", None) or [])
            if not calls:
                answer = (getattr(resp, "text", None) or "").strip() or "(réponse vide)"
                steps.append(Step(it, "Gemini estime avoir assez d'informations → réponse finale."))
                return AgentResult(request, answer, analyze_request(request), steps, memory, it, "final", "Gemini")
            try:
                contents.append(resp.candidates[0].content)
            except Exception:
                contents.append(types.Content(role="model", parts=[types.Part.from_function_call(
                    name=fc.name, args=dict(fc.args or {})) for fc in calls]))
            parts = []
            for fc in calls:
                args = {k: v for k, v in dict(fc.args or {}).items()}
                key = fc.name + json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 1:
                    obs = _err(fc.name, "Appel identique déjà effectué : réutilise le résultat précédent.")
                else:
                    obs = self.catalog.call(fc.name, args)
                memory["observations"].append(obs)
                steps.append(Step(it, f"Gemini sélectionne {fc.name}", fc.name, args, obs))
                if log:
                    log(f"- itération {it} : **{fc.name}** `{json.dumps(args, ensure_ascii=False, default=str)[:120]}` → "
                        + summarize_obs(obs))
                kw = {"name": fc.name, "response": json.loads(json.dumps(obs, default=str))}
                if getattr(fc, "id", None):
                    kw["id"] = fc.id
                parts.append(types.Part.from_function_response(**kw))
            contents.append(types.Content(role="user", parts=parts))
        return AgentResult(request, f"⚠ Limite de {limit} itérations atteinte : arrêt de sécurité (Gemini continuait "
                                    "d'appeler des outils).", analyze_request(request), steps, memory, limit,
                           "max_iterations", "Gemini")


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
