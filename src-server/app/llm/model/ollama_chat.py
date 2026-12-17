from collections.abc import Sequence
from typing import Any

import httpx
import ollama

from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply, ToolDefinition
from app.services.model.chat_model import ChatModel
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnavailableError,
    ModelWithoutToolsError,
)

CONTEXT_LENGTH = 16384
KEEP_ALIVE = "30m"
MAX_RESPONSE_TOKENS = 1024
# Segundos que se espera cada llamada al modelo.
TIMEOUT_SECONDS = 180


class OllamaChatModel(ChatModel):
    def __init__(self, model: str, client: ollama.Client) -> None:
        self.model = model
        self._client = client

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelReply:
        # Sin funciones no se pasa `tools`.
        tool_arguments: dict[str, Any] = {}
        if tools:
            tool_arguments["tools"] = [_to_ollama_tool(tool) for tool in tools]
        try:
            # El razonamiento se generaba y se descartaba; el modelo cargado evita
            # recargarlo entre mensajes.
            response = self._client.chat(
                model=self.model,
                messages=[_to_ollama_message(message) for message in messages],
                options={
                    "num_ctx": CONTEXT_LENGTH,
                    "num_predict": MAX_RESPONSE_TOKENS,
                },
                think=False,
                keep_alive=KEEP_ALIVE,
                **tool_arguments,
            )
        except httpx.TimeoutException as exc:
            raise ModelTimeoutError() from exc
        except (
            ConnectionError,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
        ) as exc:
            raise ModelUnavailableError() from exc
        except ollama.ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(self.model) from exc
            # El texto de Ollama puede llevar la salida del modelo: ni se copia
            # ni se encadena, para que no llegue al registro.
            if exc.status_code == 400 and "does not support tools" in exc.error:
                raise ModelWithoutToolsError(self.model) from None
            raise RuntimeError(f"Ollama respondió {exc.status_code}") from None
        tool_calls = tuple(
            ToolCall(call.function.name, call.function.arguments)
            for call in response.message.tool_calls or ()
        )
        content = response.message.content or ""
        if not tool_calls and not content.strip():
            raise RuntimeError("Ollama devolvió una respuesta sin contenido")
        return ModelReply(content, tool_calls)


def _to_ollama_message(message: ChatMessage) -> dict[str, Any]:
    ollama_message: dict[str, Any] = {
        "role": message.role,
        "content": message.content,
    }
    if message.tool_calls:
        ollama_message["tool_calls"] = [
            {"function": {"name": call.name, "arguments": call.arguments}}
            for call in message.tool_calls
        ]
    if message.tool_name is not None:
        ollama_message["tool_name"] = message.tool_name
    return ollama_message


def _to_ollama_tool(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }
