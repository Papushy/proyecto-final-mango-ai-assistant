CREATE TABLE consumo_chats (
    chat_id TEXT PRIMARY KEY,
    tokens_prompt INTEGER NOT NULL DEFAULT 0 CHECK (tokens_prompt >= 0),
    tokens_respuesta INTEGER NOT NULL DEFAULT 0 CHECK (tokens_respuesta >= 0),
    llamadas INTEGER NOT NULL DEFAULT 0 CHECK (llamadas >= 0),
    actualizado TEXT NOT NULL
);
