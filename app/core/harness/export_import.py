"""Exportar e importar toda la configuración y datos del Agent Harness.

Permite crear un archivo comprimido (.tar.gz) con todos los artefactos del
Harness (configuración, permisos, sesiones, memoria, caché de precios, hooks,
logs, etc.) y restaurarlos en otro directorio.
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
    """Exporta toda la configuración y datos del Harness a un archivo .tar.gz.

    Args:
        source_dir: Directorio raíz del proyecto (contiene .harness/, mcp_config.json,
            pricing_config.json, pricing.json, .env, etc.).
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
        for item in sorted(source_dir.iterdir()):
            if item.name in _SKIP_NAMES:
                continue
            # Añadir cada elemento con su ruta relativa al directorio fuente
            tar.add(item, arcname=item.name)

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
