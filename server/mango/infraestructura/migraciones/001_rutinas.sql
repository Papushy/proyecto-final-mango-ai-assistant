CREATE TABLE rutinas (
    id INTEGER PRIMARY KEY,
    dia TEXT NOT NULL UNIQUE
        CHECK (dia IN ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')),
    nombre TEXT NOT NULL CHECK (length(trim(nombre)) > 0)
);

CREATE TABLE ejercicios (
    id INTEGER PRIMARY KEY,
    rutina_id INTEGER NOT NULL REFERENCES rutinas(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    series INTEGER NOT NULL CHECK (series > 0),
    repeticiones INTEGER NOT NULL CHECK (repeticiones > 0),
    peso_kg REAL CHECK (peso_kg IS NULL OR peso_kg > 0),
    orden INTEGER NOT NULL,
    UNIQUE (rutina_id, orden)
);
