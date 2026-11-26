-- Torres TDS — Tax Defense Suite
-- Esquema base (fase 0). La glosa es un solo registro con un valor por etapa:
-- así el sistema sabe qué se desvaneció, cuándo y con qué prueba.

CREATE TABLE cliente (
    id              BIGSERIAL PRIMARY KEY,
    ruc             VARCHAR(13) NOT NULL UNIQUE,
    razon_social    TEXT NOT NULL,
    tipo            TEXT,                      -- contribuyente especial, sociedad, persona natural...
    representante   TEXT,
    contador        TEXT,
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE expediente (
    id              BIGSERIAL PRIMARY KEY,
    cliente_id      BIGINT NOT NULL REFERENCES cliente(id),
    impuesto        TEXT NOT NULL,             -- Impuesto a la Renta, IVA, ISD...
    ejercicio       INTEGER NOT NULL,
    administracion  TEXT,                      -- p. ej. SRI Dirección Zonal 6
    via_procesal    TEXT,                      -- determinación, reclamo, contencioso, casación
    estado          TEXT NOT NULL DEFAULT 'ABIERTO',
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Etapas del procedimiento ecuatoriano, en orden
CREATE TABLE etapa (
    codigo          TEXT PRIMARY KEY,
    nombre          TEXT NOT NULL,
    orden           INTEGER NOT NULL
);
INSERT INTO etapa (codigo, nombre, orden) VALUES
    ('ORDEN',        'Orden de determinación',            1),
    ('REQUERIMIENTO','Requerimiento o diligencia',        2),
    ('BORRADOR',     'Acta borrador',                     3),
    ('REPAROS',      'Reparos al acta borrador',          4),
    ('ACTA_FINAL',   'Acta de determinación',             5),
    ('RECLAMO',      'Reclamo administrativo',            6),
    ('RESOLUCION',   'Resolución administrativa',         7),
    ('DEMANDA',      'Acción de impugnación',             8),
    ('SENTENCIA',    'Sentencia',                         9),
    ('CASACION',     'Casación',                         10),
    ('PAGO',         'Pago o facilidades',               11);

CREATE TABLE acto (
    id                  BIGSERIAL PRIMARY KEY,
    expediente_id       BIGINT NOT NULL REFERENCES expediente(id),
    etapa               TEXT NOT NULL REFERENCES etapa(codigo),
    numero              TEXT,
    fecha_emision       DATE,
    fecha_notificacion  DATE,
    observacion         TEXT
);

CREATE TABLE documento (
    id                  BIGSERIAL PRIMARY KEY,
    acto_id             BIGINT REFERENCES acto(id),
    nombre_archivo      TEXT NOT NULL,
    ruta_local          TEXT NOT NULL,         -- almacenamiento local cifrado; nunca en Git
    sha256              CHAR(64) NOT NULL,
    paginas_declaradas  INTEGER,               -- «página X de N»
    paginas_reales      INTEGER,
    paginas_faltantes   TEXT,                  -- rangos, p. ej. '38-44,89-94'
    paginas_duplicadas  TEXT,
    cargado_en          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE pagina_ocr (
    documento_id    BIGINT NOT NULL REFERENCES documento(id),
    pagina_pdf      INTEGER NOT NULL,
    pagina_acto     INTEGER,
    texto           TEXT,
    PRIMARY KEY (documento_id, pagina_pdf)
);

CREATE TABLE plazo (
    id              BIGSERIAL PRIMARY KEY,
    acto_id         BIGINT NOT NULL REFERENCES acto(id),
    tipo            TEXT NOT NULL,             -- reparos, reclamo, demanda, requerimiento...
    dias_habiles    INTEGER,
    inicio          DATE NOT NULL,
    vencimiento     DATE NOT NULL,
    responsable     TEXT,
    cumplido_en     DATE
);

CREATE TABLE feriado (
    fecha           DATE NOT NULL,
    ambito          TEXT NOT NULL DEFAULT 'NACIONAL',   -- NACIONAL o el cantón
    descripcion     TEXT,
    PRIMARY KEY (fecha, ambito)
);

CREATE TABLE glosa (
    id              BIGSERIAL PRIMARY KEY,
    expediente_id   BIGINT NOT NULL REFERENCES expediente(id),
    casilla         TEXT,
    seccion         TEXT,
    concepto        TEXT NOT NULL,
    causal          TEXT,                      -- bancarización, imputación a ingresos, no relacionado...
    base_legal      TEXT,
    afecta          TEXT NOT NULL              -- CONCILIACION, RESULTADOS, RECLASIFICACION, CREDITO
);

CREATE TABLE glosa_valor (
    glosa_id        BIGINT NOT NULL REFERENCES glosa(id),
    acto_id         BIGINT NOT NULL REFERENCES acto(id),
    monto           NUMERIC(18,2),             -- NULL = no consta (p. ej. página faltante)
    cuadro          TEXT,
    pagina          TEXT,
    PRIMARY KEY (glosa_id, acto_id)
);

CREATE TABLE prueba (
    id              BIGSERIAL PRIMARY KEY,
    expediente_id   BIGINT NOT NULL REFERENCES expediente(id),
    descripcion     TEXT NOT NULL,
    tipo            TEXT,
    folios          TEXT,
    tramite_entrega TEXT,
    fecha_entrega   DATE,
    documento_id    BIGINT REFERENCES documento(id)
);

CREATE TABLE glosa_prueba (
    glosa_id        BIGINT NOT NULL REFERENCES glosa(id),
    prueba_id       BIGINT NOT NULL REFERENCES prueba(id),
    PRIMARY KEY (glosa_id, prueba_id)
);

CREATE TABLE decision (
    id              BIGSERIAL PRIMARY KEY,
    glosa_id        BIGINT NOT NULL REFERENCES glosa(id),
    postura         TEXT NOT NULL,             -- ACEPTA, IMPUGNA, PARCIAL, POR_DEFINIR
    fundamento      TEXT,
    decidido_por    TEXT NOT NULL,
    aprobado_cliente BOOLEAN NOT NULL DEFAULT false,
    decidido_en     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE tarea (
    id              BIGSERIAL PRIMARY KEY,
    expediente_id   BIGINT NOT NULL REFERENCES expediente(id),
    glosa_id        BIGINT REFERENCES glosa(id),
    descripcion     TEXT NOT NULL,
    responsable     TEXT,
    vence           DATE,
    hecha_en        DATE
);

CREATE TABLE pago (
    id              BIGSERIAL PRIMARY KEY,
    expediente_id   BIGINT NOT NULL REFERENCES expediente(id),
    fecha           DATE NOT NULL,
    impuesto        NUMERIC(18,2),
    intereses       NUMERIC(18,2),
    recargos        NUMERIC(18,2),
    remision        TEXT
);

CREATE TABLE registro_cambio (
    id              BIGSERIAL PRIMARY KEY,
    tabla           TEXT NOT NULL,
    registro_id     BIGINT NOT NULL,
    campo           TEXT,
    valor_anterior  TEXT,
    valor_nuevo     TEXT,
    usuario         TEXT NOT NULL,
    cambiado_en     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Estado de cada glosa entre dos etapas (p. ej. BORRADOR -> ACTA_FINAL)
CREATE VIEW glosa_estado AS
SELECT g.id AS glosa_id, g.expediente_id, g.concepto, g.causal, g.afecta,
       vb.monto AS valor_borrador, vf.monto AS valor_final,
       CASE
         WHEN vf.monto IS NULL THEN 'POR_CONFIRMAR'
         WHEN COALESCE(vb.monto,0) = 0 AND vf.monto = 0 THEN 'RECLASIFICACION'
         WHEN vf.monto = 0 THEN 'DESVANECIDA'
         WHEN vf.monto < vb.monto THEN 'REDUCIDA'
         ELSE 'RATIFICADA'
       END AS estado
FROM glosa g
LEFT JOIN acto ab ON ab.expediente_id = g.expediente_id AND ab.etapa = 'BORRADOR'
LEFT JOIN acto af ON af.expediente_id = g.expediente_id AND af.etapa = 'ACTA_FINAL'
LEFT JOIN glosa_valor vb ON vb.glosa_id = g.id AND vb.acto_id = ab.id
LEFT JOIN glosa_valor vf ON vf.glosa_id = g.id AND vf.acto_id = af.id;
