# Multimodal / OCR Agent

**Responsabilité (énoncé, A.1) :** Traite l'image du planning en annexe ; extrait les informations de texte et les structure.

**Classe :** `MultimodalOCRAgent` — fichier `agents/multimodal_ocr_agent/agent.py`

## Fiche de spécification (A.2)

| Rubrique | Contenu |
|---|---|
| Entrées principales | image (PNG/JPG) ou PDF scanné du planning, nature de la source |
| Sorties / livrables | texte brut OCR, entrées structurées (cours, jour, début, fin), champs incertains, moteur utilisé |
| Outils | Gemini (vision) si clé ; sinon Tesseract si installé ; sinon transcription humaine / de référence ; sous-agent Classroom Sensor (capteurs de salle, D.3) |
| Limites | ne complète jamais une valeur illisible ; marque la source « non validée » ; ne modifie rien ; aucune commande physique |
| Critère de fin | texte brut conservé + chaque ligne structurée ou marquée incertaine |

**Tâches acceptées :** extract_schedule_from_image, analyse_sensors

**Offre Contract Net (B.3) :** coût 5 unités, délai 2 min, compétence « OCR, analyse d'image et structuration – très bonne », capacités : iot_sensors, ocr_or_vision, structured_schedule

## Sous-agent : Classroom Sensor (D.3)

L'extension IoT est réalisée comme **sous-agent du composant multimodal** (option prévue par l'énoncé) : elle n'ajoute pas d'agent à l'équipe. Fichier : `agents/multimodal_ocr_agent/classroom_sensor.py`.

| Rubrique | Contenu |
|---|---|
| Entrées | mesures simulées (occupation, capacité, CO2, bruit, projecteur), créneau observé, planning OCR |
| Sorties | constats horodatés avec source, alerte contextualisée, actions PROPOSÉES (jamais exécutées) |
| Outils | lecture des capteurs simulés ; Topic / Service / Action ROS 2 (spécifiés) |
| Limites | aucune commande physique ; toute action est soumise au responsable |
| Critère de fin | chaque mesure analysée (ou marquée « seuil non fourni ») et constat inscrit dans l'état partagé |
