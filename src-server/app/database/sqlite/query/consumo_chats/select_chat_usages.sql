SELECT chat_id, tokens_prompt, tokens_respuesta, llamadas, actualizado
FROM consumo_chats
ORDER BY actualizado DESC, chat_id
