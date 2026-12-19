"""Configuração do login (Firebase Authentication + Google, sem servidor nosso).

Tudo aqui é público por natureza e vai dentro do app instalado:
- FIREBASE_API_KEY identifica o projeto Firebase; quem protege os dados são as regras
  de segurança do Firebase, não o segredo desta chave.
- O ID e o "segredo" de um cliente OAuth do tipo **App para computador** não são
  confidenciais, como o Google documenta para apps instalados; a segurança vem do PKCE
  e da volta do login para o próprio computador (127.0.0.1).
Nunca coloque aqui chaves de conta de serviço (service account) nem senhas.

O ID e o segredo do cliente ficam em planeja/oauth_client.json (fora do Git; modelo em
planeja/oauth_client.example.json). Para testar outro projeto sem mudar arquivos:
PLANEJA_FIREBASE_API_KEY, PLANEJA_GOOGLE_CLIENT_ID e PLANEJA_GOOGLE_CLIENT_SECRET.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

FIREBASE_PROJECT_ID = "planeja-2e15f"
FIREBASE_API_KEY = os.environ.get("PLANEJA_FIREBASE_API_KEY", "AIzaSyBwnQaNY3p7_AUPXsr1_5_DU5_Hi862M1I")


def _oauth_client() -> dict:
    """Credencial "App para computador" do Google: fica em planeja/oauth_client.json,
    fora do Git (o GitHub barra e avisa o Google quando acha esse formato num repositório
    público, e o Google pode desativar a credencial). Sem o arquivo, o login fica oculto."""
    path = Path(__file__).with_name("oauth_client.json")
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


_CLIENT = _oauth_client()
GOOGLE_CLIENT_ID = os.environ.get("PLANEJA_GOOGLE_CLIENT_ID", _CLIENT.get("client_id", ""))
GOOGLE_CLIENT_SECRET = os.environ.get("PLANEJA_GOOGLE_CLIENT_SECRET", _CLIENT.get("client_secret", ""))

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
FIREBASE_SIGN_IN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithIdp"
FIREBASE_REFRESH_URL = "https://securetoken.googleapis.com/v1/token"

# Só o básico para saber quem é a pessoa: escopos não sensíveis, sem verificação do Google.
SCOPES = ["openid", "email", "profile"]

PROVIDERS = ["google"]


def accounts_enabled() -> bool:
    return bool(FIREBASE_API_KEY and GOOGLE_CLIENT_ID)
