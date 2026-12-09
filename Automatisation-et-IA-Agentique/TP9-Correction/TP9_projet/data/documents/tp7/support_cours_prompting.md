[DOCUMENT DE DÉMONSTRATION — contenu fictif créé pour tester l'agent ; à remplacer par le document officiel du module]
# Support de cours — Ingénierie des prompts et gestion du contexte
Version : 1.0 — Date : 2026-09-20 — Statut : valide

## Prompt système
Le prompt système définit durablement le comportement de l'agent : rôle, public cible,
tâches autorisées, limites, ton, langue et format de réponse. Il est envoyé avant chaque échange.

## Zero-Shot
Le Zero-Shot consiste à demander une tâche au modèle sans fournir d'exemple.
Il est rapide à mettre en place mais moins stable sur les cas limites.

## Few-Shot
Le Few-Shot ajoute au prompt quelques exemples entrée → sortie attendue.
Les exemples doivent couvrir chaque catégorie et inclure des cas difficiles.

## Chain-of-Thought
Le Chain-of-Thought demande au modèle de raisonner par étapes avant de conclure.
Il améliore les tâches de raisonnement mais allonge les réponses.

## Prompt Chaining
Le Prompt Chaining découpe une tâche en prompts successifs : la sortie d'une étape devient
l'entrée de la suivante (analyse, recherche, vérification, rédaction). Chaque étape est testable.

## RAG (Retrieval-Augmented Generation)
Le RAG récupère des passages pertinents dans une base documentaire puis les fournit au modèle
comme contexte. Il réduit les hallucinations à condition de citer les sources et de signaler
l'absence d'information.

## Gestion du contexte et mémoire
La fenêtre de contexte est limitée : il faut sélectionner les passages utiles, résumer
l'historique et ne pas conserver d'informations personnelles inutiles. Un résumé de session
permet de reprendre une tâche dans une nouvelle conversation.
