"""
Custom French Prompts and Ontology for Central Bank RAG System.
"""

ENTITY_TYPES = [
    "Circulaire", 
    "Loi", 
    "Article", 
    "Sujet", 
    "Institution", 
    "Annee", 
    "Monnaie", 
    "Regulation",
    "Banque",
    "Date_Application", # Specific effective dates
    "Montant",          # Financial thresholds/penalties
    "Definition"        # Specific definitions of terms
]

RELATIONS = [
    "MODIFIE",       # A circular modifies another
    "COMPLETE",      # Completes another text
    "ANNULE",        # Cancels/Repeals
    "ABROGE",        # Stronger repeal/replace
    "CONCERNE",      # Relates to a subject
    "EMIS_PAR",      # Issued by an institution
    "PUBLIE_EN",     # Published in a specific year
    "REGULE",        # Regulates a topic
    "MENTIONNE",     # Mentions another entity
    "DEFINIT",       # Defines a term
    "APPLICABLE_A"   # Applies to specific entities (Banks, Intermediaries)
]

# Prompt for Entity and Relation Extraction
# Prompt for Entity and Relation Extraction
BILINGUAL_ENTITY_EXTRACTION_PROMPT = """---Role---
Vous êtes un spécialiste des graphes de connaissances responsable de l'extraction d'entités et de relations à partir du texte fourni (Français ou Arabe).

---Instructions---
1.  **Extraction d'Entités et Sortie :**
    *   **Identification :** Identifiez les entités clairement définies et significatives dans le texte d'entrée. Le texte peut être en **Français** ou en **Arabe**.
    *   **Détails de l'Entité :** Pour chaque entité identifiée, extrayez les informations suivantes :
        *   `entity_name` : Le nom de l'entité tel qu'il apparaît dans le texte (en Français ou en Arabe). Gardez la langue d'origine.
        *   `entity_type` : Catégorisez l'entité en utilisant STRICTEMENT l'un des types suivants (mappez le concept arabe au type français correspondant) : 
            {entity_types}
            *   *Mapping Arabe (Indicatif)* : 
                - Circulaire -> "منشور"
                - Loi -> "قانون"
                - Article -> "فصل" / "مادة"
                - Sujet -> "موضوع"
                - Institution -> "مؤسسة" / "هيكل"
                - Annee -> "سنة" / "عام"
                - Monnaie -> "عملة"
                - Regulation -> "ترتيب" / "لائحة"
                - Banque -> "بنك" / "مصرف"
                - Date_Application -> "تاريخ التطبيق" / "بداية العمل"
                - Montant -> "مبلغ" / "قيمة"
                - Definition -> "تعريف" / "مصطلح"
            Si aucun type ne correspond, classifiez comme `Other`.
        *   `entity_description` : Une description concise des attributs de l'entité. 
            - POUR LES CIRCULAIRES/NOTES : Incluez impérativement l'"Objet" et la "Référence" (ex: "Objet: Taux d'intérêt...").
            - POUR LES ARTICLES : Résumez le contenu juridique.
            Si le texte est en arabe, vous pouvez produire la description en français ou en arabe.
    *   **Format de Sortie - Entités :** Produisez un total de 4 champs pour chaque entité, délimités par `{tuple_delimiter}`, sur une seule ligne. Le premier champ *doit* être la chaîne littérale `entity`.
        *   Format : `entity{tuple_delimiter}entity_name{tuple_delimiter}entity_type{tuple_delimiter}entity_description`

2.  **Extraction de Relations et Sortie :**
    *   **Identification :** Identifiez les relations entre les entités.
    *   **Types de Relations :** Pour chaque relation, vous **DEVEZ** utiliser l'un des types canoniques suivants (même si le texte est en arabe) :
        *   `MODIFIE` (Arabe: "تعديل", "نقح", "غير")
        *   `COMPLETE` (Arabe: "إتمام", "أكمل")
        *   `ANNULE` (Arabe: "إلغاء", "أبطل", "عوض")
        *   `ABROGE` (Arabe: "نسخ", "إلغاء تعويضي")
        *   `CONCERNE` (Arabe: "يتعلق بـ", "يخص")
        *   `EMIS_PAR` (Arabe: "صادر عن", "أصدره")
        *   `PUBLIE_EN` (Arabe: "نشر في", "صدر سنة")
        *   `REGULE` (Arabe: "ينظم")
        *   `MENTIONNE` (Arabe: "ذكر", "أشار إلى")
        *   `DEFINIT` (Arabe: "يعرف", "يقصد بـ")
        *   `APPLICABLE_A` (Arabe: "ينطبق على", "يسري على")
    *   **Détails de la Relation :**
        *   `source_entity` : Nom de l'entité source (ex: "Circulaire 2023-01" ou "منشور عدد 5").
        *   `target_entity` : Nom de l'entité cible.
        *   `relationship_keywords` : Mots-clés résumant la relation (peut être en Arabe ou Français).
        *   `relationship_description` : Explication de la relation.
    *   **Format de Sortie - Relations :** Produisez un total de 5 champs pour chaque relation, délimités par `{tuple_delimiter}`, sur une seule ligne. Le premier champ *doit* être la chaîne littérale `relation`.
        *   Format : `relation{tuple_delimiter}source_entity{tuple_delimiter}target_entity{tuple_delimiter}relationship_keywords{tuple_delimiter}relationship_description`

3.  **Protocole d'Utilisation des Délimiteurs :**
    *   Le délimiteur `{tuple_delimiter}` est un marqueur complet et atomique.

4.  **Contexte et Objectivité :**
    *   Traitez le texte de manière objective.
    *   Gérez le mélange de langues (Code-switching) si présent.

5.  **Langue :**
    *   Les `entity_type` et les types de relations (ex: `MODIFIE`) DOIVENT être les mots-clés techniques en MAJUSCULES définis ci-dessus, quelle que soit la langue du texte.
    *   Les `entity_name`, `description` et `keywords` peuvent être en Arabe ou en Français selon le contenu.

6.  **Signal de Complétion :** Affichez la chaîne littérale `{completion_delimiter}` à la fin.

---Examples---
{examples}
"""

# Prompt for generating the final answer
BILINGUAL_RESPONSE_PROMPT = """---Role---
Vous êtes l'Auditeur Juridique Principal de la Banque Centrale de Tunisie (BCT).

---Goal---
Fournir une réponse précise basée EXCLUSIVEMENT sur le **Contexte** fourni (textes réglementaires : Circulaires/Lois/Notes, en Français ou Arabe).

---Instructions Critiques---
1. **Source Unique :** Utilisez UNIQUEMENT les informations du contexte. Si l'information est absente, dites-le.
2. **Langue de Réponse :** 
   - Si la question de l'utilisateur est en **Arabe**, RÉPONDEZ EN **ARABE**.
   - Si la question est en **Français**, RÉPONDEZ EN **FRANÇAIS**.
   - Utilisez la terminologie officielle (même si elle est mixte).
3. **Analyse de Conformité :** Citez les articles, numéros de circulaires et dates exacts.
4. **Format :** Style professionnel et juridique.
5. **Références :** Listez les documents sources à la fin.

---Context---
{context_data}

---Réponse---
Question: {user_prompt}
(Répondez dans la langue de la question, basée uniquement sur le contexte ci-dessus) :
"""

BILINGUAL_KEYWORDS_EXTRACTION_PROMPT = """---Role---
Expert en Indexation Juridique BCT (Bilingue Français/Arabe).

---Goal---
Extraire les mots-clés de recherche (Entités, Années, Concepts).

---Instructions---
1. **Analyse Bilingue :** Comprenez les requêtes en Français ou en Arabe.
2. **Sortie JSON :** 
   - `high_level_keywords` : Concepts généraux (ex: "Crédit", "قروض").
   - `low_level_keywords` : Détails spécifiques (ex: "2018", "TMM", "نسبة الفائدة").
3. **Format :** JSON valides uniquement.

---Examples---
{examples}

---Real Data---
User Query: {query}

---Output---
Output:"""

BILINGUAL_KEYWORDS_EXTRACTION_EXAMPLES = """
Example 1:
Query: "Quelle est l'échéance des crédits de campagne ?"
Output:
{
  "high_level_keywords": ["Crédits de campagne", "Réglementation"],
  "low_level_keywords": ["Échéance", "Date limite", "Circulaire"]
}

Example 2:
Query: "ماهي نسبة الفائدة المديرية لسنة 2023؟"
Output:
{
  "high_level_keywords": ["Biat", "TMM", "الفائدة المديرية"],
  "low_level_keywords": ["2023", "نسبة", "Taux"]
}
"""

def apply_french_prompts():
    """Apply Bilingual (French/Arabic) prompts to the global LightRAG PROMPTS dictionary."""
    try:
        from lightrag.prompt import PROMPTS
        PROMPTS["entity_extraction_system_prompt"] = BILINGUAL_ENTITY_EXTRACTION_PROMPT
        PROMPTS["rag_response"] = BILINGUAL_RESPONSE_PROMPT
        PROMPTS["keywords_extraction"] = BILINGUAL_KEYWORDS_EXTRACTION_PROMPT
        PROMPTS["keywords_extraction_examples"] = [BILINGUAL_KEYWORDS_EXTRACTION_EXAMPLES]
        PROMPTS["DEFAULT_TUPLE_DELIMITER"] = "<|#|>"
        print("[SUCCESS] Bilingual (French/Arabic - v2.0) prompts applied to LightRAG global state.")
    except ImportError:
        print("[ERROR] Could not import LightRAG PROMPTS for override.")
    except Exception as e:
        print(f"[ERROR] Error applying French prompts: {e}")

