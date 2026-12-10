"""Exportar e importar configuración del Agent Harness.

Crea un archivo comprimido (.tar.gz) con la configuración segura del
Harness (sin `.env` ni datos sensibles como sesiones, memoria o logs) y
permite restaurarla en otro directorio.
"""

import tarfile
from pathlib import Path

_SKIP_NAMES = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "htmlcov",
    "node_modules",
    ".DS_Store",
}

# Configuración permitida (rutas relativas al directorio fuente).
# Nunca se exportan secretos (.env) ni datos sensibles (sesiones, memoria, logs).
_ALLOWED_TOP_LEVEL = {
    "mcp_config.json",
    "pricing_config.json",
    "pricing.json",
}

_ALLOWED_HARNESS_FILES = {
    "hooks.json",
    "permissions.json",
}

_ALLOWED_HARNESS_DIRS = {
    "hooks",
}

_SENSITIVE_NAMES = {".env"}
_SENSITIVE_PREFIXES = (".env.",)
_SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx")


def _is_sensitive_name(name: str) -> bool:
    return (
        name in _SENSITIVE_NAMES
        or name.startswith(_SENSITIVE_PREFIXES)
        or name.endswith(_SENSITIVE_SUFFIXES)
    )


def _iter_config_paths(source_dir: Path) -> list[Path]:
    """Devuelve rutas de configuración permitidas que existen en source_dir."""
    selected: list[Path] = []

    for name in sorted(_ALLOWED_TOP_LEVEL):
        path = source_dir / name
        if path.exists() and not _is_sensitive_name(path.name):
            selected.append(path)

    harness_dir = source_dir / ".harness"
    if not harness_dir.exists():
        return selected

    for name in sorted(_ALLOWED_HARNESS_FILES):
        path = harness_dir / name
        if path.exists() and not _is_sensitive_name(path.name):
            selected.append(path)

    for name in sorted(_ALLOWED_HARNESS_DIRS):
        path = harness_dir / name
        if not path.exists():
            continue
        if path.is_file():
            if not _is_sensitive_name(path.name):
                selected.append(path)
            continue
        for item in sorted(path.rglob("*")):
            if any(part in _SKIP_NAMES for part in item.parts):
                continue
            if item.is_file() and not _is_sensitive_name(item.name):
                selected.append(item)

    return selected


def _is_safe_member(member: tarfile.TarInfo, dest: Path) -> bool:
    """Rechaza rutas que escapen del destino o tipos de entrada inseguros."""
    name = member.name
    if not name or name.startswith("/") or name.startswith("\\"):
        return False
    # Normaliza y comprueba que quede dentro de dest.
    target = (dest / name).resolve()
    try:
        target.relative_to(dest.resolve())
    except ValueError:
        return False
    # No permitimos enlaces ni dispositivos especiales.
    if member.ischr() or member.isblk() or member.isfifo():
        return False
    if member.islnk() or member.issym():
        link = Path(member.linkname)
        if link.is_absolute():
            return False
        link_target = (target.parent / link).resolve()
        try:
            link_target.relative_to(dest.resolve())
        except ValueError:
            return False
    return True


def export_harness(source_dir: Path | str, output_archive: Path | str) -> Path:
    """Exporta la configuración segura del Harness a un archivo .tar.gz.

    Solo incluye archivos de configuración permitidos (MCP, pricing, hooks y
    permisos). Nunca incluye `.env` ni datos sensibles (sesiones, memoria,
    logs, cachés o adjuntos).

    Args:
        source_dir: Directorio raíz del proyecto.
        output_archive: Ruta del archivo .tar.gz a crear.

    Returns:
        Ruta del archivo creado.
    """
    source_dir = Path(source_dir).resolve()
    output_archive = Path(output_archive).resolve()

    if not source_dir.exists():
        raise FileNotFoundError(f"El directorio fuente no existe: {source_dir}")

    output_archive.parent.mkdir(parents=True, exist_ok=True)

    with tarfile.open(output_archive, "w:gz") as tar:
        for item in _iter_config_paths(source_dir):
            arcname = item.relative_to(source_dir)
            tar.add(item, arcname=str(arcname))

    return output_archive


def import_harness(input_archive: Path | str, restore_dir: Path | str) -> Path:
    """Importa un archivo .tar.gz exportado del Harness a un directorio destino.

    Args:
        input_archive: Ruta del archivo .tar.gz a importar.
        restore_dir: Directorio destino donde extraer los archivos.

    Returns:
        Ruta del directorio donde se restauró el contenido.
    """
    input_archive = Path(input_archive).resolve()
    restore_dir = Path(restore_dir).resolve()

    if not input_archive.exists():
        raise FileNotFoundError(f"El archivo no existe: {input_archive}")

    if not tarfile.is_tarfile(input_archive):
        raise ValueError(f"El archivo no es un tarball válido: {input_archive}")

    restore_dir.mkdir(parents=True, exist_ok=True)

    with tarfile.open(input_archive, "r:gz") as tar:
        for member in tar.getmembers():
            if not _is_safe_member(member, restore_dir):
                raise ValueError(
                    f"Entrada insegura en el archivo: {member.name!r}")
        tar.extractall(restore_dir, filter="data")

    return restore_dir
