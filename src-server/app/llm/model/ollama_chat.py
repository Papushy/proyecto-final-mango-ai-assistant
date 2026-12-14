from collections.abc import Sequence

import httpx
import ollama

from app.services.data_model.chat_message import ChatMessage
from app.services.model.chat_model import ChatModel
from app.services.model.errors import ModelNotFoundError, ModelUnavailableError

CONTEXT_LENGTH = 16384
KEEP_ALIVE = "30m"


class OllamaChatModel(ChatModel):
    def __init__(self, model: str, client: ollama.Client) -> None:
        self.model = model
        self._client = client

    def chat(self, messages: Sequence[ChatMessage]) -> str:
        try:
            # El razonamiento se generaba y se descartaba; el modelo cargado evita
            # recargarlo entre mensajes.
            response = self._client.chat(
                model=self.model,
                messages=[
                    {"role": message.role, "content": message.content}
                    for message in messages
                ],
                options={"num_ctx": CONTEXT_LENGTH},
                think=False,
                keep_alive=KEEP_ALIVE,
            )
        except (
            ConnectionError,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
        ) as exc:
            raise ModelUnavailableError() from exc
        except ollama.ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(self.model) from exc
            raise
        content = response.message.content
        if content is None or not content.strip():
            raise RuntimeError("Ollama devolvió una respuesta sin contenido")
        return content
