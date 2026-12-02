-- Executado automaticamente na primeira inicialização do container do PostgreSQL.
CREATE TABLE acidentes (
    id                      BIGINT PRIMARY KEY,
    data_hora               TIMESTAMP NOT NULL,
    dia_semana              TEXT,
    dia_semana_curto        TEXT,
    hora                    SMALLINT,
    fim_de_semana           BOOLEAN,
    fase_dia                TEXT,
    uf                      CHAR(2),
    regiao                  TEXT,
    br                      INTEGER,
    rodovia                 TEXT,
    km                      NUMERIC(7,1),
    trecho                  TEXT,
    municipio               TEXT,
    latitude                DOUBLE PRECISION,
    longitude               DOUBLE PRECISION,
    causa_acidente          TEXT,
    tipo_acidente           TEXT,
    classificacao_acidente  TEXT,
    fatal                   BOOLEAN,
    sentido_via             TEXT,
    condicao_meteorologica  TEXT,
    tipo_pista              TEXT,
    tracado_via             TEXT,
    uso_solo                TEXT,
    pessoas                 INTEGER,
    mortos                  INTEGER,
    feridos_leves           INTEGER,
    feridos_graves          INTEGER,
    ilesos                  INTEGER,
    ignorados               INTEGER,
    feridos                 INTEGER,
    veiculos                INTEGER,
    regional                TEXT,
    delegacia               TEXT,
    uop                     TEXT
);

COPY acidentes FROM '/docker-entrypoint-initdb.d/acidentes.csv' WITH (FORMAT csv, HEADER true);

CREATE INDEX idx_acidentes_data_hora ON acidentes (data_hora);
CREATE INDEX idx_acidentes_uf ON acidentes (uf);
CREATE INDEX idx_acidentes_classificacao ON acidentes (classificacao_acidente);
ANALYZE acidentes;

-- Usuário somente leitura usado pelo Grafana
CREATE USER grafana_reader WITH PASSWORD 'grafana_reader';
GRANT CONNECT ON DATABASE prf TO grafana_reader;
GRANT USAGE ON SCHEMA public TO grafana_reader;
GRANT SELECT ON acidentes TO grafana_reader;
