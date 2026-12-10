# Golden Set y evaluación offline

El crítico (`CriticTool`) revisa coherencia y reglas, pero no mide precisión
factual. Para eso existe `app/core/evaluation/` y el golden set de `evals/`.

## Formato

Un golden set es un JSON con `name` y `cases`. Cada caso tiene `id`, `question`
y `expected` (texto o lista de textos). Opcionalmente `match` (`contains`, por
defecto; `exact`; `regex`), `require` (`all` por defecto o `any`) e
`ignore_case` (`true` por defecto). Los `id` son únicos; las preguntas y los
textos esperados no están vacíos. Véase `evals/README.md` y el ejemplo en
`evals/golden_set.json`.

`GoldenSet.load()` valida el archivo y lanza `GoldenSetError` con un mensaje
concreto si algo no cumple el formato (incluidas las regex inválidas).

## Comparación

`check_answer(case, answer)` devuelve un `CaseResult` con el veredicto y el
motivo. No hay juicio semántico: se comprueban fragmentos, igualdad normalizada
o expresiones regulares. En `contains`/`exact` se ignoran mayúsculas y tildes
por defecto (`París` coincide con `Paris`), y en `regex` se usa `IGNORECASE`.
Esto hace el resultado reproducible y barato; para respuestas abiertas se
amplía `expected` con alternativas y `require: any`.

## Ejecución

`run_evaluation(golden_set, respond)` llama al `responder` asíncrono para cada
pregunta y devuelve un `EvaluationReport` con total, aciertos, fallos, tasa de
acierto, `ok`, `render()` para terminal y `to_dict()` para JSON. Si el
responder falla en un caso, se registra como fallo y se continúa con los demás.

## Alternativas consideradas

Se eligió golden set porque cumple el criterio de P2.8 (preguntas de referencia
+ respuestas esperadas + script que reporta aciertos/fallos) y da una señal
determinista, offline y barata de verificar para respuestas factuales.

| Alternativa | Aporta | Por qué no se eligió ahora |
|---|---|---|
| LLM-as-judge / rúbrica | Evalúa respuestas abiertas o de estilo | Coste extra, no determinismo y sesgo del evaluador; menor reproducibilidad. |
| Evaluación humana | Mejor juicio cualitativo | Lenta, costosa y no automatizable en CI. |
| Adversarial / red-team | Robustez ante prompts maliciosos o trampas | Objetivo distinto (seguridad/robustez), no precisión factual. |
| Benchmarks públicos (MMLU, HumanEval, etc.) | Comparación estándar entre modelos | No cubren el dominio del harness y son más pesados. |
| Evaluación online (A/B, feedback, telemetría) | Calidad percibida en uso real | Requiere tráfico real; no sirve como puerta offline. |

Extensión natural: mantener el golden para hechos verificables y añadir
LLM-as-judge/rúbrica para respuestas abiertas.

`scripts/check_golden_set.py` (command `uv run tom eval`) construye un
`AgentLoop` sin herramientas y un `ContextManager` nuevo por pregunta. Usa
`settings.LLM_PROVIDER` salvo `--provider`; en este entorno eso significa un
proveedor real y consumo de tokens, así que `--provider fake` es la forma de
comprobar el script sin gastar (los casos fallan, como cabe esperar). Redirige
`DATA_DIR` a un directorio temporal con `isolated_data_dir()` para no tocar
memoria, logs ni cachés reales, cierra el LLM al terminar y devuelve:

- `0` si todos los casos aciertan.
- `1` si hay fallos.
- `2` si el golden set no es válido.

La comparación ocurre **fuera del loop**: no se modifica el system prompt, no
se añaden tools y no se escribe nada en `.harness/`. Para CI se puede inyectar
un `responder` propio a `main()` o llamar directamente a `run_evaluation()`.
