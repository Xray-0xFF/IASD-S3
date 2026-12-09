# Livrable 4 — Interopérabilité (A2A et MCP)
*Kazdabi Nbark — généré le 09/12/2026 16:53*


## Ce qui est exécuté / ce qui est seulement spécifié
| Élément | Statut |
|---|---|
| Serveur **MCP** (stdio) exposant Course_Search, Calculator, Schedule_Checker (SDK `mcp`) | **exécuté** (`--mcp-server`, testé par `--selftest` et le Labo) |
| Client MCP du Planning & Course Agent (option « Outils via MCP ») | **exécuté** |
| Serveur **A2A** local (Agent Card + JSON-RPC `message/send`) pour le Document Agent | **exécuté** en local (HTTP 127.0.0.1) — sous-ensemble du protocole, sans SDK officiel |
| A2A entre machines, authentification, streaming SSE, notifications push | **spécifié seulement** |

## A2A
- Agent distant : **Document Agent (TP 9)** ; capacité : `course_docs`, `search`.
- Agent Card publiée sur `/.well-known/agent-card.json` :
```json
{
 "name": "Document Agent (TP 9)",
 "description": "Recherche documentaire dans la base du module (TP 7).",
 "url": "http://127.0.0.1:{port}/",
 "version": "1.0",
 "protocolVersion": "0.3",
 "capabilities": {
  "streaming": false,
  "pushNotifications": false
 },
 "defaultInputModes": [
  "application/json"
 ],
 "defaultOutputModes": [
  "application/json"
 ],
 "skills": [
  {
   "id": "course_docs",
   "name": "Passages par cours",
   "description": "Retrouve les passages des documents du module pour une liste de cours."
  },
  {
   "id": "search",
   "name": "Recherche libre",
   "description": "Recherche de passages pour une question."
  }
 ]
}
```
- Tâche envoyée et artefact retourné (exécution réelle du gestionnaire A2A) :
```json
{
 "jsonrpc": "2.0",
 "id": "req-1",
 "method": "message/send",
 "params": {
  "message": {
   "role": "user",
   "messageId": "msg-a2a-1",
   "contextId": "ctx-demo",
   "parts": [
    {
     "kind": "data",
     "data": {
      "task_id": "T01",
      "task": "course_docs",
      "params": {
       "courses": [
        "AI Agentic"
       ]
      }
     }
    }
   ]
  }
 }
}
```
```json
{
 "jsonrpc": "2.0",
 "id": "req-1",
 "result": {
  "kind": "task",
  "id": "task-9d4a00b4",
  "contextId": "ctx-demo",
  "status": {
   "state": "completed",
   "timestamp": "2026-12-09T16:53:03.294",
   "message": null
  },
  "artifacts": [
   {
    "artifactId": "art-375f14ec",
    "name": "course_docs",
    "parts": [
     {
      "kind": "data",
      "data": {
       "task_id": "T01",
       "status": "terminée",
       "result": {
        "passages": {
         "AI Agentic": [
          {
           "doc": "fiches_cours_master.md",
           "section": "AI Agentic",
           "version": "1.0",
           "statut": "valide",
           "score": 12.733
          }
         ]
        },
        "schedule_from_docs": "…"
       },
       "evidence": [
        "fiches_cours_master.md — AI Agentic (v1.0)"
       ]
      }
     }
    ]
   }
  ]
 }
}
```

## MCP
- Serveur : `python main.py --mcp-server` (transport stdio), nom `tp8-tools`.
- Capacités exposées : `Course_Search(course_name: str)`, `Calculator(operation: str, a: float, b: float)`,
  `Schedule_Checker(day: str)` ; résultat : le dictionnaire `{ok, tool, result|error}` du TP 8.
- Exemple d'échange : `tools/call Course_Search {"course_name": "AI Agentic"}` →
```json
{
 "ok": true,
 "tool": "Course_Search",
 "result": {
  "name": "AI Agentic",
  "sessions": 6,
  "hours_per_session": 3,
  "level": "Master"
 }
}
```
Configuration d'un client MCP (ex. application de bureau compatible) :
```json
{"mcpServers": {"tp8-tools": {"command": "python", "args": ["main.py", "--mcp-server"]}}}
```


## Exécution A2A réelle (HTTP local) au moment de la génération
Serveur : `http://127.0.0.1:45077/`
```json
{
  "name": "Document Agent (TP 9)",
  "description": "Recherche documentaire dans la base du module (TP 7).",
  "url": "http://127.0.0.1:45077/",
  "version": "1.0",
  "protocolVersion": "0.3",
  "capabilities": {
    "streaming": false,
    "pushNotifications": false
  },
  "defaultInputModes": [
    "application/json"
  ],
  "defaultOutputModes": [
    "application/json"
  ],
  "skills": [
    {
      "id": "course_docs",
      "name": "Passages par cours",
      "description": "Retrouve les passages des documents du module pour une liste de cours."
    },
    {
      "id": "search",
      "name": "Recherche libre",
      "description": "Recherche de passages pour une question."
    }
  ]
}
```

## Exécution MCP réelle (stdio) au moment de la génération
```json
{
  "_tools": [
    {
      "name": "Course_Search",
      "description": "Recherche les informations d'un cours (séances, heures par séance, niveau) à partir de son nom."
    },
    {
      "name": "Calculator",
      "description": "Effectue une opération arithmétique entre deux nombres : addition, multiplication ou division."
    },
    {
      "name": "Schedule_Checker",
      "description": "Détecte les chevauchements horaires entre les cours d'une journée donnée de l'emploi du temps."
    }
  ],
  "AI Agentic": {
    "ok": true,
    "tool": "Course_Search",
    "result": {
      "name": "AI Agentic",
      "sessions": 6,
      "hours_per_session": 3,
      "level": "Master"
    }
  },
  "Monday": {
    "ok": true,
    "tool": "Schedule_Checker",
    "result": {
      "day": "Monday",
      "sessions": [
        {
          "course": "AI Agentic",
          "start": 9.0,
          "end": 12.0
        },
        {
          "course": "Machine Learning",
          "start": 10.0,
          "end": 12.0
        }
      ],
      "conflicts": [
        {
          "day": "Monday",
          "course_1": "AI Agentic",
          "course_2": "Machine Learning",
          "slot_1": "9h-12h",
          "slot_2": "10h-12h",
          "overlap_start": 10.0,
          "overlap_end": 12.0,
          "overlap_hours": "2"
        }
      ],
      "has_conflict": true,
      "anomalies": []
    }
  }
}
```
