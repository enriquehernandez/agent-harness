"""Prueba manual de los cuatro HOOK_TYPES con hooks `http` y `https`.

Arranca un servidor local (HTTPS por defecto, HTTP con `--http`), instala un
`.harness/hooks.json` de ejemplo en el repo indicado y restaura el archivo
original al salir (Ctrl+C, SIGTERM o `--seconds N`).

Uso (desde la raíz del repo):
    uv run python server/test_hook_types.py
    uv run python server/test_hook_types.py --http        # sin certificado
    uv run python server/test_hook_types.py --seconds 20  # se cierra solo
    uv run python server/test_hook_types.py --port 65044  # fija el puerto
    uv run python server/test_hook_types.py --repo /otro/proyecto

En modo HTTPS genera un certificado autocertificado para 127.0.0.1 y localhost
en `$TMPDIR/harness-hook-tls/` (nunca dentro del repo) y deja un bundle de CA
que combina `certifi` con ese certificado. La ruta es estable y se reutiliza
entre reinicios. El propio script escribe esa ruta como `ca_file` en los hooks
`https` del JSON, así que la TUI arranca sin variables de entorno:

    uv run python -m app.main

`HOOK_TLS_CA_FILE` sigue sirviendo como alternativa global para configuraciones
hechas a mano. El puerto por defecto se lee del primer hook `http` del JSON,
así que los ejemplos versionados siempre encajan. La creación manual del
certificado está en `server/README.md`.
"""

from __future__ import annotations

import argparse
import datetime
import ipaddress
import json
import signal
import ssl
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import certifi
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

REPO = Path.cwd()
TLS_DIR = Path(tempfile.gettempdir()) / "harness-hook-tls"


class HookHandler(BaseHTTPRequestHandler):
    """Imprime el evento recibido y responde contexto o un deny determinista."""

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        event = self.rfile.read(length).decode("utf-8", errors="replace")
        print(f"[https] {self.path} <- {event}", flush=True)
        if self.path == "/deny":
            payload = {
                "decision": "block",
                "reason": "Bloqueado por el hook http de prueba",
            }
        else:
            payload = {"additionalContext": "contexto desde http"}
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        """Silencia los logs HTTP por defecto; ya imprimimos el evento."""


def _tls_is_valid(cert_path: Path, key_path: Path, bundle_path: Path) -> bool:
    """Reutiliza el material solo si el cert vive y el bundle lo contiene."""
    if not all(path.is_file() for path in (cert_path, key_path, bundle_path)):
        return False
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    except ValueError:
        return False
    now = datetime.datetime.now(datetime.timezone.utc)
    if not (cert.not_valid_before_utc <= now <= cert.not_valid_after_utc):
        return False
    return cert_path.read_bytes().strip() in bundle_path.read_bytes()


def tls_materials() -> tuple[Path, Path, Path]:
    """Certificado autocertificado estable y bundle con las CA del sistema.

    Se reutiliza entre reinicios para que la ruta escrita como `ca_file` en
    el JSON siga siendo válida aunque se reinicie el servidor.
    """
    TLS_DIR.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = TLS_DIR / "hook.crt", TLS_DIR / "hook.key"
    bundle_path = TLS_DIR / "ca-bundle.pem"
    if _tls_is_valid(cert_path, key_path, bundle_path):
        return cert_path, key_path, bundle_path
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
            x509.DNSName("localhost"),
        ]), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))
    bundle_path.write_bytes(
        Path(certifi.where()).read_bytes() + b"\n" + cert_path.read_bytes())
    return cert_path, key_path, bundle_path


def configured_port(config_path: Path) -> int | None:
    """Toma el puerto del primer hook http del JSON para no desincronizarlo."""
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for events in config.get("hooks", {}).values():
        for group in events:
            for hook in group.get("hooks", []):
                url = hook.get("url")
                if url:
                    return urlparse(url).port
    return None


def example_config(
    port: int, scheme: str = "https", ca_file: Path | None = None,
) -> dict:
    base = f"{scheme}://127.0.0.1:{port}"
    # El servidor conoce su propio bundle: la TUI no necesita configurar nada.
    tls = {"ca_file": str(ca_file)} if ca_file else {}
    return {
        "hooks": {
            "UserPromptSubmit": [
                {"hooks": [
                    {"type": "http", "url": f"{base}/context", "timeout": 2,
                     "description": "El servidor devuelve additionalContext; "
                                    "se inyecta en el siguiente turno.",
                     **tls},
                    {"type": "prompt", "prompt": "Resume el evento para el modelo",
                     "provider": "fake"},
                    {"type": "agent", "prompt": "Revisa el prompt", "timeout": 10},
                ]}
            ],
            "PreToolUse": [
                {"matcher": "bash", "hooks": [
                    {"type": "command",
                     "command": "python3 .harness/hooks/no_delete.py"},
                    {"type": "prompt", "prompt": "Bloquea cualquier rm",
                     "if": "bash:rm *"},
                    {"type": "http", "url": f"{base}/deny", "if": "bash:ls *",
                     "description": "El servidor devuelve decision:block; "
                                    "bloquea la tool bash que liste archivos.",
                     **tls},
                ]}
            ],
            "PostToolUse": [
                {"matcher": "edit_file|write_file", "hooks": [
                    {"type": "command",
                     "command": "python3 .harness/hooks/audit.py"},
                ]}
            ],
        }
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=REPO,
                        help="raíz del proyecto (por defecto, cwd)")
    parser.add_argument("--seconds", type=float,
                        help="cerrar automáticamente tras N segundos")
    parser.add_argument("--port", type=int,
                        help="puerto a escuchar (por defecto, el del JSON)")
    parser.add_argument("--http", action="store_true",
                        help="servir HTTP plano en vez de HTTPS")
    args = parser.parse_args()

    config_path = args.repo / ".harness" / "hooks.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    backup = config_path.read_bytes() if config_path.exists() else None
    port = args.port or configured_port(config_path) or 65044
    scheme = "http" if args.http else "https"
    cert_path = key_path = bundle_path = None
    if scheme == "https":
        cert_path, key_path, bundle_path = tls_materials()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), HookHandler)
    except OSError as exc:
        parser.error(
            f"no se puede escuchar en 127.0.0.1:{port} ({exc.strerror}). "
            f"Mira quién lo ocupa con "
            f"`lsof -nP -iTCP:{port} -sTCP:LISTEN` y ciérralo, o elige "
            f"otro con --port."
        )
    if scheme == "https":
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_path, key_path)
        server.socket = context.wrap_socket(server.socket, server_side=True)
    stop = threading.Event()

    def handle_signal(signum, frame):
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, handle_signal)

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    config_path.write_text(
        json.dumps(example_config(port, scheme, bundle_path), indent=2,
                   ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    started = time.monotonic()

    print(f"\n=== Prueba de HOOK_TYPES ({scheme.upper()}) ===", flush=True)
    print(f"Config instalada: {config_path}", flush=True)
    print(f"{scheme.upper()} escuchando en {scheme}://127.0.0.1:{port}", flush=True)
    print("1. Arranca la TUI en OTRA terminal:", flush=True)
    if scheme == "https":
        print(f"   Certificado: {cert_path}", flush=True)
        print(f"   Bundle en hooks.json (ca_file): {bundle_path}", flush=True)
    print("   uv run python -m app.main   # sin variables de entorno", flush=True)
    print("2. En la TUI: /hooks -> debe listar command, http, prompt y agent.", flush=True)
    print("3. Escribe un prompt: el modelo recibirá «contexto desde http».", flush=True)
    print("4. Pide ejecutar `ls`: el hook http con `if: bash:ls *` bloqueará la tool.", flush=True)
    print("5. Ctrl+C aquí restaura tu hooks.json original.\n", flush=True)

    try:
        while not stop.is_set():
            if args.seconds is not None and (time.monotonic() - started) >= args.seconds:
                break
            stop.wait(0.25)
    finally:
        if backup is None:
            config_path.unlink(missing_ok=True)
        else:
            config_path.write_bytes(backup)
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        print("[test-hook-types] Config original restaurada. Servidor detenido.", flush=True)


if __name__ == "__main__":
    main()
