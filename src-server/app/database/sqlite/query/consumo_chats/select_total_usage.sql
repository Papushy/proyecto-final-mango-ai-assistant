SELECT COALESCE(SUM(tokens_prompt), 0), COALESCE(SUM(tokens_respuesta), 0), COALESCE(SUM(llamadas), 0), COUNT(*)
FROM consumo_chats
