CREATE TABLE ejercicios_nuevos (
    id INTEGER PRIMARY KEY,
    rutina_id INTEGER NOT NULL REFERENCES rutinas(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    series INTEGER,
    repeticiones INTEGER,
    peso_kg REAL,
    orden INTEGER NOT NULL
);
INSERT INTO ejercicios_nuevos SELECT id, rutina_id, nombre, series, repeticiones, peso_kg, orden FROM ejercicios;
DROP TABLE ejercicios;
ALTER TABLE ejercicios_nuevos RENAME TO ejercicios;
