"""Pré-processamento do datatran2025.csv (PRF) para carga no PostgreSQL.

Uso:
    python preprocessamento.py dados_brutos/datatran2025.csv db/acidentes.csv
"""
import sys
import unicodedata

import numpy as np
import pandas as pd

ENTRADA = sys.argv[1] if len(sys.argv) > 1 else "dados_brutos/datatran2025.csv"
SAIDA = sys.argv[2] if len(sys.argv) > 2 else "db/acidentes.csv"

REGIAO = {
    "AC": "Norte", "AP": "Norte", "AM": "Norte", "PA": "Norte", "RO": "Norte", "RR": "Norte", "TO": "Norte",
    "AL": "Nordeste", "BA": "Nordeste", "CE": "Nordeste", "MA": "Nordeste", "PB": "Nordeste",
    "PE": "Nordeste", "PI": "Nordeste", "RN": "Nordeste", "SE": "Nordeste",
    "DF": "Centro-Oeste", "GO": "Centro-Oeste", "MT": "Centro-Oeste", "MS": "Centro-Oeste",
    "ES": "Sudeste", "MG": "Sudeste", "RJ": "Sudeste", "SP": "Sudeste",
    "PR": "Sul", "RS": "Sul", "SC": "Sul",
}
DIA_CURTO = {
    "segunda-feira": "1-Seg", "terça-feira": "2-Ter", "quarta-feira": "3-Qua", "quinta-feira": "4-Qui",
    "sexta-feira": "5-Sex", "sábado": "6-Sáb", "domingo": "7-Dom",
}

df = pd.read_csv(ENTRADA, sep=";", encoding="latin-1", dtype=str, keep_default_na=False)
print(f"Lidos: {len(df)} registros x {df.shape[1]} colunas")

# Textos: tira espaços extras e normaliza para NFC
for c in df.columns:
    df[c] = df[c].map(lambda s: unicodedata.normalize("NFC", " ".join(s.split())))

dup = df["id"].duplicated().sum()
print(f"Duplicatas por id: {dup}")
df = df.drop_duplicates("id")

# Números com vírgula decimal
for c in ["km", "latitude", "longitude"]:
    df[c] = pd.to_numeric(df[c].str.replace(",", ".", regex=False), errors="coerce")
for c in ["id", "br", "pessoas", "mortos", "feridos_leves", "feridos_graves", "ilesos",
          "ignorados", "feridos", "veiculos"]:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")

# Timestamp usado pelo Grafana
df["data_hora"] = pd.to_datetime(df["data_inversa"] + " " + df["horario"], format="%Y-%m-%d %H:%M:%S")

# Coordenadas fora do Brasil viram nulas
fora = ~(df["latitude"].between(-34.0, 5.5) & df["longitude"].between(-74.0, -32.0))
print(f"Coordenadas inválidas: {int(fora.sum())}")
df.loc[fora, ["latitude", "longitude"]] = np.nan

# Categorias ausentes
df = df.rename(columns={"condicao_metereologica": "condicao_meteorologica"})
categoricas = ["classificacao_acidente", "causa_acidente", "tipo_acidente", "fase_dia", "sentido_via",
               "condicao_meteorologica", "tipo_pista", "tracado_via", "uso_solo", "regional",
               "delegacia", "uop", "municipio"]
for c in categoricas:
    vazios = df[c].isin(["", "NA", "(null)"])
    if vazios.any():
        print(f"  {c}: {int(vazios.sum())} ausentes -> 'Não informado'")
    df.loc[vazios, c] = "Não informado"

# Colunas derivadas
df["regiao"] = df["uf"].map(REGIAO)
df["hora"] = df["data_hora"].dt.hour
df["dia_semana_curto"] = df["dia_semana"].str.lower().map(DIA_CURTO)
df["fim_de_semana"] = df["dia_semana"].str.lower().isin(["sábado", "domingo"])
df["fatal"] = df["mortos"] > 0
df["rodovia"] = "BR-" + df["br"].astype(str).str.zfill(3)
faixa = (df["km"] // 10 * 10).astype("Int64")
df["trecho"] = (df["rodovia"] + "/" + df["uf"] + " km " + faixa.astype(str) + "-" + (faixa + 10).astype(str))
df.loc[df["km"].isna() | df["br"].isna(), "trecho"] = "Não informado"
df.loc[df["br"].isna(), "rodovia"] = "Não informado"

df = df.drop(columns=["data_inversa", "horario"])
colunas = ["id", "data_hora", "dia_semana", "dia_semana_curto", "hora", "fim_de_semana", "fase_dia",
           "uf", "regiao", "br", "rodovia", "km", "trecho", "municipio", "latitude", "longitude",
           "causa_acidente", "tipo_acidente", "classificacao_acidente", "fatal", "sentido_via",
           "condicao_meteorologica", "tipo_pista", "tracado_via", "uso_solo",
           "pessoas", "mortos", "feridos_leves", "feridos_graves", "ilesos", "ignorados", "feridos",
           "veiculos", "regional", "delegacia", "uop"]
df = df[colunas]
df.to_csv(SAIDA, index=False)
print(f"Gravados: {len(df)} registros x {df.shape[1]} colunas em {SAIDA}")
print(f"Mortos: {int(df['mortos'].sum())} | Feridos graves: {int(df['feridos_graves'].sum())}")
print(f"UFs: {df['uf'].nunique()} | Rodovias: {df['rodovia'].nunique()}")
