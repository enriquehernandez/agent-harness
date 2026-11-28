# Servidor local de prueba de hooks

`test_hook_types.py` arranca un servidor HTTPS en loopback que responde a los
dos ejemplos `http` de `.harness/hooks.json`:

- `/context` devuelve `{"additionalContext": "contexto desde http"}`, que se
  inyecta como contexto temporal en el siguiente turno.
- `/deny` devuelve `{"decision": "block", "reason": "..."}`, que bloquea la
  herramienta cuando la regla `if` coincide.

El puerto se lee del primer hook `http` del JSON (o se fija con `--port`), así
que la configuración y el servidor no se desincronizan.

## Arrancarlo

Desde la raíz del repo:

```bash
uv run python server/test_hook_types.py
```

El script genera por sí solo el certificado, la clave y el bundle de CA en un
directorio **temporal del sistema**, e imprime la orden exacta para arrancar la
TUI, parecida a:

```bash
SSL_CERT_FILE=/private/var/folders/.../harness-hook-tls-XXXX/ca-bundle.pem uv run python -m app.main
```

Sin esa variable `httpx` rechaza el certificado con
`CERTIFICATE_VERIFY_FAILED`. Con el bundle sí funciona: el bundle combina las
CA de `certifi` con el certificado local, por lo que no se pierde la confianza
en el resto de sitios HTTPS.

## Crear el certificado a mano

El paso es opcional: el script ya lo hace con `cryptography`. Si necesitas
hacerlo con `openssl`, generates el material en un directorio temporal (nunca
dentro del repo):

```bash
TLS_DIR="$(mktemp -d "${TMPDIR:-/tmp}/harness-hook-tls-XXXXXX")"

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TLS_DIR/hook.key" \
  -out "$TLS_DIR/hook.crt" \
  -days 1 \
  -subj "/CN=127.0.0.1" \
  -addext "subjectAltName=IP:127.0.0.1,DNS:localhost"

cat "$(uv run python -c 'import certifi; print(certifi.where())')" \
  "$TLS_DIR/hook.crt" > "$TLS_DIR/ca-bundle.pem"
```

Después arranca la TUI apuntando al bundle:

```bash
SSL_CERT_FILE="$TLS_DIR/ca-bundle.pem" uv run python -m app.main
```

El `subjectAltName` es obligatorio: `httpx` valida el nombre, no solo el CN.
Un certificado sin SAN para `127.0.0.1` falla aunque se confíe en la CA.

## Seguridad

- El certificado es autocertificado, válido un día y solo para `127.0.0.1` /
  `localhost`. No tiene valor fuera de esta prueba.
- `hook.key` es una clave privada y `ca-bundle.pem` convierte esa clave en una
  autoridad de confianza. **No se versionan**: se generan en `/tmp` y el
  directorio del repo solo contiene el código y este documento.
- Si algún día se suben por accidente, borrarlos no basta: siguen en el
  historial de git. Hay que rotar el certificado y reescribir el historial.
- No hagas `verify=False` en el cliente para evitar el error de certificado:
  eso desactivaría la verificación TLS de todos los clientes del harness.

## Comprobación rápida

Con el servidor levantado:

```bash
curl -sk -X POST https://127.0.0.1:52253/context -d '{}'
curl -sk -X POST https://127.0.0.1:52253/deny -d '{}'
```

En la TUI, escribe un prompt y verás el contexto adicional; pide ejecutar
`ls` y el hook con `if: bash:ls *` bloqueará la tool. `Ctrl+C` en el servidor
restaura tu `.harness/hooks.json` original.
