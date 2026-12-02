"""Circuit breaker para proveedores de LLM.

Evita que un proveedor caído o sobrecargado (429/503/timeout) bloquee al
agente durante minutos reintentando sin control. Tras N fallos consecutivos,
el circuit breaker se abre y rechaza las ejecuciones inmediatamente sin
consultar al proveedor. Después de un tiempo de recuperación, pasa a medio
abierto y permite una llamada de prueba; si tiene éxito, se cierra; si falla,
vuelve a abrirse.
"""

import time
from dataclasses import dataclass, field
from enum import Enum


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker con umbral de fallos y timeout de recuperación."""

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ):
        if failure_threshold < 1:
            raise ValueError("failure_threshold debe ser >= 1")
        if recovery_timeout < 0:
            raise ValueError("recovery_timeout debe ser >= 0")

        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: float | None = None

    def record_success(self) -> None:
        """Registra una ejecución exitosa y cierra el circuit breaker."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Registra una ejecución fallida y abre el circuit breaker si se alcanza el umbral."""
        self.failure_count += 1
        self.last_failure_time = time.monotonic()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    def can_execute(self) -> bool:
        """Devuelve True si se permite ejecutar una llamada al proveedor.

        - CERRADO: siempre permite.
        - ABIERTO: permite solo si ha pasado el tiempo de recuperación
          (pasa a medio abierto).
        - MEDIO ABIERTO: permite una llamada de prueba.
        """
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            if (
                self.last_failure_time is not None
                and time.monotonic() - self.last_failure_time
                >= self.recovery_timeout
            ):
                self.state = CircuitState.HALF_OPEN
                return True
            return False

        # HALF_OPEN: permitir una llamada de prueba
        return True


@dataclass
class CircuitBreakerRegistry:
    """Registro compartido de circuit breakers por nombre de proveedor.

    Como ``get_llm()`` crea una nueva instancia del proveedor en cada llamada,
    el estado del circuit breaker debe vivir fuera de la instancia para
    persistir entre llamadas al mismo proveedor.
    """

    _breakers: dict[str, CircuitBreaker] = field(default_factory=dict)

    def get_or_create(
        self,
        provider_name: str,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ) -> CircuitBreaker:
        """Devuelve el circuit breaker del proveedor, creándolo si no existe."""
        if provider_name not in self._breakers:
            self._breakers[provider_name] = CircuitBreaker(
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
            )
        return self._breakers[provider_name]

    def reset(self, provider_name: str) -> None:
        """Elimina el circuit breaker de un proveedor (para tests)."""
        self._breakers.pop(provider_name, None)


# Instancia global compartida por toda la aplicación.
circuit_breaker_registry = CircuitBreakerRegistry()
