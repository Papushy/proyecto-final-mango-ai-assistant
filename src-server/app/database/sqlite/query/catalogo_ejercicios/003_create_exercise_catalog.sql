CREATE TABLE catalogo_ejercicios (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,
    grupo_principal TEXT NOT NULL CHECK (grupo_principal IN ('pecho', 'espalda', 'hombros', 'biceps', 'triceps', 'antebrazos', 'abdomen', 'lumbar', 'gluteos', 'cuadriceps', 'isquiotibiales', 'aductores', 'gemelos')),
    material TEXT NOT NULL CHECK (material IN ('peso_corporal', 'mancuernas', 'barra', 'kettlebell', 'maquina', 'polea', 'banda_elastica')),
    nivel TEXT NOT NULL CHECK (nivel IN ('principiante', 'intermedio', 'avanzado')),
    instrucciones TEXT NOT NULL
);

CREATE TABLE catalogo_grupos_secundarios (
    ejercicio_id INTEGER NOT NULL REFERENCES catalogo_ejercicios(id) ON DELETE CASCADE,
    grupo TEXT NOT NULL CHECK (grupo IN ('pecho', 'espalda', 'hombros', 'biceps', 'triceps', 'antebrazos', 'abdomen', 'lumbar', 'gluteos', 'cuadriceps', 'isquiotibiales', 'aductores', 'gemelos')),
    PRIMARY KEY (ejercicio_id, grupo)
);

CREATE TABLE catalogo_articulaciones (
    ejercicio_id INTEGER NOT NULL REFERENCES catalogo_ejercicios(id) ON DELETE CASCADE,
    articulacion TEXT NOT NULL CHECK (articulacion IN ('hombro', 'codo', 'muneca', 'columna', 'cadera', 'rodilla', 'tobillo')),
    PRIMARY KEY (ejercicio_id, articulacion)
);
