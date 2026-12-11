CREATE TABLE rutinas (
    id INTEGER PRIMARY KEY,
    dia TEXT NOT NULL UNIQUE CHECK (dia IN ('lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo')),
    nombre TEXT NOT NULL
);
