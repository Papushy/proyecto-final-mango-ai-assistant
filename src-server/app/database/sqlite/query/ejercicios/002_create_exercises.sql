CREATE TABLE ejercicios (
    id INTEGER PRIMARY KEY,
    rutina_id INTEGER NOT NULL REFERENCES rutinas(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    series INTEGER NOT NULL,
    repeticiones INTEGER NOT NULL,
    peso_kg REAL,
    orden INTEGER NOT NULL
);
