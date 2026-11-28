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

El modo por defecto es HTTPS. El script genera por sí solo el certificado, la
clave y el bundle de CA en `$TMPDIR/harness-hook-tls/`, fuera del repo. La ruta
es fija: el material se reutiliza mientras el certificado siga vigente, de modo
que reiniciar el servidor no invalida la confianza de una TUI ya arrancada.

**No hay que configurar la TUI a mano.** El script instala el JSON con las URLs
`https` y un campo `ca_file` en cada hook apuntando a su propio bundle.
`HookManager` lo pasa como `verify` a `httpx` solo en ese hook, sin desactivar
la verificación TLS. Basta con arrancar la TUI normalmente:

```bash
uv run python -m app.main
```

`HOOK_TLS_CA_FILE` sigue existiendo como alternativa global para configuraciones
escritas a mano; `SSL_CERT_FILE=...` también funciona si se exporta antes de
arrancar la TUI, pero afecta a todos los clientes HTTPS del proceso. Sin ninguna
de las tres, un certificado autocertificado produce `CERTIFICATE_VERIFY_FAILED`.
El bundle combina las CA de `certifi` con el certificado local, por lo que no se
pierde la confianza en el resto de sitios HTTPS.

El esquema de la URL debe coincidir con el servidor: si cambias `https` por
`http` en el JSON sin cambiar el modo del servidor, el hook falla con
`ReadError`. Para usar HTTP plano sin certificado, levanta el servidor así:

```bash
uv run python server/test_hook_types.py --http
```

Instala las mismas rutas con esquema `http://` y la TUI arranca sin variables
de entorno. Así se comprueba que el loader acepta ambos esquemas; el modo HTTPS
es el que ejercita la verificación del certificado.

## Crear el certificado a mano

El paso es opcional: el script ya lo hace con `cryptography`. Si necesitas
hacerlo con `openssl`, genera el material en un directorio temporal (nunca
dentro del repo):

```bash
TLS_DIR="${TMPDIR:-/tmp}/harness-hook-tls"
mkdir -p "$TLS_DIR"

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$TLS_DIR/hook.key" \
  -out "$TLS_DIR/hook.crt" \
  -days 1 \
  -subj "/CN=127.0.0.1" \
  -addext "subjectAltName=IP:127.0.0.1,DNS:localhost"

cat "$(uv run python -c 'import certifi; print(certifi.where())')" \
  "$TLS_DIR/hook.crt" > "$TLS_DIR/ca-bundle.pem"
```

Añade esa ruta como `ca_file` en cada hook `https` de `.harness/hooks.json`:

```json
{"type": "http", "url": "https://127.0.0.1:52253/context",
 "ca_file": "/tmp/harness-hook-tls/ca-bundle.pem"}
```

O, si no quieres tocar el JSON, arranca la TUI con la alternativa global:

```bash
HOOK_TLS_CA_FILE="$TLS_DIR/ca-bundle.pem" uv run python -m app.main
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

## Puerto ocupado

Si ya hay un servidor escuchando en el puerto del JSON, el script no muestra un
traceback sino un mensaje como:

```
error: no se puede escuchar en 127.0.0.1:52253 (Address already in use). ...
```

Para liberarlo:

```bash
lsof -nP -iTCP:52253 -sTCP:LISTEN
kill -TERM <PID>
```

También puedes dejar el otro servidor intacto y usar `uv run python
server/test_hook_types.py --port 65044`, ajustando las URLs del JSON a ese
puerto. El script restaura el JSON original al salir con Ctrl+C o `kill -TERM`;
un `kill -9` no da tiempo a restaurarlo y habrá que recuperarlo con git.

## Comprobación rápida

Con el servidor levantado:

```bash
curl --cacert "${TMPDIR:-/tmp}/harness-hook-tls/ca-bundle.pem" \
  -X POST https://127.0.0.1:52253/context -d '{}'
curl --cacert "${TMPDIR:-/tmp}/harness-hook-tls/ca-bundle.pem" \
  -X POST https://127.0.0.1:52253/deny -d '{}'
```

En la TUI, escribe un prompt y verás el contexto adicional; pide ejecutar
`ls` y el hook con `if: bash:ls *` bloqueará la tool. `Ctrl+C` en el servidor
restaura tu `.harness/hooks.json` original.
