"""Gera grafana/dashboards/acidentes_prf_2025.json (dashboard provisionado no Grafana)."""
import json
from pathlib import Path

DS = {"type": "grafana-postgresql-datasource", "uid": "prf-pg"}
FILTRO = ("$__timeFilter(data_hora) AND uf IN ($uf) "
          "AND classificacao_acidente IN ($classificacao) "
          "AND condicao_meteorologica IN ($clima)")
LETAL = "ROUND(100.0 * SUM(mortos) / NULLIF(COUNT(*), 0), 1)"

_id = 0


def nid():
    global _id
    _id += 1
    return _id


def alvo(sql, ref="A", fmt="table"):
    return {"refId": ref, "datasource": DS, "editorMode": "code", "format": fmt,
            "rawQuery": True, "rawSql": " ".join(sql.split())}


def painel(tipo, titulo, desc, pos, targets, field=None, options=None, overrides=None, transforms=None):
    return {
        "id": nid(), "type": tipo, "title": titulo, "description": desc, "datasource": DS,
        "gridPos": dict(zip("xywh", pos)), "targets": targets,
        "fieldConfig": {"defaults": field or {}, "overrides": overrides or []},
        "options": options or {}, "transformations": transforms or [],
    }


def linha(titulo, y):
    return {"id": nid(), "type": "row", "title": titulo, "collapsed": False,
            "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "panels": []}


def stat(titulo, desc, x, sql, unidade="locale", cor="blue", decimais=0, limiares=None):
    return painel(
        "stat", titulo, desc, (x, 1, 6, 4), [alvo(sql)],
        field={"unit": unidade, "decimals": decimais, "color": {"mode": "thresholds"},
               "thresholds": {"mode": "absolute",
                              "steps": limiares or [{"color": cor, "value": None}]}},
        options={"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                 "colorMode": "background", "graphMode": "none", "textMode": "value",
                 "justifyMode": "center", "orientation": "auto"})


eixo_direita = lambda nome, cor, unidade="none": {
    "matcher": {"id": "byName", "options": nome},
    "properties": [
        {"id": "custom.axisPlacement", "value": "right"},
        {"id": "color", "value": {"mode": "fixed", "fixedColor": cor}},
        {"id": "unit", "value": unidade},
        {"id": "decimals", "value": 1},
    ]}
cor_fixa = lambda nome, cor: {"matcher": {"id": "byName", "options": nome},
                              "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": cor}}]}

paineis = []

# ---------------- Visão geral ----------------
paineis.append(linha("Visão geral", 0))
paineis.append(stat("Acidentes", "Número de ocorrências registradas pela PRF no período e nos filtros escolhidos.",
                     0, f"SELECT COUNT(*) AS \"Acidentes\" FROM acidentes WHERE {FILTRO}", cor="#5470c6"))
paineis.append(stat("Mortos", "Soma de mortos nas ocorrências filtradas.", 6,
                    f"SELECT SUM(mortos) AS \"Mortos\" FROM acidentes WHERE {FILTRO}", cor="#c0392b"))
paineis.append(stat("Feridos graves", "Soma de feridos graves nas ocorrências filtradas.", 12,
                    f"SELECT SUM(feridos_graves) AS \"Feridos graves\" FROM acidentes WHERE {FILTRO}", cor="#e67e22"))
paineis.append(stat(
    "Letalidade (mortos a cada 100 acidentes)",
    "Mortos ÷ acidentes × 100. É a medida de gravidade usada em todo o dashboard: permite comparar recortes de tamanhos diferentes.",
    18, f"SELECT {LETAL} AS \"Letalidade\" FROM acidentes WHERE {FILTRO}", decimais=1,
    limiares=[{"color": "green", "value": None}, {"color": "orange", "value": 8}, {"color": "red", "value": 12}]))

paineis.append(painel(
    "timeseries", "Evolução semanal: acidentes e mortos",
    "Total de acidentes (eixo esquerdo) e de mortos (eixo direito) por semana, de segunda a domingo. "
    "Arraste o mouse sobre o gráfico para aproximar um período.",
    (0, 5, 24, 8),
    [alvo(f"""SELECT date_trunc('week', data_hora) AS time, COUNT(*) AS "Acidentes", SUM(mortos) AS "Mortos"
              FROM acidentes WHERE {FILTRO} GROUP BY 1 ORDER BY 1""", fmt="time_series")],
    field={"custom": {"drawStyle": "line", "lineWidth": 2, "fillOpacity": 12, "pointSize": 4,
                      "showPoints": "auto", "axisLabel": "Acidentes por semana"},
           "color": {"mode": "fixed", "fixedColor": "#5470c6"}},
    overrides=[{**eixo_direita("Mortos", "#c0392b", "short"),
                "properties": eixo_direita("Mortos", "#c0392b", "short")["properties"][:3]
                + [{"id": "custom.axisLabel", "value": "Mortos por semana"}]}],
    options={"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
             "tooltip": {"mode": "multi", "sort": "none"}}))

# ---------------- P1: Quando? ----------------
paineis.append(linha("P1 · Quando os acidentes acontecem e quando são mais graves?", 13))
paineis.append(painel(
    "barchart", "Acidentes e letalidade por hora do dia",
    "Barras azuis: número de acidentes em cada hora (eixo esquerdo). Barras vermelhas: mortos a cada 100 acidentes "
    "naquela hora (eixo direito). Mais acidentes não significa acidentes mais graves.",
    (0, 14, 24, 8),
    [alvo(f"""SELECT lpad(hora::text, 2, '0') || 'h' AS "Hora", COUNT(*) AS "Acidentes", {LETAL} AS "Letalidade"
              FROM acidentes WHERE {FILTRO} GROUP BY hora ORDER BY hora""")],
    field={"custom": {"fillOpacity": 85, "lineWidth": 0, "axisLabel": ""}},
    overrides=[cor_fixa("Acidentes", "#5470c6"), eixo_direita("Letalidade", "#c0392b")],
    options={"xField": "Hora", "orientation": "vertical", "groupWidth": 0.8, "barWidth": 0.9,
             "showValue": "never", "xTickLabelSpacing": 0, "stacking": "none",
             "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
             "tooltip": {"mode": "multi", "sort": "none"}}))

colunas_hora = ", ".join(f'COUNT(*) FILTER (WHERE hora = {h}) AS "{h:02d}h"' for h in range(24))
paineis.append(painel(
    "table", "Mapa de calor: dia da semana × hora",
    "Cada célula mostra o número de acidentes naquele dia da semana e hora. Quanto mais vermelha, mais acidentes. "
    "Use o filtro de Classificação = Com Vítimas Fatais para ver só os acidentes com mortes.",
    (0, 22, 24, 9),
    [alvo(f"""SELECT substr(dia_semana_curto, 3) AS "Dia", {colunas_hora}
              FROM acidentes WHERE {FILTRO} GROUP BY dia_semana_curto ORDER BY dia_semana_curto""")],
    field={"custom": {"align": "center", "cellOptions": {"type": "color-background", "mode": "gradient"},
                      "width": 58, "inspect": False},
           "color": {"mode": "continuous-YlRd"}},
    overrides=[{"matcher": {"id": "byName", "options": "Dia"},
                "properties": [{"id": "custom.cellOptions", "value": {"type": "auto"}},
                               {"id": "custom.width", "value": 70}]}],
    options={"showHeader": True, "cellHeight": "sm", "footer": {"show": False}}))

# ---------------- P2: Por quê? ----------------
paineis.append(linha("P2 · Quais causas e tipos de acidente concentram as mortes?", 31))
paineis.append(painel(
    "barchart", "Top 10 causas por número de mortos",
    "Causa presumível registrada pela PRF. As barras mostram o total de mortos; passe o mouse para ver também "
    "a quantidade de acidentes e a letalidade de cada causa.",
    (0, 32, 10, 11),
    [alvo(f"""SELECT CASE WHEN length(causa_acidente) > 42 THEN left(causa_acidente, 40) || '…' ELSE causa_acidente END AS "Causa", SUM(mortos) AS "Mortos", COUNT(*) AS "Acidentes",
                     {LETAL} AS "Letalidade"
              FROM acidentes WHERE {FILTRO} GROUP BY 1 ORDER BY 2 DESC LIMIT 10""")],
    field={"custom": {"fillOpacity": 85, "lineWidth": 0}, "color": {"mode": "fixed", "fixedColor": "#c0392b"}},
    overrides=[{"matcher": {"id": "byName", "options": n},
                "properties": [{"id": "custom.hideFrom", "value": {"viz": True, "legend": True, "tooltip": False}}]}
               for n in ("Acidentes", "Letalidade")],
    options={"xField": "Causa", "orientation": "horizontal", "showValue": "always", "groupWidth": 0.75,
             "barWidth": 0.9, "stacking": "none",
             "legend": {"displayMode": "list", "placement": "bottom", "showLegend": False},
             "tooltip": {"mode": "multi", "sort": "none"}}))

paineis.append(painel(
    "bargauge", "Letalidade por tipo de acidente (mortos a cada 100)",
    "Quantos mortos cada tipo de acidente produz a cada 100 ocorrências. Verde: até 5; amarelo: 5 a 15; "
    "vermelho: acima de 15.",
    (10, 32, 8, 11),
    [alvo(f"""SELECT tipo_acidente AS "Tipo", {LETAL} AS "Letalidade"
              FROM acidentes WHERE {FILTRO} GROUP BY 1 HAVING COUNT(*) >= 30 ORDER BY 2 DESC""")],
    field={"unit": "none", "decimals": 1, "min": 0, "color": {"mode": "thresholds"},
           "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None},
                                                         {"color": "#f2c94c", "value": 5},
                                                         {"color": "red", "value": 15}]}},
    options={"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": True},
             "orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True,
             "valueMode": "color", "namePlacement": "left", "sizing": "manual", "minVizHeight": 14,
             "maxVizHeight": 22}))

paineis.append(painel(
    "piechart", "Distribuição dos mortos por tipo de acidente",
    "Participação de cada tipo de acidente no total de mortos. Os tipos com menos de 5% das mortes "
    "foram agrupados em Outros.",
    (18, 32, 6, 11),
    [alvo(f"""WITH t AS (SELECT tipo_acidente, SUM(mortos) AS m FROM acidentes WHERE {FILTRO} GROUP BY 1),
              s AS (SELECT SUM(m) AS tot FROM t)
              SELECT CASE WHEN m >= 0.05 * tot THEN tipo_acidente ELSE 'Outros' END AS "Tipo", SUM(m) AS "Mortos"
              FROM t, s GROUP BY 1 ORDER BY 2 DESC""")],
    field={"color": {"mode": "palette-classic"}, "unit": "short"},
    options={"pieType": "donut", "displayLabels": ["percent"],
             "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": True},
             "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True, "values": []},
             "tooltip": {"mode": "single", "sort": "none"}}))

# ---------------- P3: Onde? ----------------
paineis.append(linha("P3 · Em quais estados e trechos se concentram os acidentes mais graves?", 43))
paineis.append(painel(
    "geomap", "Mapa dos acidentes",
    "Mancha de calor: densidade de todos os acidentes filtrados. Pontos vermelhos: acidentes com pelo menos "
    "um morto (o tamanho cresce com o número de mortos).",
    (0, 44, 10, 21),
    [alvo(f"SELECT latitude, longitude FROM acidentes WHERE {FILTRO} AND latitude IS NOT NULL", ref="A"),
     alvo(f"""SELECT latitude, longitude, mortos AS "Mortos", municipio AS "Município", trecho AS "Trecho"
              FROM acidentes WHERE {FILTRO} AND fatal AND latitude IS NOT NULL""", ref="B")],
    field={"color": {"mode": "thresholds"},
           "thresholds": {"mode": "absolute", "steps": [{"color": "red", "value": None}]}},
    options={
        "view": {"id": "coords", "lat": -15, "lon": -52, "zoom": 3.9, "allLayers": True},
        "controls": {"showZoom": True, "mouseWheelZoom": True, "showAttribution": True},
        "basemap": {"type": "osm-standard", "name": "OpenStreetMap", "config": {}},
        "layers": [
            {"type": "heatmap", "name": "Densidade de acidentes", "filterData": {"id": "byRefId", "options": "A"},
             "location": {"mode": "coords", "latitude": "latitude", "longitude": "longitude"},
             "config": {"blur": 10, "radius": 2, "weight": {"fixed": 1, "min": 0, "max": 1}},
             "tooltip": False, "opacity": 0.3},
            {"type": "markers", "name": "Acidentes fatais", "filterData": {"id": "byRefId", "options": "B"},
             "location": {"mode": "coords", "latitude": "latitude", "longitude": "longitude"},
             "config": {"showLegend": True,
                        "style": {"color": {"fixed": "#8e1b10"}, "opacity": 0.6,
                                  "size": {"field": "Mortos", "fixed": 3, "min": 2, "max": 12},
                                  "symbol": {"mode": "fixed", "fixed": "img/icons/marker/circle.svg"}}},
             "tooltip": True},
        ],
        "tooltip": {"mode": "details"}}))

paineis.append(painel(
    "barchart", "Mortos e letalidade por UF",
    "Barras vermelhas: total de mortos em cada estado (eixo esquerdo), em ordem decrescente. Barras laranja: "
    "mortos a cada 100 acidentes (eixo direito). Estados com poucos acidentes podem ter letalidade alta.",
    (10, 44, 14, 9),
    [alvo(f"""SELECT uf AS "UF", SUM(mortos) AS "Mortos", {LETAL} AS "Letalidade"
              FROM acidentes WHERE {FILTRO} GROUP BY uf ORDER BY 2 DESC""")],
    field={"custom": {"fillOpacity": 85, "lineWidth": 0}},
    overrides=[cor_fixa("Mortos", "#c0392b"), eixo_direita("Letalidade", "#e67e22")],
    options={"xField": "UF", "orientation": "vertical", "groupWidth": 0.8, "barWidth": 0.9, "showValue": "never",
             "xTickLabelSpacing": 0, "stacking": "none",
             "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
             "tooltip": {"mode": "multi", "sort": "none"}}))

paineis.append(painel(
    "table", "Trechos críticos de 10 km (mais mortos)",
    "Rodovia, UF e faixa de 10 km com mais mortos no período. O município é o que mais aparece nos registros "
    "do trecho. A coluna Mortos fica mais vermelha quanto maior o valor.",
    (10, 53, 14, 12),
    [alvo(f"""SELECT trecho AS "Trecho", mode() WITHIN GROUP (ORDER BY municipio) AS "Município",
                     COUNT(*) AS "Acidentes", SUM(mortos) AS "Mortos", SUM(feridos_graves) AS "Feridos graves",
                     {LETAL} AS "Letalidade"
              FROM acidentes WHERE {FILTRO} AND trecho <> 'Não informado'
              GROUP BY trecho ORDER BY 4 DESC, 3 DESC LIMIT 15""")],
    field={"custom": {"align": "auto", "cellOptions": {"type": "auto"}, "inspect": False}},
    overrides=[{"matcher": {"id": "byName", "options": "Mortos"},
                "properties": [{"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "basic"}},
                               {"id": "color", "value": {"mode": "continuous-YlRd"}},
                               {"id": "custom.align", "value": "center"}]},
               {"matcher": {"id": "byName", "options": "Letalidade"},
                "properties": [{"id": "decimals", "value": 1}]},
               ] + [{"matcher": {"id": "byName", "options": n}, "properties": [{"id": "custom.width", "value": w}]}
                for n, w in (("Trecho", 175), ("Município", 165), ("Acidentes", 90), ("Mortos", 80),
                             ("Feridos graves", 115))],
    options={"showHeader": True, "cellHeight": "sm", "footer": {"show": False}}))


def variavel(nome, rotulo, coluna):
    return {
        "name": nome, "label": rotulo, "type": "query", "datasource": DS,
        "query": f"SELECT DISTINCT {coluna} FROM acidentes ORDER BY 1",
        "definition": f"SELECT DISTINCT {coluna} FROM acidentes ORDER BY 1",
        "multi": True, "includeAll": True, "refresh": 1, "sort": 1,
        "current": {"selected": True, "text": ["All"], "value": ["$__all"]},
        "options": [], "hide": 0,
    }


dashboard = {
    "uid": "acidentes-prf-2025",
    "title": "Acidentes nas rodovias federais · PRF 2025",
    "description": "Quando, por que e onde se morre nas rodovias federais brasileiras. Fonte: PRF, Dados Abertos.",
    "tags": ["PRF", "acidentes", "PVD"],
    "timezone": "utc",
    "editable": True,
    "graphTooltip": 1,
    "time": {"from": "2025-01-01T00:00:00.000Z", "to": "2025-12-31T23:59:59.000Z"},
    "timepicker": {},
    "refresh": "",
    "schemaVersion": 40,
    "version": 1,
    "templating": {"list": [
        variavel("uf", "UF", "uf"),
        variavel("classificacao", "Classificação do acidente", "classificacao_acidente"),
        variavel("clima", "Condição meteorológica", "condicao_meteorologica"),
    ]},
    "annotations": {"list": []},
    "links": [{"title": "Fonte: Dados Abertos da PRF", "type": "link", "targetBlank": True, "icon": "external link",
               "url": "https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf"}],
    "panels": paineis,
}

saida = Path(__file__).parent / "grafana" / "dashboards" / "acidentes_prf_2025.json"
saida.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2), encoding="utf-8")
viz = [p for p in paineis if p["type"] != "row"]
print(f"{saida}: {len(viz)} visualizações de {len({p['type'] for p in viz})} tipos")
