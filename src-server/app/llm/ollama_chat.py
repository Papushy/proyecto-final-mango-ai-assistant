from collections.abc import Sequence

import ollama

from app.services.chat import (
    ChatMessage,
    ChatModel,
    ModelNotFoundError,
    ModelUnavailableError,
)


class OllamaChatModel(ChatModel):
    def __init__(self, model: str, client: ollama.Client) -> None:
        self.model = model
        self._client = client

    def chat(self, messages: Sequence[ChatMessage]) -> str:
        try:
            response = self._client.chat(
                model=self.model,
                messages=[
                    {"role": message.role, "content": message.content}
                    for message in messages
                ],
            )
        except ConnectionError as exc:
            raise ModelUnavailableError() from exc
        except ollama.ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(self.model) from exc
            raise
        return response.message.content
