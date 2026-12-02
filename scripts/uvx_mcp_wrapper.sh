#!/bin/bash
# Lanzador común para los servidores MCP instalados con uvx.
#
# En macOS Intel (x86_64) no existen wheels de cryptography >= 49: uvx la
# compilaría desde el sdist (~40 s) en cada entorno nuevo y el handshake MCP
# agotaría MCP_CONNECT_TIMEOUT, alargando el arranque de la TUI más de un
# minuto. 48.0.0 es la última versión con wheel universal2 y cumple el
# cryptography>=3.4 que exige pyjwt, dependencia de mcp.
if [ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "x86_64" ]; then
  exec uvx --with "cryptography==48.0.0" "$@"
fi

exec uvx "$@"
