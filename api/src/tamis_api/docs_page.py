"""Page /docs. Le visiteur y colle sa clé : les scripts extérieurs sont figés et vérifiés.

Pour changer de version : openssl dgst -sha384 -binary FICHIER | base64
"""

import base64
import hashlib

from fastapi.responses import HTMLResponse

SOURCE = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.36.0/"
STYLE = "sha384-z/AtSaOHGn5MJ5auAHXUypohywlIWLBZo1jeGmhdpVIbCnFhxAH92cwdV41oyINc"
SCRIPT = "sha384-fUpRgC19yPykTqzdrUbdAg8NTiu16NEKf9U12J+IJWCg8/1mEI8f2+PEIz60Wyd+"
START = 'SwaggerUIBundle({url: "/openapi.json", dom_id: "#swagger-ui", deepLinking: true})'
PAGE = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>API de Tamis</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{SOURCE}swagger-ui.css" integrity="{STYLE}" crossorigin="anonymous">
</head>
<body>
<div id="swagger-ui"></div>
<noscript>Cette page a besoin de JavaScript.</noscript>
<script src="{SOURCE}swagger-ui-bundle.js" integrity="{SCRIPT}" crossorigin="anonymous"></script>
<script>{START}</script>
</body>
</html>
"""
POLICY = "; ".join(
    [
        "default-src 'none'",
        f"script-src {SOURCE}"
        f" 'sha256-{base64.b64encode(hashlib.sha256(START.encode()).digest()).decode()}'",
        f"style-src {SOURCE} 'unsafe-inline'",
        "img-src 'self' data:",
        "connect-src 'self'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ]
)


def docs_page() -> HTMLResponse:
    return HTMLResponse(PAGE, headers={"Content-Security-Policy": POLICY})
