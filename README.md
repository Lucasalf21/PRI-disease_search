# ClinicalSearch

A search engine for **3,771 disease reference articles**, built with React, FastAPI, and Apache Solr.

## Key Features

- **Semantic search** uses MiniLM embeddings and Solr vector search to retrieve relevant articles. [Final application](Milestone3/)
- **Keyword search and relevance evaluation** pair a lexical search endpoint with judged queries and evaluation scripts. [Evaluation assets](Milestone2/)
- **Search interface** offers autocomplete and highlights matching passages in results.

![ClinicalSearch interface showing the search bar and results](Milestone3/image.png)

See the [corpus preparation notes](Milestone1/README.md) for how the articles were collected.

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
