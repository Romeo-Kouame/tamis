# Prototype en ligne (étape 1)

Code jetable. Il vérifie les hypothèses du [TRD](../docs/02-TRD.md) : mémoire, durée, base, stockage, mise en veille. Il sera supprimé à la fin de l'étape.

```sh
docker build -t tamis-proto prototype
uv run --with xlsxwriter prototype/fichiers_test.py data
docker run --rm -p 127.0.0.1:18080:8080 --memory 512m --memory-swap 512m --cpus 1 -e PROTO_TOKEN=local tamis-proto
curl -H "Authorization: Bearer local" --data-binary @data/test.csv "http://127.0.0.1:18080/analyse?format=csv"
```

| Variable | Rôle |
|---|---|
| `PROTO_TOKEN` | Obligatoire : protège toutes les routes sauf `/health` |
| `DATABASE_URL_API` | Pour tester `/base` |
| `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` | Pour tester `/stockage` |
| `WEB_ORIGIN` | Origine autorisée pour l'envoi direct depuis le navigateur |
