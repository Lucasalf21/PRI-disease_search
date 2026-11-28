# ClinicalSearch

An information retrieval project for searching a corpus of disease articles. The final app combines a React interface, a FastAPI backend, and an Apache Solr index. It supports semantic search using MiniLM embeddings, text search through the API, and autocomplete.

- [Milestone 1](Milestone1/README.md) covers corpus collection and preparation.
- [Milestone 2](Milestone2/) contains keyword-search queries, relevance judgments, and evaluation scripts.
- [Milestone 3](Milestone3/) contains the final application, schema, and precomputed vectors.

## Run the final application

You need Docker with Compose, Python 3, and curl. Use a fresh development Solr container. From the repository root, run the following commands.

```bash
cd Milestone3
docker run --name pri_proj -d -p 8984:8983 solr:9 solr-precreate diseases
```

Once the Solr core is ready, load the schema and import the supplied semantic corpus. The initializer maps field names to the schema and preserves the original IDs and vectors.

```bash
./script.sh
docker compose up --build
```

The Solr count should be 3,771. Open the [frontend](http://localhost:5173) or the [API documentation](http://localhost:8000/docs). The first semantic query needs network access to download the `all-MiniLM-L6-v2` checkpoint. Stop the demo with `docker compose down` and `docker stop pri_proj` from `Milestone3`.

## Snapshot status

The source, dependencies, schema, and corpus are included. [The initializer](Milestone3/script.sh) imports documents by ID into the existing core. Use a dedicated `diseases` core for this demo. Milestone 2 evaluation additionally expects a local [trec_eval](https://github.com/usnistgov/trec_eval) build. The source sites are listed in the Milestone 1 documentation.
