"""Barra interactiva para responder peticiones de permiso sin copiar IDs."""

from textual import events
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

from app.core.harness.permissions import PermissionBroker, PermissionRequest

_ANSWERS = {"y": "once", "a": "always", "n": "reject"}


class PermissionBar(Widget):
    """Muestra la cola de permisos y responde con el teclado.

    El foco no bloquea al agente: la respuesta va directa al `PermissionBroker`,
    igual que la de `/permissions reply`. `↑`/`↓` eligen la petición y
    `y`/`a`/`n` responden `once`/`always`/`reject`.
    """

    can_focus = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected = 0

    def compose(self) -> ComposeResult:
        yield Static("", id="permission-bar-text")

    @property
    def broker(self) -> PermissionBroker | None:
        return getattr(self.app, "permission_broker", None)

    @property
    def requests(self) -> list[PermissionRequest]:
        broker = self.broker
        return broker.list_pending() if broker else []

    async def on_mount(self) -> None:
        await self.refresh_requests()

    async def refresh_requests(self) -> None:
        requests = self.requests
        if self.selected >= len(requests):
            self.selected = max(len(requests) - 1, 0)

        label = self.query_one("#permission-bar-text", Static)
        if not requests:
            self.display = False
            label.update("")
            return

        self.display = True
        request = requests[self.selected]
        position = f"{self.selected + 1}/{len(requests)}"
        diff = ""
        if request.diff_text:
            diff = f" · diff: {request.diff_text.splitlines()[0][:90]}"
        label.update(
            f"🔐 {position} · {request.session_id} · "
            f"{request.tool_name}: {request.signature}{diff}\n"
            "   ↑/↓ elegir · y: once · a: always · n: reject · Ctrl+P enfoca"
        )

    async def on_key(self, event: events.Key) -> None:
        requests = self.requests
        if not requests:
            return

        if event.key in ("up", "down"):
            step = -1 if event.key == "up" else 1
            self.selected = (self.selected + step) % len(requests)
            await self.refresh_requests()
        elif event.key in _ANSWERS:
            request = requests[min(self.selected, len(requests) - 1)]
            self.broker.reply(request.request_id, _ANSWERS[event.key])
            # El broker retira la petición cuando el worker reanuda; refrescar
            # después evita mostrar una fila ya respondida.
            self.app.call_later(self._after_reply)
        else:
            return

        event.prevent_default()
        event.stop()

    async def _after_reply(self) -> None:
        await self.refresh_requests()
        await self.app._refresh_debug_list()
        if not self.requests:
            self.app.query_one("#input-box").focus()
