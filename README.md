# ClinicalSearch — Hybrid Reranking (Historical Implementation)

This branch preserves **Lucas Alfonsi's original hybrid retrieval implementation** from the FEUP Information Retrieval (PRI) project, developed in December 2025. It is a historical prototype, separate from the team's final Solr-native vector search implementation on [main](https://github.com/Lucasalf21/PRI-disease_search/tree/main).

The implementation originated in the coursework branch `semantic_search_lucas`, specifically commits `484f1c5` and `e9f51c0`. This portfolio branch reproduces the original tracked Milestone 3 changes without exposing the private repository history.

## Hybrid Retrieval

- **Candidate generation:** Solr eDisMax retrieves up to 100 lexical candidates.
- **Semantic scoring:** the backend embeds the query using `all-MiniLM-L6-v2` and computes dot products against L2-normalized document embeddings.
- **Score fusion:** lexical scores are min-max normalized across candidates. Semantic similarity is weighted at 0.7 and lexical score at 0.3; semantic scores below 0.2 are clamped to zero.
- **Reranking:** candidates are sorted by the fused score, then paginated before being returned to the React interface.

```text
Query → Solr eDisMax → top 100 candidates
                            ↓
       MiniLM similarity + normalized lexical score
                            ↓
                 Hybrid rerank → pagination
```

Implementation: [semantic_rerank in backend/main.py](Milestone3/backend/main.py).

## Run the historical prototype

You need Docker, Python 3, Node.js (a version compatible with Vite) and network access for the MiniLM checkpoint. Use a dedicated Solr development instance, distinct from the final application.

1. From the repository root, start Solr with the Milestone 2 directory mounted for lexical schema and corpus ingestion:

```bash
cd Milestone2
docker run --name pri_hybrid -d -p 8984:8983 -v "${PWD}:/data" solr:9 solr-precreate diseases
# Wait until Solr is ready, then apply the lexical schema and import documents.
curl -X POST -H 'Content-Type: application/json' --data-binary @schema.json http://localhost:8984/solr/diseases/schema
docker exec pri_hybrid solr post -c diseases /data/diseases_dataset.csv
```

2. In a new terminal from the repository root, start the backend:

```bash
cd Milestone3/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

3. In another terminal from the repository root:

```bash
cd Milestone3/frontend
npm ci
npm run dev
```

Open the local Vite development URL printed in the terminal. Compare the historical hybrid and lexical methods with the same query:

```bash
curl 'http://localhost:8000/search?q=heart+disease&method=semantic'
curl 'http://localhost:8000/search?q=heart+disease&method=lexical'
```

Stop the local services with Ctrl+C and `docker stop pri_hybrid`. The instructions describe the historical setup; the full application has not been independently run during publication of this snapshot.

## Scope and limitations

The embedding cache is built on demand and fetches at most 2,000 Solr documents. Candidates without cached embeddings may be skipped; the historical API reports Solr's pre-reranking total. This implementation is a proof of concept for lexical–semantic score fusion, not a claim of exhaustive corpus reranking or improved MAP. The final integrated implementation uses a different vector retrieval approach and remains on `main`.

Academic information retrieval project, not a medical diagnostic or advice system.
