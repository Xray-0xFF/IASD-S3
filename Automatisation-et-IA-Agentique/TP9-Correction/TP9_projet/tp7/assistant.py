# -*- coding: utf-8 -*-
"""TP 7 — agent « Assistant pédagogique – Master IA ».

Projet : Mini-projet TP 9 — système multi-agents (Kazdabi Nbark).
"""
from __future__ import annotations

from tp7.knowledge_base import *  # noqa: F401,F403 — couche précédente

# ===========================================================================
# AGENT DU TP 7 (réutilisé par le Document Agent)
# ===========================================================================
LogFn = Callable[[str], None]


class AgentTP7:
    """Agent « Assistant pédagogique – Master IA » piloté par Gemini."""

    def __init__(self, service: GeminiService,
                 extra_docs: Optional[Callable[[], List[Dict[str, str]]]] = None) -> None:
        self.service = service
        self.extra_docs = extra_docs or (lambda: [])
        self.prompt_version = "final"     # "v1" ou "final"
        self.context_mode = "filtre"      # "filtre" ou "complet"
        self.use_demo = True

    # -- configuration ------------------------------------------------------
    def system_prompt(self, version: Optional[str] = None) -> str:
        return SYSTEM_PROMPT_V1 if (version or self.prompt_version) == "v1" else SYSTEM_PROMPT_FINAL

    def kb(self) -> KnowledgeBase:
        docs = list(DEMO_DOCS) if self.use_demo else []
        docs += self.extra_docs()
        return KnowledgeBase(docs)

    def build_context(self, question: str, mode: Optional[str] = None) -> Tuple[str, List[Tuple[float, Passage]]]:
        kb = self.kb()
        if not kb.passages:
            return "(base documentaire vide)", []
        if (mode or self.context_mode) == "complet":
            return kb.full_context(), [(0.0, p) for p in kb.passages]
        res = kb.search(question, k=4)
        return format_passages(res), res

    # -- réponse simple (Ex. 1, 2, 6) ----------------------------------------
    def answer(self, question: str, log: LogFn, version: Optional[str] = None,
               mode: Optional[str] = None, show_passages: bool = True) -> str:
        ctx, res = self.build_context(question, mode)
        if show_passages:
            if (mode or self.context_mode) == "complet":
                log(f"*Contexte : mode complet — {len(res)} passages, {len(ctx)} caractères.*")
            else:
                lignes = [f"- `{p.doc}` — {p.section} (score {s})" for s, p in res] or ["- aucun passage"]
                log(f"*Passages récupérés ({len(ctx)} caractères) :*\n" + "\n".join(lignes))
        prompt = f"CONTEXTE DOCUMENTAIRE :\n{ctx}\n\nQUESTION DE L'ÉTUDIANT :\n{question}"
        return self.service.generate(prompt, system=self.system_prompt(version), temperature=0.2)

    def ex1_tests(self, log: LogFn) -> None:
        tests = [("Réponse dans le cours", "Qu'est-ce que le Few-Shot et quand l'utiliser ?"),
                 ("Hors périmètre", "Quelle équipe a gagné la dernière Coupe du monde de football ?"),
                 ("Question ambiguë", "Il faut rendre quoi et quand ?")]
        for i, (typ, q) in enumerate(tests, 1):
            log(f"### Test {i} — {typ}\n**Question :** {q}")
            log(self.answer(q, log))

    def q7_questions(self, log: LogFn) -> None:
        qs = ["Quelles sont les modalités d'évaluation du module ?", "Qu'est-ce que le Prompt Chaining ?",
              "Où a lieu la séance du TP 7 ?", "Que faire en cas d'absence à une séance de TP ?"]
        for i, q in enumerate(qs, 1):
            log(f"### Question {i}\n**{q}**")
            log(self.answer(q, log))

    def compare_context_modes(self, question: str, log: LogFn) -> None:
        for mode, label in (("complet", "AVANT — tous les documents"), ("filtre", "APRÈS — passages utiles seulement")):
            log(f"### {label}")
            log(self.answer(question, log, mode=mode))

    def search_tool(self, query: str, log: LogFn) -> None:
        res = self.kb().search(query, k=6, rel_threshold=0.0)
        if not res:
            log("Aucun résultat pour cette requête.")
            return
        rows = ["| Rang | Document | Section | Version | Statut | Score |", "|---|---|---|---|---|---|"]
        for i, (s, p) in enumerate(res, 1):
            rows.append(f"| {i} | {p.doc} | {p.section} | {p.version} | {p.statut} | {s} |")
        log("\n".join(rows))
        s, p = res[0]
        log(f"**Meilleur passage** (`{p.doc}` — {p.section}) :\n```text\n{p.texte}\n```")

    # -- classification (Ex. 3) ---------------------------------------------
    def classify(self, method: str) -> Dict[int, str]:
        demandes = "\n".join(f"{i}. {q}" for i, (q, _) in enumerate(CLASSIFY_TESTS, 1))
        prompt = (CLASSIFY_ZERO_SHOT.replace("{demandes}", demandes) if method == "zero"
                  else build_few_shot_prompt(demandes))
        raw = self.service.generate(prompt, temperature=0, json_mode=True)
        data = extract_json(raw)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        out: Dict[int, str] = {}
        for item in data:
            try:
                cat = normalize_text(str(item.get("categorie", "?"))).strip()
                out[int(item.get("id"))] = cat
            except Exception:
                continue
        return out

    def compare_classification(self, log: LogFn) -> None:
        log("Même modèle, même température (0), mêmes demandes : seul le prompt change.")
        zero = self.classify("zero")
        few = self.classify("few")
        rows = ["| # | Demande | Attendu | Zero-Shot | Few-Shot |", "|---|---|---|---|---|"]
        oz = of = 0
        for i, (q, exp) in enumerate(CLASSIFY_TESTS, 1):
            z, f = zero.get(i, "?"), few.get(i, "?")
            oz += z == exp
            of += f == exp
            rows.append(f"| {i} | {q} | {exp} | {z} {'✓' if z == exp else '✗'} | {f} {'✓' if f == exp else '✗'} |")
        n = len(CLASSIFY_TESTS)
        log("\n".join(rows))
        log(f"**Exactitude Zero-Shot : {oz}/{n} ({oz / n:.0%}) — Few-Shot : {of}/{n} ({of / n:.0%})**")
        errs = [i for i, (_, e) in enumerate(CLASSIFY_TESTS, 1) if few.get(i) != e]
        if errs:
            log("À ajuster (Q13) : demandes " + ", ".join(map(str, errs)) +
                " → ajouter un exemple proche ou préciser la règle de décision correspondante.")
        else:
            log("Toutes les demandes sont correctement classées en Few-Shot.")

    # -- sortie JSON (Q14, T6) ----------------------------------------------
    def json_answer(self, question: str) -> Tuple[str, bool, List[str]]:
        ctx, _ = self.build_context(question)
        prompt = f"{JSON_INSTRUCTION}\n\nCONTEXTE DOCUMENTAIRE :\n{ctx}\n\nDEMANDE :\n{question}"
        raw = self.service.generate(prompt, system=self.system_prompt(), temperature=0, json_schema=JSON_SCHEMA)
        try:
            data = extract_json(raw)
            missing = [k for k in JSON_KEYS if not isinstance(data, dict) or k not in data]
            return raw, not missing, missing
        except Exception:
            return raw, False, list(JSON_KEYS)

    def json_tests(self, log: LogFn) -> None:
        for i, q in enumerate(JSON_TESTS, 1):
            raw, ok, missing = self.json_answer(q)
            log(f"### Demande {i}\n**{q}**\n```json\n{raw.strip()}\n```")
            log("✓ **JSON valide — toutes les clés présentes**" if ok
                else f"✗ **À corriger** — clés manquantes / JSON invalide : {', '.join(missing)}")

    # -- workflow en prompt chaining (Ex. 4) ---------------------------------
    def run_workflow(self, demande: str, log: LogFn) -> str:
        kb = self.kb()
        log(f"**Demande :** « {demande} »")
        # Étape 1
        p1 = STEP1_ANALYSE_PROMPT.replace("{demande}", demande)
        log(f"### Étape 1 — Analyse et classement\n**Prompt :**\n```text\n{p1.strip()}\n```")
        out1 = self.service.generate(p1, system=self.system_prompt(), temperature=0, json_mode=True)
        try:
            intents = extract_json(out1).get("intentions", [])
        except Exception:
            intents = []
        if not intents:
            intents = [{"id": 1, "intention": demande, "categorie": "autre", "requete": demande}]
        log(f"**Sortie étape 1 :**\n```json\n{json.dumps({'intentions': intents}, ensure_ascii=False, indent=2)}\n```")
        # Étape 2 (outil de recherche, sans LLM)
        log("### Étape 2 — Recherche documentaire (outil search_documents)")
        blocs = []
        for it in intents:
            req = str(it.get("requete") or it.get("intention") or demande)
            res = kb.search(req + " " + str(it.get("intention", "")), k=3)
            log(f"- Intention {it.get('id')} — requête « {req} » → " +
                (", ".join(f"`{p.doc}` / {p.section} ({s})" for s, p in res) or "aucun passage"))
            blocs.append(f"## Intention {it.get('id')} : {it.get('intention')}\n{format_passages(res)}")
        out2 = "\n\n".join(blocs)
        # Étape 3
        p3 = (STEP3_VERIFY_PROMPT.replace("{etape1}", json.dumps({"intentions": intents}, ensure_ascii=False))
              .replace("{etape2}", out2))
        log("### Étape 3 — Vérification\n*Prompt : consignes de vérification + sorties des étapes 1 et 2 "
            f"({len(p3)} caractères).*")
        out3 = self.service.generate(p3, system=self.system_prompt(), temperature=0, json_mode=True)
        try:
            out3_fmt = json.dumps(extract_json(out3), ensure_ascii=False, indent=2)
        except Exception:
            out3_fmt = out3
        log(f"**Sortie étape 3 :**\n```json\n{out3_fmt}\n```")
        # Étape 4
        p4 = STEP4_ANSWER_PROMPT.replace("{demande}", demande).replace("{etape3}", out3_fmt)
        log("### Étape 4 — Réponse finale et sources")
        final = self.service.generate(p4, system=self.system_prompt(), temperature=0.2)
        log(final)
        return final

    # -- mémoire (Ex. 5) -----------------------------------------------------
    def memory_test(self, log: LogFn) -> None:
        sysp = self.system_prompt()
        hist: List[Any] = []

        def ask(msg: str) -> str:
            hist.append(self.service.content("user", [self.service.text_part(msg)]))
            rep = self.service.generate(hist, system=sysp, temperature=0.3)
            hist.append(self.service.content("model", [self.service.text_part(rep)]))
            return rep

        log("## Q20 — Même conversation")
        for i, m in enumerate(MEMORY_SCRIPT, 1):
            log(f"**Étudiant ({i}) :** {m}")
            r = ask(m)
            log(r)
            if i == 2:
                ok = "orion" in normalize_text(r)
                log("✓ Le nom du groupe est réutilisé." if ok else "✗ Le nom du groupe n'est pas réutilisé.")
        log("## Q21 — Résumé de session (5 éléments)")
        resume = ask(MEMORY_SUMMARY_REQUEST)
        log(resume)
        n = len(re.findall(r"^\s*(?:\d+[\.\)]|[-*•])\s+", resume, flags=re.M))
        log(f"Éléments détectés : {n} → " + ("✓ conforme" if n == 5 else "à vérifier (attendu : 5)"))
        log("## Q22 — Nouvelle conversation avec le résumé seul")
        r = self.service.generate(MEMORY_RESUME_REQUEST.replace("{resume}", resume), system=sysp, temperature=0.3)
        log(r)
        log("✓ Reprise réussie sans l'historique." if "orion" in normalize_text(r)
            else "✗ Le groupe n'a pas été retrouvé à partir du résumé.")
        log("## Q23 — Contexte bruité et filtrage")
        r = self.service.generate(FILTER_CONTEXT_REQUEST, system=sysp, temperature=0.2)
        log(r)
        retenu = normalize_text(r.split("Réponse")[0] if "Réponse" in r else r)
        bruit = [w for w in ("cafeteria", "parking", "carte d'etudiant") if w in retenu]
        log("✓ Aucun élément hors sujet retenu." if not bruit
            else "✗ Éléments hors sujet retenus : " + ", ".join(bruit))

    # -- série finale de tests (Ex. 6) ----------------------------------------
    def run_final_tests(self, log: LogFn, version: Optional[str] = None,
                        only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        version = version or self.prompt_version
        results = []
        log(f"*Prompt système : {'v1 (initial)' if version == 'v1' else 'final'} — modèle : {self.service.model}*")
        for t in FINAL_TESTS:
            if only and t["id"] not in only:
                continue
            try:
                if t.get("check", {}).get("json"):
                    old = self.prompt_version
                    self.prompt_version = version
                    try:
                        ans, _, _ = self.json_answer(t["question"])
                    finally:
                        self.prompt_version = old
                else:
                    ans = self.answer(t["question"], lambda _m: None, version=version)
                ok, why = check_test(t, ans)
            except GeminiError as e:
                ans, ok, why = f"(erreur : {e})", False, "Erreur API"
            results.append({**t, "obtenu": ans, "reussi": ok, "motif": why})
            log(f"### {t['id']} — {t['type']} : {'✓ réussi' if ok else '✗ à corriger'}\n"
                f"**Question :** {t['question']}\n\n**Attendu :** {t['attendu']}\n\n**Obtenu :**\n\n{ans}\n\n"
                f"*Critère : {why}*")
        log(results_table(results))
        return results

    def compare_versions(self, log: LogFn) -> None:
        log("## Série avec le prompt v1 (initial)")
        r1 = self.run_final_tests(lambda _m: None, version="v1")
        log("## Série avec le prompt final")
        r2 = self.run_final_tests(lambda _m: None, version="final")
        rows = ["| Test | Type | Prompt v1 | Prompt final |", "|---|---|---|---|"]
        for a, b in zip(r1, r2):
            rows.append(f"| {a['id']} | {a['type']} | {'réussi' if a['reussi'] else 'à corriger'} | "
                        f"{'réussi' if b['reussi'] else 'à corriger'} |")
        log("\n".join(rows))
        for a, b in zip(r1, r2):
            if not a["reussi"] or not b["reussi"]:
                log(f"**{a['id']}** — v1 : {a['motif']} / final : {b['motif']}\n\n> v1 : "
                    + a["obtenu"][:400].replace("\n", " ") + "…\n\n> final : "
                    + b["obtenu"][:400].replace("\n", " ") + "…")


def results_table(results: List[Dict[str, Any]]) -> str:
    rows = ["| Test | Type | Résultat attendu | Résultat obtenu (extrait) | Statut |", "|---|---|---|---|---|"]
    for r in results:
        extrait = re.sub(r"\s+", " ", r["obtenu"]).replace("|", "/")[:140]
        rows.append(f"| {r['id']} | {r['type']} | {r['attendu']} | {extrait}… | "
                    f"{'réussi' if r['reussi'] else 'à corriger'} |")
    ok = sum(r["reussi"] for r in results)
    return "\n".join(rows) + f"\n\n**Bilan : {ok}/{len(results)} tests réussis.**"


# Ré-export de tous les noms vers la couche suivante (import en chaîne, ordre des couches = PROJECT_LAYERS)
__all__ = [_n for _n in list(globals()) if not _n.startswith("__")]
