# Serveur de l'essai en direct

Né comme prototype de l'étape 1, il ne sert plus qu'à la page « Essai en direct » du site : recevoir un fichier fictif, le traiter et mesurer les durées.

Il n'accepte qu'**un seul fichier**, reconnu à son empreinte, avec un jeton à usage unique. Il n'a **aucun accès** à la base de données ni aux fichiers des analyses.

```sh
docker build -t tamis-essai prototype
docker run --rm -p 127.0.0.1:18080:8080 --memory 512m --memory-swap 512m --cpus 1 -e PROTO_TOKEN=local tamis-essai
```

| Variable | Rôle |
|---|---|
| `PROTO_TOKEN` | Obligatoire : seul le serveur du site peut demander un jeton d'envoi |
| `WEB_ORIGIN` | Origine autorisée pour l'envoi direct depuis le navigateur |
