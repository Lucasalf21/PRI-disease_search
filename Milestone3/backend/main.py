from __future__ import annotations

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx
import traceback
import os
from typing import Dict, List, Optional

from sentence_transformers import SentenceTransformer
import numpy as np


# ===========================
# FastAPI app & CORS
# ===========================

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===========================
# Solr configuration
# ===========================

# Replace this with the actual core URL if different
# Example: "http://localhost:8983/solr/cleveland_diseases/select"
SOLR_CORE_URL = os.getenv(
    "SOLR_CORE_URL",
    "http://localhost:8984/solr/diseases/select",
)

# ===========================
# Semantic search globals
# ===========================

# Lightweight, widely-used sentence transformer
SEMANTIC_MODEL = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# Cache of document embeddings: doc_id -> np.ndarray (L2-normalised)
DOC_EMBEDDINGS: Dict[str, np.ndarray] = {}

# Flag so we only build document embeddings once per server run
EMBEDDINGS_READY: bool = False


# ===========================
# Helpers: highlighting & snippets
# ===========================

def merge_highlighting(doc: dict, highlighting: dict) -> dict:
    """
    Merge Solr highlighting into the document.
    We focus on 'overview' and 'symptoms_and_causes' fields.
    """
    # Determine document key used by Solr highlighting map
    doc_key = doc.get("id") or doc.get("source_url") or doc.get("disease_name")
    if not doc_key:
        return doc

    hl_fields = highlighting.get(str(doc_key), {}) or {}

    # Fields we care about
    for field in ["overview", "symptoms_and_causes"]:
        if field in hl_fields and hl_fields[field]:
            # Solr usually returns a list of highlighted fragments
            highlighted_text = " ... ".join(hl_fields[field])
            doc[field] = highlighted_text

    # Build a snippet field to send to the frontend
    # Prefer highlighted overview, then highlighted symptoms, then plain overview
    snippet = ""
    if isinstance(doc.get("overview"), str) and doc["overview"].strip():
        snippet = doc["overview"]
    elif isinstance(doc.get("symptoms_and_causes"), str) and doc["symptoms_and_causes"].strip():
        snippet = doc["symptoms_and_causes"]

    # Optionally truncate snippet while preserving HTML tags
    # For simplicity, we just keep it as-is; the frontend handles styling.
    doc["snippet"] = snippet

    return doc


# ===========================
# Helpers: semantic embeddings
# ===========================

def _extract_full_text(doc: dict) -> str:
    """
    Build a single text string from all disease-related fields for embedding.
    Handles both strings and list-valued Solr fields.
    """
    text_parts: List[str] = []

    fields = [
        "disease_name",
        "overview",
        "symptoms_and_causes",
        "diagnosis_and_tests",
        "management_and_treatment",
        "outlook_prognosis",
        "prevention",
        "living_with",
        "additional_common_questions",
        "suggestions",
    ]

    for f in fields:
        if f not in doc or doc[f] is None:
            continue
        value = doc[f]
        if isinstance(value, list):
            text_parts.extend(str(v) for v in value)
        else:
            text_parts.append(str(value))

    return " ".join(text_parts)


async def build_embeddings_if_needed() -> None:
    """
    Fetch all docs from Solr once, build embeddings and cache them in DOC_EMBEDDINGS.
    Safe to call multiple times; work is only done once.
    """
    global EMBEDDINGS_READY

    if EMBEDDINGS_READY:
        return

    params = {
        "q": "*:*",
        "fl": (
            "id,disease_name,overview,symptoms_and_causes,diagnosis_and_tests,"
            "management_and_treatment,outlook_prognosis,prevention,living_with,"
            "additional_common_questions,suggestions,source_url"
        ),
        "rows": 2000,  # should be >= collection size; adjust if needed
        "wt": "json",
    }

    async with httpx.AsyncClient() as client:
        resp = await client.get(SOLR_CORE_URL, params=params, timeout=30.0)

    resp.raise_for_status()
    data = resp.json()
    docs = data.get("response", {}).get("docs", [])

    ids: List[str] = []
    texts: List[str] = []

    for doc in docs:
        doc_id = doc.get("id") or doc.get("source_url") or doc.get("disease_name")
        if not doc_id:
            continue
        doc_id = str(doc_id)

        full_text = _extract_full_text(doc)
        if not full_text.strip():
            continue

        ids.append(doc_id)
        texts.append(full_text)

    if not texts:
        EMBEDDINGS_READY = True
        return

    # Encode and L2-normalise all document texts
    embeddings = SEMANTIC_MODEL.encode(texts, normalize_embeddings=True)

    for doc_id, emb in zip(ids, embeddings):
        DOC_EMBEDDINGS[doc_id] = emb

    EMBEDDINGS_READY = True
    print(f"[semantic] Built embeddings for {len(DOC_EMBEDDINGS)} docs")


def semantic_rerank(
    raw_docs: List[dict],
    query: str,
    top_k: Optional[int] = None,
    alpha: float = 0.7,  # weight for semantic vs lexical
) -> List[dict]:
    query = (query or "").strip()
    if not query or not DOC_EMBEDDINGS:
        return raw_docs

    q_vec = SEMANTIC_MODEL.encode([query], normalize_embeddings=True)[0]

    # Collect semantic + lexical scores
    scored_docs: List[dict] = []
    semantic_scores: List[float] = []
    lexical_scores: List[float] = []

    for doc in raw_docs:
        doc_id = doc.get("id") or doc.get("source_url") or doc.get("disease_name")
        if not doc_id:
            continue
        doc_id = str(doc_id)

        emb = DOC_EMBEDDINGS.get(doc_id)
        if emb is None:
            continue

        sem = float(np.dot(q_vec, emb))
        lex = float(doc.get("score", 0.0))

        doc["_semantic_score"] = sem
        doc["_lexical_score"] = lex

        scored_docs.append(doc)
        semantic_scores.append(sem)
        lexical_scores.append(lex)

    if not scored_docs:
        return raw_docs

    # Min-max normalise lexical scores to [0, 1]
    lex_min, lex_max = min(lexical_scores), max(lexical_scores)
    if lex_max > lex_min:
        for d in scored_docs:
            lex = float(d["_lexical_score"])
            d["_lexical_norm"] = (lex - lex_min) / (lex_max - lex_min)
    else:
        for d in scored_docs:
            d["_lexical_norm"] = 0.0

    # Optionally, clamp very low semantic scores to avoid random matches
    for d in scored_docs:
        sem = d["_semantic_score"]
        if sem < 0.2:  # tweak threshold
            sem = 0.0
        lex_norm = d["_lexical_norm"]
        d["_final_score"] = alpha * sem + (1.0 - alpha) * lex_norm

    scored_docs.sort(key=lambda d: d["_final_score"], reverse=True)

    if top_k is not None:
        scored_docs = scored_docs[:top_k]

    return scored_docs



# ===========================
# Routes
# ===========================

@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/search")
async def search_index(
    q: str = Query("*:*", description="Search query string"),
    page: int = Query(1, ge=1),
    rows: int = Query(10, ge=1, le=100),
    topic: Optional[str] = Query(None, description="Optional disease topic filter"),
    method: str = Query("semantic", description="ranking method: 'semantic' or 'lexical'"),
):
    """
    Main search endpoint.

    1. Uses Solr (EDisMax) to retrieve lexical candidates.
    2. Optionally re-ranks them using semantic similarity to the query.
    3. Returns cleaned results to the React frontend.
    """
    try:
        start = (page - 1) * rows
        
        # If we're in semantic mode, always pull a bigger pool from the top
        is_semantic = (method.lower() == "semantic" and q.strip() != "*:*")

        if is_semantic:
            candidate_rows = 100   # or 50 / 200, play with this
            params_rows = candidate_rows
            params_start = 0       # always from top
        else:
            params_rows = rows
            params_start = start

        # Base Solr parameters
        params = {
            "q": q,
            "rows": params_rows,
            "start": params_start,
            "wt": "json",
            "defType": "edismax",
            "qf": "disease_name^3 overview^2 symptoms_and_causes",
            "hl": "on",
            "hl.fl": "overview,symptoms_and_causes",
            "hl.simple.pre": '<em class="highlight">',
            "hl.simple.post": "</em>",
            "fq": [],
            "fl": "*,score",
        }

        # Optional topic filter (assuming a field like "topic" exists in Solr)
        if topic:
            params["fq"].append(f"topic:{topic}")

        # Convert empty fq to string-less (Solr is fine with fq missing)
        if not params["fq"]:
            params.pop("fq")

        async with httpx.AsyncClient() as client:
            response = await client.get(SOLR_CORE_URL, params=params, timeout=10.0)

        if response.status_code != 200:
            detail = f"Solr error {response.status_code}: {response.text}"
            print(detail)
            raise HTTPException(status_code=502, detail="Error querying Solr")

        data = response.json()
        raw_docs: List[dict] = data.get("response", {}).get("docs", [])
        highlighting: dict = data.get("highlighting", {}) or {}

        if is_semantic:
            await build_embeddings_if_needed()
            # Re-rank the larger pool
            reranked_docs = semantic_rerank(raw_docs, q)

            # Now apply *pagination* after semantic ranking
            start_idx = (page - 1) * rows
            end_idx = start_idx + rows
            raw_docs = reranked_docs[start_idx:end_idx]

        clean_results: List[dict] = []
        for doc in raw_docs:
            doc = merge_highlighting(doc, highlighting)

            clean_results.append(
                {
                    "id": doc.get("id", doc.get("source_url")),
                    "title": doc.get("disease_name", "Untitled"),
                    "url": doc.get("source_url", "#"),
                    "snippet": doc.get("snippet", doc.get("overview", "")),
                    "meta": "Medical Text",
                }
            )

        return {
            "results": clean_results,
            "total": data.get("response", {}).get("numFound", 0),
            "facets": {},
        }

    except HTTPException:
        # direct re-raise for HTTPExceptions
        raise
    except Exception as e:
        # Print the FULL error to your terminal so we can see what's wrong
        print("--- PYTHON SERVER ERROR ---")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ===========================
# Local dev entrypoint
# ===========================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
