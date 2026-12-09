# Golden set

Conjunto de preguntas con respuestas esperadas para evaluar precisión factual
sin depender del crítico. Es un archivo JSON con este formato:

```json
{
  "name": "hechos-basicos",
  "cases": [
    {
      "id": "capital-francia",
      "question": "¿Cuál es la capital de Francia?",
      "expected": ["París", "Paris"],
      "require": "any",
      "description": "Opcional: nota sobre el caso."
    }
  ]
}
```

Campos por caso:

- `id` y `question`: obligatorios, texto no vacío. Los `id` no se repiten.
- `expected`: un texto o lista de textos no vacíos.
- `match` (opcional): `contains` (por defecto), `exact` o `regex`.
- `require` (opcional): `all` (por defecto) o `any`; aplica a `contains` y `regex`.
- `ignore_case` (opcional): `true` por defecto; ignora mayúsculas y tildes en
  `contains`/`exact` y usa `IGNORECASE` en `regex`.

La comparación no es semántica: comprueba que aparezcan los fragmentos
esperados. Es deliberadamente determinista para que el resultado sea
reproducible; para evaluar redacciones abiertas, amplía `expected` con varias
alternativas y `require: any`.

## Por qué golden set (y no otras evaluaciones)

Se eligió un golden set porque el criterio de aceptación de P2.8 lo pedía de
forma explícita (preguntas de referencia con respuestas esperadas y un script
que reporte aciertos/fallos) y porque encaja con respuestas factuales
verificables:

- **Determinista y reproducible**: la comparación se hace en local, sin otro
  modelo que juzgue.
- **Offline y barato de verificar**: el informe se genera sin tocar datos
  reales; con `--provider fake` se comprueba el flujo sin consumir tokens.
- **Fácil de versionar**: el JSON vive en el repo y sirve como regresión.

Alternativas consideradas (no implementadas en esta tarea):

- **LLM-as-judge / rúbrica**: útil para respuestas abiertas o de estilo, pero
  añade coste, no determinismo y sesgo del modelo evaluador; complica la
  reproducibilidad.
- **Evaluación humana**: mayor calidad de juicio, pero lenta, costosa y no
  automatizable en CI.
- **Adversarial / red-team**: prueba robustez y seguridad (prompt injection,
  casos trampa), objetivo distinto a la precisión factual.
- **Benchmarks públicos** (p. ej. MMLU, HumanEval): buenos para comparar
  modelos en tareas estándar, pero no cubren el dominio de este harness y son
  más pesados de ejecutar.
- **Evaluación online** (A/B, feedback de usuarios, telemetría): mide calidad
  real en producción, pero requiere tráfico/uso real y no sirve como prueba
  offline previa.

Para respuestas abiertas, la extensión natural sería combinar este golden set
con una rúbrica evaluada por humano o por un LLM-as-judge, manteniendo el
golden para los casos factuales.

## Ejecutar

```bash
uv run tom eval
# o, con otro archivo/proveedor:
uv run python scripts/check_golden_set.py evals/golden_set.json \
  --provider openrouter --output .harness/eval_report.json
```

Por defecto usa `settings.LLM_PROVIDER`, que en este entorno apunta a un
proveedor real: **cada ejecución consume tokens**. Para verificar el script
sin gastar, usa `--provider fake` (todos los casos fallarán, como es esperado).

El script aísla `DATA_DIR` en un directorio temporal (no toca memorias, logs
ni cachés reales), imprime un informe por caso y devuelve:

- `0`: todos los casos aciertan.
- `1`: al menos un caso falla (o el respondedor falló).
- `2`: el golden set no es válido.

Los casos se ejecutan con el `AgentLoop` sin herramientas, con un
`ContextManager` nuevo por pregunta, para que una respuesta no contamine la
siguiente. Para evaluar sin LLM (por ejemplo en CI), se puede llamar a
`run_evaluation(golden_set, responder)` desde Python con un `responder`
asíncrono propio.
