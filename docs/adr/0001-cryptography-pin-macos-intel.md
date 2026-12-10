# ADR 0001: Fijar `cryptography==48.0.0` en uvx para macOS Intel

- **Estado:** Aceptada
- **Fecha:** 2026-12-10 (documentada)

## Contexto

Los servidores MCP declarados con `uvx` se lanzan mediante
`scripts/uvx_mcp_wrapper.sh`. En macOS Intel (`x86_64`) las versiones de
`cryptography >= 49` no publican wheel compatible y `uvx` intenta compilar el
paquete desde el sdist. Esa compilación tarda ~40 segundos en un entorno nuevo,
lo que agotaba `MCP_CONNECT_TIMEOUT` durante el handshake MCP y hacía que el
arranque de la TUI tardara más de un minuto o fallara la conexión.

La dependencia viene de forma transitiva (`pyjwt` exige `cryptography>=3.4`,
usada por el stack MCP).

## Decisión

En `scripts/uvx_mcp_wrapper.sh`, cuando el sistema es macOS Intel, se ejecuta
`uvx --with "cryptography==48.0.0" ...`. La versión 48.0.0 es la última con
wheel `universal2` compatible y satisface la restricción `>=3.4` de `pyjwt`.
En otras plataformas se usa `uvx` normal.

## Alternativas consideradas

- **No fijar versión y dejar que `uvx` resuelva**: simple, pero en Intel rompe
  el arranque por compilación lenta/timeout.
- **Subir `MCP_CONNECT_TIMEOUT`**: oculta el síntoma, pero el arranque sigue
  siendo lento y la compilación puede fallar por toolchain local.
- **Instalar toolchain Rust/C y compilar siempre**: frágil, dependiente de la
  máquina y lento.
- **Fijar la versión en todos los entornos**: evita la compilación en Intel,
  pero congela una dependencia de seguridad también donde no hace falta.
- **Usar un entorno persistente en vez de `uvx` efímero**: reduce
  recompilaciones, pero cambia el modelo de ejecución MCP y su aislamiento.

## Consecuencias

- Positivas: arranque MCP fiable en macOS Intel; no se toca el comportamiento en
  Apple Silicon/Linux; el wrapper queda como único punto de ajuste.
- Negativas: hay que revisar el pin cuando cambie el soporte de wheels o la
  restricción de `pyjwt`/MCP; 48.0.0 no recibe mejoras de versiones posteriores
  en ese entorno.
- Seguimiento: si `cryptography >= 49` vuelve a publicar wheel para Intel o se
  abandona ese soporte, eliminar el pin.