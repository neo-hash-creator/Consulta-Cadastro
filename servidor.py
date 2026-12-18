#!/usr/bin/env python3
"""Servidor web local e endpoint SMTP do buscador de cadastro de produtos.

O navegador envia somente o TXT e os dados mínimos da solicitação. O destinatário
e as credenciais SMTP são lidos exclusivamente de variáveis de ambiente.
"""
from __future__ import annotations

import base64
import hmac
import ipaddress
import json
import os
import re
import smtplib
import ssl
from datetime import date
from email.message import EmailMessage
from email.utils import getaddresses
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
HOST = os.getenv("APP_HOST", "127.0.0.1")
PORT = int(os.getenv("APP_PORT", "8000"))
WEB_USER = os.getenv("APP_USER", "")
WEB_PASSWORD = os.getenv("APP_PASSWORD", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "true").lower() not in {"0", "false", "no"}
MAIL_FROM = os.getenv("MAIL_FROM", "") or SMTP_USER
MAIL_TO = os.getenv("MAIL_TO", "")
MAX_BODY_BYTES = 2 * 1024 * 1024
STATIC_FILES = {"/index.html", "/produtos.json", "/produtos-info.json"}


def configured_recipients() -> list[str]:
    return [address for _, address in getaddresses([MAIL_TO]) if address]


def email_is_configured() -> bool:
    partial_auth = bool(SMTP_USER) != bool(SMTP_PASSWORD)
    insecure_auth = bool(SMTP_USER and SMTP_PORT != 465 and not SMTP_STARTTLS)
    recipients = configured_recipients()
    valid_recipients = bool(recipients) and all("@" in address for address in recipients)
    return bool(SMTP_HOST and MAIL_FROM and valid_recipients and not partial_auth and not insecure_auth)


def is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def send_request_email(content: str, count: int, requester: str) -> None:
    recipients = configured_recipients()
    if not email_is_configured():
        raise RuntimeError("Configure SMTP_HOST, MAIL_FROM e MAIL_TO no servidor; se houver autenticação, configure SMTP_USER e SMTP_PASSWORD.")

    message = EmailMessage()
    message["Subject"] = f"Solicitação de cadastro de produtos ({count} {'item' if count == 1 else 'itens'})"
    message["From"] = MAIL_FROM
    message["To"] = ", ".join(recipients)
    body = [
        "Olá,",
        "",
        f"Segue solicitação de cadastro com {count} {'item' if count == 1 else 'itens'}.",
    ]
    if requester:
        body.append(f"Solicitante: {requester}")
    body.extend(["", "O arquivo de importação do Protheus está anexado."])
    message.set_content("\n".join(body))
    filename = f"solicitacao-cadastro-{date.today().isoformat()}.txt"
    message.add_attachment(
        content.encode("utf-8"),
        maintype="text",
        subtype="plain",
        filename=filename,
        params={"charset": "utf-8"},
    )

    context = ssl.create_default_context()
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=25) as smtp:
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=25) as smtp:
            smtp.ehlo()
            if SMTP_STARTTLS:
                smtp.starttls(context=context)
                smtp.ehlo()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(message)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _authorized(self) -> bool:
        if not WEB_USER and not WEB_PASSWORD:
            return True
        supplied = self.headers.get("Authorization", "")
        expected = "Basic " + base64.b64encode(f"{WEB_USER}:{WEB_PASSWORD}".encode()).decode()
        return hmac.compare_digest(supplied, expected)

    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _require_auth(self) -> bool:
        if self._authorized():
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Cadastro de Produtos", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_GET(self) -> None:
        if not self._require_auth():
            return
        route = urlsplit(self.path).path
        if route == "/api/status":
            self._json(200, {"email_configured": email_is_configured()})
            return
        if route == "/":
            self.path = "/index.html"
        elif route not in STATIC_FILES:
            self._json(404, {"error": "Arquivo não encontrado."})
            return
        super().do_GET()

    def do_HEAD(self) -> None:
        if not self._require_auth():
            return
        route = urlsplit(self.path).path
        if route == "/":
            self.path = "/index.html"
        elif route not in STATIC_FILES:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        super().do_HEAD()

    def do_POST(self) -> None:
        if not self._require_auth():
            return
        route = urlsplit(self.path).path
        if route != "/api/enviar":
            self._json(404, {"error": "Rota não encontrada."})
            return

        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and urlsplit(origin).netloc.lower() != host.lower():
            self._json(403, {"error": "Origem da solicitação inválida."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "Tamanho da solicitação inválido."})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            self._json(413, {"error": "Arquivo acima do limite de 2 MB ou solicitação vazia."})
            return
        if "application/json" not in self.headers.get("Content-Type", "").lower():
            self._json(415, {"error": "Envie a solicitação em JSON."})
            return

        try:
            data = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "Conteúdo da solicitação inválido."})
            return
        if not isinstance(data, dict):
            self._json(400, {"error": "Conteúdo da solicitação inválido."})
            return

        content = data.get("content")
        count = data.get("itemCount")
        requester = data.get("requester", "")
        if not isinstance(content, str) or not content.strip():
            self._json(400, {"error": "O arquivo de importação está vazio."})
            return
        if len(content.encode("utf-8")) > MAX_BODY_BYTES:
            self._json(413, {"error": "Arquivo acima do limite de 2 MB."})
            return
        if not isinstance(count, int) or isinstance(count, bool) or count < 1 or count > 1000:
            self._json(400, {"error": "Quantidade de itens inválida."})
            return
        if not isinstance(requester, str):
            self._json(400, {"error": "Solicitante inválido."})
            return
        requester = re.sub(r"[\r\n\x00-\x1f]", " ", requester).strip()[:120]

        try:
            send_request_email(content, count, requester)
        except (smtplib.SMTPException, OSError, RuntimeError, ValueError) as exc:
            self.log_error("Falha SMTP: %s", exc)
            self._json(502, {"error": "Não foi possível enviar o e-mail. Confira a configuração SMTP do servidor."})
            return
        self._json(200, {"ok": True})


def main() -> None:
    if bool(WEB_USER) != bool(WEB_PASSWORD):
        raise SystemExit("Configure APP_USER e APP_PASSWORD juntos, ou deixe ambos vazios.")
    if not is_loopback(HOST) and not (WEB_USER and WEB_PASSWORD):
        raise SystemExit("Para aceitar conexões externas, configure APP_USER e APP_PASSWORD; publique atrás de HTTPS.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Buscador disponível em http://{HOST}:{PORT}")
    if not is_loopback(HOST):
        print("Use HTTPS por proxy reverso antes de disponibilizar na rede.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor…")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
