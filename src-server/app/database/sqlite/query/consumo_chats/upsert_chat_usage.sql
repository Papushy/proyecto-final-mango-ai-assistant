INSERT INTO consumo_chats (chat_id, tokens_prompt, tokens_respuesta, llamadas, actualizado)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT (chat_id) DO UPDATE SET
    tokens_prompt = tokens_prompt + excluded.tokens_prompt,
    tokens_respuesta = tokens_respuesta + excluded.tokens_respuesta,
    llamadas = llamadas + excluded.llamadas,
    actualizado = excluded.actualizado
