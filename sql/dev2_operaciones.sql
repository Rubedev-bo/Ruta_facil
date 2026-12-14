-- Ejecutar como propietario de las tablas en la base local.
-- No borra tablas ni registros. Los datos nuevos son obligatorios en la API;
-- se dejan NULL en las solicitudes antiguas para no inventar clientes.
BEGIN;
ALTER TABLE solicitudes ADD COLUMN IF NOT EXISTS cliente_nombre VARCHAR(150);
ALTER TABLE solicitudes ADD COLUMN IF NOT EXISTS cliente_telefono VARCHAR(40);
ALTER TABLE solicitudes ADD COLUMN IF NOT EXISTS observaciones TEXT;
ALTER TABLE servicios ADD COLUMN IF NOT EXISTS duracion_estimada_min NUMERIC(10,1) NOT NULL DEFAULT 0;
ALTER TABLE servicios ADD COLUMN IF NOT EXISTS odometro_inicial NUMERIC(12,2);
ALTER TABLE servicios ADD COLUMN IF NOT EXISTS odometro_final NUMERIC(12,2);
ALTER TABLE solicitudes ALTER COLUMN estado SET DEFAULT 'Pendiente';
ALTER TABLE servicios ALTER COLUMN estado SET DEFAULT 'Asignado';
-- Se conservan los estados históricos; la API los traduce y las nuevas
-- operaciones guardan los estados requeridos por RN-05.
COMMIT;
