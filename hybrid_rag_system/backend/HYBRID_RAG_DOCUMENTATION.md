# Hybrid Graph-Vector RAG Architecture Documentation

## 1. Executive Summary
This documentation describes a state-of-the-art **Hybrid RAG (Retrieval-Augmented Generation)** system designed for processing complex regulatory and legal documents. The architecture combines the structural precision of **Knowledge Graphs (Neo4j)** with the semantic flexibility of **Vector Databases (Milvus)**, orchestrated by a high-performance **Qwen-Native** inference stack.

---

## 2. Understanding Graph RAG: The Evolution of Retrieval

To understand this system, one must understand the shift from standard retrieval to Graph-based intelligence.

### **2.1 What is Vector RAG? (The Semantic "Cloud")**
Standard RAG (Vector RAG) treats text as a "cloud" of points in a high-dimensional space.
*   **Mechanism**: It finds text chunks that "sound" like the question.
*   **Strength**: Excellent at finding related concepts even if keywords don't match.
*   **Weakness**: It is **relationship-blind**. It doesn't know that "Page 5" is an amendment to "Page 2." It sees them as independent snippets. This leads to information fragmentation.

### **2.2 What is Graph RAG? (The Knowledge "Map")**
Graph RAG moves beyond isolated points to a connected "Map" of knowledge.
*   **Mechanism**: It extracts **Entities** (People, Laws, Dates) and **Relationships** (Modifies, Emitted-By, Defines) from the text. These are stored as nodes and edges in a Knowledge Graph (Neo4j).
*   **Strength**: It can perform **Reasoning**. It doesn't just find a document; it follows the tracks. If you ask "What are the rules for FX?", it follows the link from "FX" to "Circular 2024" to "Article 5."
*   **Unique Capability**: **Multi-hop Retrieval**. It can answer questions that require connecting dots across different documents that a vector search would miss because they aren't "semantically similar" but are "logically linked."

### **2.3 The Hybrid RAG Advantage (Our Approach)**
Hybrid RAG is the fusion of the "Cloud" and the "Map."

| Feature | Vector RAG | Graph RAG | **Our Hybrid RAG** |
| :--- | :--- | :--- | :--- |
| **Search Method** | Semantic Similarity | Structural Traversal | **Fused Retrieval** |
| **Logic** | Intuitive/Vague | Deterministic/Strict | **Best of Both Worlds** |
| **Context** | Local snippet only | Global relationships | **Deep + Broad Context** |
| **Accuracy** | Good for general Q&A | Good for structured data | **SOTA for Legal/Reg** |

---

## 3. Theoretical Foundations: The Power of Hybridization

### **3.1 Vector Space Theory (The Semantic Lens)**
Vector-based retrieval operates on the **Distributional Hypothesis**: "Words used in similar contexts have similar meanings." 
*   **Mechanism**: **Qwen3-Embedding** maps text fragments into a high-dimensional manifold.
*   **Optimization**: We utilize **L2 (Euclidean Distance)** for the Milvus index. Theoretically, L2 is superior for high-concurrency systems using normalized vectors, as it minimizes the variance in distance scores.

### **3.2 Graph Theory & Link Analysis (The Structural Lens)**
While vectors find *similarity*, Graphs find *centrality and connectivity*. 
*   **Local Retrieval**: Uses the Knowledge Graph as a "Relational Index" to pull immediate neighbors of an entity (e.g., retrieving all Articles of a specific Circular).
*   **Global Retrieval**: Employs **Graph Community Detection** (clustering related nodes) to summarize entire topics that are physically spread across multiple documents.
*   **Theory of Multi-Hop**: Traditional RAG is "1-hop" (Question -> Chunk). Our GraphRAG is **N-hop**, allowing the system to follow a chain: `Question` -> `Entity A` -> `Linked Entity B` -> `Chunk B`.

### **3.3 Bi-Encoders vs. Cross-Encoders (The Re-ranking Theory)**
*   **Bi-Encoders (The Hunters)**: Embedding models (Qwen3-Embedding) compute vector representations independently for speed.
*   **Cross-Encoders (The Judges)**: The **Qwen3-Reranker** takes both Query and Document chunk *simultaneously* into self-attention. It calculates **True Token-to-Token Interaction**.

---

## 4. Why Bridge Graph & Vector for Legal RAG?

This architecture solves the **"Contextual Drift"** inherent in traditional systems.

### **The Vector RAG Challenge (Semantic Blindness)**
In a legal context, if a 2018 circular is obsolete, a vector search might still rank it highly because its *textual meaning* matches the query. It has no way of knowing the relationship "OBSOLETED_BY" exists between the 2018 law and a 2024 update.

### **The Graph RAG Challenge (Precision Overload)**
Pure GraphRAG requires perfect extraction. If an entity is missed during ingestion, it "disappears" from the graph. It can be too rigid for fuzzy questions.

### **Relational-Semantic Fusion: The Solution**
1.  **Semantic Anchoring**: Vector search (Milvus) finds the "broad topic."
2.  **Structural Validation**: The Graph (Neo4j) verifies the "legal status" and connects dependencies.
3.  **Result**: An architecture that understands both the **Content** (Vector) and the **Context** (Graph).

---

## 5. Deep Architecture: Retrieval Flow

The system employs a **Recursive Retrieval Pattern**:

1.  **Query Decomposition**: **Qwen3:32b** acts as a "Reasoning Agent," splitting the query into structured JSON: `{"entities": [...], "concepts": [...], "temporal_constraints": [...]}`.
2.  **Hybrid Retrieval Phase**:
    *   **Vector Search**: Milvus returns semantically similar chunks based on `concepts`.
    *   **Graph Traversal**: Neo4j follows `MODIFIE` or `ABROGE` relations from the identified `entities`.
3.  **Neural Intersection**: Candidates from both paths are merged. Chunks that appear in both the Semantic path and the Graph neighbor-set are tripled in weight.
4.  **Neural Re-ranking**: The top candidates are passed to **Qwen3-Reranker**. This eliminates chunks that are similar in "vibe" but incorrect in "fact."
5.  **Synthesis**: The final response is generated using **Chain-of-Thought (CoT)**, citing specific metadata from the Knowledge Graph.

---

## 6. Native Bilingualism (FR/AR)
The architecture leverages **Cross-Lingual Neural Alignment**:
*   **Joint Manifold**: Qwen3-Embedding is trained on a massive corpus where "Banque" is geometrically close to "بنك".
*   **Schema Mapping**: Extraction prompts force the LLM to map Arabic entities (منشور) to canonical French roles (Circulaire) in the Graph. 
*   **The Result**: A unified Knowledge Graph where the language of the source is irrelevant to the logic of the retrieval.
