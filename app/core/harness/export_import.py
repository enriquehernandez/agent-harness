"""Exportar e importar toda la configuración y datos del Agent Harness.

Permite crear un archivo comprimido (.tar.gz) con todos los artefactos del
Harness (configuración, permisos, sesiones, memoria, caché de precios, hooks,
logs, etc.) y restaurarlos en otro directorio.
"""

import tarfile
from pathlib import Path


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
        raise FileNotFoundError(f"El archivo de archivo no existe: {input_archive}")

    if not tarfile.is_tarfile(input_archive):
        raise ValueError(f"El archivo no es un tarball válido: {input_archive}")

    restore_dir.mkdir(parents=True, exist_ok=True)

    with tarfile.open(input_archive, "r:gz") as tar:
        tar.extractall(restore_dir)

    return restore_dir