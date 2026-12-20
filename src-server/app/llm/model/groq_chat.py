import json
import re
from collections import deque
from collections.abc import Sequence
from typing import Any

import httpx

from app.services.data_model.chat_message import ChatMessage, ToolCall
from app.services.data_model.model_reply import ModelReply, ToolDefinition
from app.services.model.chat_model import ChatModel
from app.services.model.errors import (
    ModelNotFoundError,
    ModelTimeoutError,
    ModelUnauthorizedError,
    ModelUnavailableError,
    RateLimitedError,
)

CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
# Incluye los tokens de razonamiento del modelo.
MAX_RESPONSE_TOKENS = 2048
# Segundos que se espera cada llamada al modelo.
TIMEOUT_SECONDS = 60


class GroqChatModel(ChatModel):
    def __init__(self, model: str, api_key: str, client: httpx.Client) -> None:
        self.model = model
        self._api_key = api_key
        self._client = client

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelReply:
        if not self._api_key:
            raise ModelUnauthorizedError()
        body: dict[str, Any] = {
            "model": self.model,
            "messages": _to_groq_messages(messages),
            "max_completion_tokens": MAX_RESPONSE_TOKENS,
        }
        # Los modelos gpt-oss razonan: lo mínimo y sin devolverlo.
        if self.model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"
            body["include_reasoning"] = False
        # Sin funciones no se pasa `tools`.
        if tools:
            body["tools"] = [_to_groq_tool(tool) for tool in tools]
        try:
            response = self._client.post(
                CHAT_URL,
                json=body,
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
        except httpx.TimeoutException as exc:
            raise ModelTimeoutError() from exc
        except (httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            raise ModelUnavailableError() from exc
        self._check_status(response)
        return _to_reply(response)

    def _check_status(self, response: httpx.Response) -> None:
        # El cuerpo del error puede llevar la salida del modelo: no se copia,
        # para que no llegue al registro. Solo su código, si es una palabra.
        status = response.status_code
        if status == 200:
            return
        if status in (401, 403):
            raise ModelUnauthorizedError()
        if status == 404:
            raise ModelNotFoundError(self.model)
        # 413: la petición no cabe en los tokens por minuto de la cuenta.
        if status in (413, 429):
            raise RateLimitedError()
        if status >= 500:
            raise ModelUnavailableError()
        raise RuntimeError(f"Groq respondió {status}{_error_code(response)}")


def _error_code(response: httpx.Response) -> str:
    try:
        code = response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return ""
    if isinstance(code, str) and re.fullmatch(r"[a-z_]{1,40}", code):
        return f" ({code})"
    return ""


def _to_reply(response: httpx.Response) -> ModelReply:
    try:
        message = response.json()["choices"][0]["message"]
        content = message.get("content") or ""
        tool_calls = tuple(
            _to_tool_call(call) for call in message.get("tool_calls") or ()
        )
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise RuntimeError("Groq devolvió una respuesta no válida") from None
    if not tool_calls and not content.strip():
        raise RuntimeError("Groq devolvió una respuesta sin contenido")
    return ModelReply(content, tool_calls)


def _to_tool_call(call: dict[str, Any]) -> ToolCall:
    function = call["function"]
    arguments = json.loads(function.get("arguments") or "{}")
    if not isinstance(arguments, dict):
        raise TypeError("argumentos")
    return ToolCall(function["name"], arguments)


def _to_groq_messages(messages: Sequence[ChatMessage]) -> list[dict[str, Any]]:
    # Groq une cada resultado con su llamada por un id. Los resultados van en
    # el mismo orden que las llamadas.
    pending: deque[str] = deque()
    result = []
    count = 0
    for message in messages:
        item: dict[str, Any] = {"role": message.role, "content": message.content}
        if message.tool_calls:
            item["tool_calls"] = []
            for call in message.tool_calls:
                count += 1
                call_id = f"call_{count}"
                pending.append(call_id)
                item["tool_calls"].append(
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(
                                dict(call.arguments), ensure_ascii=False
                            ),
                        },
                    }
                )
        if message.role == "tool":
            item["tool_call_id"] = pending.popleft()
        result.append(item)
    return result


def _to_groq_tool(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }
