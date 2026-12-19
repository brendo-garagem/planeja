"""Login opcional com Google no Firebase Authentication, sem servidor nosso.

Fluxo (OAuth 2.0 para apps de desktop + PKCE):
1. o app abre o navegador na página do Google;
2. o Google devolve a pessoa para http://127.0.0.1:<porta livre>/callback?code=...;
3. o app troca o código pelo id_token do Google;
4. o app entrega esse id_token ao Firebase (accounts:signInWithIdp), que devolve a
   sessão do Firebase: é ela que o app guarda e usa daqui para frente.
Sem GTK aqui: a interface chama start_login() e recebe o resultado por callback.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable

from planeja import config
from planeja.i18n import _

LOGIN_TIMEOUT_S = 300


@dataclass
class Session:
    access_token: str  # idToken do Firebase
    refresh_token: str  # refreshToken do Firebase
    expires_at: float
    email: str
    name: str
    uid: str = ""
    provider: str = "google"

    def to_json(self) -> str:
        return json.dumps(self.__dict__)

    @classmethod
    def from_json(cls, text: str) -> "Session":
        return cls(**json.loads(text))


def _jwt_claims(token: str) -> dict:
    """Lê os dados (nome, e-mail) do id_token. Ele veio direto do Google por HTTPS,
    então não precisa de verificação de assinatura para exibir quem entrou."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError):
        return {}


def session_from_firebase(data: dict) -> Session:
    """Resposta de accounts:signInWithIdp."""
    return Session(
        access_token=data["idToken"],
        refresh_token=data["refreshToken"],
        expires_at=time.time() + int(data.get("expiresIn", 3600)),
        email=data.get("email", ""),
        name=data.get("displayName") or data.get("fullName") or "",
        uid=data.get("localId", ""),
    )


def session_from_refresh(data: dict, previous: Session) -> Session:
    """Resposta do securetoken (renovação): nome e e-mail continuam os mesmos."""
    claims = _jwt_claims(data.get("id_token", ""))
    return Session(
        access_token=data["id_token"],
        refresh_token=data.get("refresh_token") or previous.refresh_token,
        expires_at=time.time() + int(data.get("expires_in", 3600)),
        email=claims.get("email") or previous.email,
        name=claims.get("name") or previous.name,
        uid=data.get("user_id") or previous.uid,
    )


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def authorize_url(redirect_uri: str, challenge: str, state: str) -> str:
    query = urllib.parse.urlencode({
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(config.SCOPES),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
        "prompt": "select_account",
    })
    return f"{config.GOOGLE_AUTH_URL}?{query}"


def _post_json(url: str, body: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read() or b"{}")


def _post_form(url: str, fields: dict) -> dict:
    req = urllib.request.Request(
        url, data=urllib.parse.urlencode(fields).encode(), method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else {}


def exchange_code(code: str, verifier: str, redirect_uri: str) -> Session:
    """Código do Google → id_token do Google → sessão do Firebase."""
    google = _post_form(config.GOOGLE_TOKEN_URL, {
        "code": code,
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "code_verifier": verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    })
    return firebase_sign_in(google["id_token"])


def firebase_sign_in(google_id_token: str) -> Session:
    data = _post_json(f"{config.FIREBASE_SIGN_IN_URL}?key={config.FIREBASE_API_KEY}", {
        "postBody": urllib.parse.urlencode({"id_token": google_id_token, "providerId": "google.com"}),
        "requestUri": "http://127.0.0.1",
        "returnSecureToken": True,
        "returnIdpCredential": False,
    })
    return session_from_firebase(data)


def refresh(session: Session) -> Session:
    data = _post_form(f"{config.FIREBASE_REFRESH_URL}?key={config.FIREBASE_API_KEY}", {
        "grant_type": "refresh_token",
        "refresh_token": session.refresh_token,
    })
    return session_from_refresh(data, previous=session)


def logout(session: Session) -> None:
    """Sair só apaga a sessão neste computador. Para tirar o acesso do app à conta Google,
    a pessoa usa myaccount.google.com/permissions."""
    return None


def _page(title: str, text: str) -> bytes:
    return (
        "<!doctype html><meta charset=utf-8><title>Planejá</title>"
        "<body style=\"font-family:system-ui,sans-serif;background:#f4f4f1;color:#131313;"
        "display:grid;place-items:center;height:100vh;margin:0\"><div style=\"max-width:420px\">"
        "<div style=\"width:40px;height:40px;background:#ffd23f;border-radius:6px;margin-bottom:20px\"></div>"
        f"<h1 style=\"font-size:28px;margin:0 0 8px\">{title}</h1><p style=\"color:#5f5f5a\">{text}</p>"
        "</div></body>"
    ).encode()


class _Callback(http.server.BaseHTTPRequestHandler):
    result: dict = {}

    def do_GET(self):  # noqa: N802 (nome exigido pelo http.server)
        url = urllib.parse.urlparse(self.path)
        if url.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        params = dict(urllib.parse.parse_qsl(url.query))
        type(self).result.update(params)
        ok = "code" in params
        body = _page(_("Pronto!") if ok else _("Não deu certo"),
                     _("Pode fechar esta aba e voltar para o Planejá.") if ok
                     else _("O login foi cancelado ou recusado. Volte para o Planejá e tente de novo."))
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # silencioso
        pass


def wait_for_code(server: http.server.HTTPServer, timeout_s: float = LOGIN_TIMEOUT_S) -> dict:
    """Atende a volta do navegador até chegar /callback (ou estourar o tempo)."""
    handler = server.RequestHandlerClass
    handler.result = {}
    server.timeout = 1
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and not handler.result:
        server.handle_request()
    return handler.result


def start_login(open_url: Callable[[str], None],
                on_done: Callable[[Session | None, str | None], None]) -> None:
    """Abre o login no navegador; chama on_done(sessão, erro) numa thread de fundo."""
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(24)
    # Porta livre escolhida pelo sistema: o Google aceita qualquer porta em 127.0.0.1
    # para clientes do tipo "App para computador".
    server = http.server.HTTPServer(("127.0.0.1", 0), type("H", (_Callback,), {}))
    redirect_uri = f"http://127.0.0.1:{server.server_address[1]}/callback"
    open_url(authorize_url(redirect_uri, challenge, state))

    def worker():
        try:
            params = wait_for_code(server)
        finally:
            server.server_close()
        if "code" not in params:
            if params.get("error") == "access_denied":
                on_done(None, _("O login foi cancelado ou recusado. Volte para o Planejá e tente de novo."))
            else:
                on_done(None, _("O tempo do login acabou. Tente de novo."))
            return
        if params.get("state") != state:
            on_done(None, _("O login não pôde ser confirmado. Tente de novo."))
            return
        try:
            on_done(exchange_code(params["code"], verifier, redirect_uri), None)
        except urllib.error.HTTPError as err:
            # Resposta de erro do Google/Firebase: registra o motivo para diagnóstico.
            print(f"planeja: login recusado ({err.code}): {err.read()[:500]!r}", file=sys.stderr)
            on_done(None, _("O Google recusou o login. Tente de novo em instantes."))
        except (urllib.error.URLError, OSError, KeyError, ValueError):
            on_done(None, _("Não foi possível falar com o Google. Confira a internet e tente de novo."))

    threading.Thread(target=worker, daemon=True).start()
