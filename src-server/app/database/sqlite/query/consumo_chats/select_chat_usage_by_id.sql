SELECT chat_id, tokens_prompt, tokens_respuesta, llamadas, actualizado
FROM consumo_chats
WHERE chat_id = ?
