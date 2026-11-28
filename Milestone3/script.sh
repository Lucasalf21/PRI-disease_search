#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
core_url=http://localhost:8984/solr/diseases
schema_status=$(curl -sS -o /dev/null -w '%{http_code}' "$core_url/schema/fields/semantic_vector")
case "$schema_status" in
    200) ;;
    404)
        curl --fail-with-body -sS -H 'Content-Type: application/json' \
            --data-binary @new_schema.json "$core_url/schema"
        ;;
    *)
        printf 'Cannot inspect the diseases core (HTTP %s)\n' "$schema_status" >&2
        exit 1
        ;;
esac

python3 -c '
import json
import sys

with open("semantic_diseases.json", encoding="utf-8") as source:
    documents = json.load(source)
json.dump([
    {key.replace(" ", "_"): value for key, value in document.items()}
    for document in documents
], sys.stdout, ensure_ascii=False)
' | curl --fail-with-body -sS -H 'Content-Type: application/json' \
    --data-binary @- "$core_url/update?commit=true"

curl --fail-with-body -sS "$core_url/select?q=*:*&rows=0"
