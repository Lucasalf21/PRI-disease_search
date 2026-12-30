# ClinicalSearch

An academic information retrieval project for searching **3,771 disease reference articles** using React, FastAPI, Apache Solr, and sentence-transformer embeddings.

The project explores the complete search pipeline, from corpus acquisition and preprocessing to lexical retrieval, relevance evaluation, and a semantic search interface.

![ClinicalSearch interface showing the search bar and results](Milestone3/image.png)

## Key Features

- **Semantic retrieval:** embeds queries with `all-MiniLM-L6-v2` and retrieves articles using Solr's k-nearest-neighbour search over 384-dimensional vectors with cosine similarity.
- **Lexical retrieval:** a separate eDisMax endpoint uses field and phrase boosts to prioritise disease names, overviews, symptoms, and treatment information.
- **Search interface:** disease-name autocomplete, topic filters, pagination, highlighted excerpts, and links to the original articles.
- **Retrieval evaluation:** six judged queries, relevance judgments, TREC-compatible evaluation scripts, and precision-recall plotting.

## Architecture and Project Structure

| Component | Responsibility |
| --- | --- |
| [Milestone 1](Milestone1/) | Collect and structure disease-reference content, analyse the corpus and convert it into CSV. |
| [Milestone 2](Milestone2/) | Define the Solr schema, construct lexical queries, and evaluate the ranked results against relevance judgments. |
| [Milestone 3](Milestone3/) | Generate document embeddings, configure the vector index, and serve search through the web application. |

The React application calls the FastAPI backend, which embeds the query and submits it to the Solr index. Solr returns candidate articles and highlighting data, which the backend converts into paginated search results. The application uses the semantic endpoint by default; the lexical endpoint remains available separately for experimentation.

The supplied semantic corpus contains precomputed document embeddings. [The embedding generator](Milestone3/get_embeddings.py) combines the structured disease fields into a single input, allowing the index to be rebuilt without training a custom model. The source acquisition workflow is documented in [Milestone 1](Milestone1/README.md).

## Run the final application

### Prerequisites

- Docker with Docker Compose
- Python 3 and curl on the host
- Internet access for the initial container builds and model download

Use a dedicated, fresh Solr container. From the repository root:

```bash
cd Milestone3
docker run --name pri_proj -d -p 8984:8983 solr:9 solr-precreate diseases
```

Once the Solr core is ready, load the schema and import the supplied semantic corpus. The initializer maps field names to the schema and preserves the original IDs and vectors.

```bash
./script.sh
docker compose up --build
```

The Solr document count should be 3,771. Open:

- [Search interface](http://localhost:5173)
- [Interactive API documentation](http://localhost:8000/docs)
- [Solr administration](http://localhost:8984/solr)

The first semantic query downloads the model checkpoint. Subsequent queries use the downloaded model files.

### API endpoints

| Endpoint | Description |
| --- | --- |
| `GET /semantic_search?q=heart+disease` | Vector-based document retrieval |
| `GET /search?q=heart+disease` | Weighted lexical retrieval |
| `GET /autocomplete?q=diab` | Disease-name prefix suggestions |

Both search endpoints accept pagination and an optional topic filter.

To stop the demo, run from `Milestone3`:

```bash
docker compose down
docker stop pri_proj
```

## Evaluation

[Milestone 2](Milestone2/) contains six judged queries and scripts for converting query results and relevance judgments into TREC format, running [trec_eval](https://github.com/usnistgov/trec_eval), and plotting precision-recall curves.

The evaluation requires the Milestone 2 lexical schema and a local build of `trec_eval` under `Milestone2/trec_eval`. Its [index setup script](Milestone2/script.sh) recreates the `diseases` core, so use a separate development container from the semantic application before running [evaluate.sh](Milestone2/evaluate.sh).

These assets support offline retrieval experiments; they are not a validation of clinical accuracy or a benchmark of the final semantic endpoint.

## Project Status

ClinicalSearch is a university information retrieval prototype, not a diagnostic or medical advice system. The repository includes the application code, corpus, index schema and evaluation assets for local experimentation.
