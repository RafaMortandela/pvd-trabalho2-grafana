"""Cria um snapshot do dashboard (dados embutidos) pela API do Grafana.

Uso:
    python criar_snapshot.py            # snapshot local (teste)
    python criar_snapshot.py --externo  # publica em snapshots.raintank.io
"""
import base64
import copy
import json
import sys
import urllib.request
from pathlib import Path

GRAFANA = "http://localhost:3000"
AUTH = "Basic " + base64.b64encode(b"admin:admin").decode()
INICIO, FIM = 1735689600000, 1767225599000  # 2025-01-01 a 2025-12-31 (UTC)
TODOS = {"uf IN ($uf)": "true", "classificacao_acidente IN ($classificacao)": "true",
         "condicao_meteorologica IN ($clima)": "true"}


def api(caminho, corpo=None):
    req = urllib.request.Request(GRAFANA + caminho, json.dumps(corpo).encode() if corpo else None,
                                 {"Content-Type": "application/json", "Authorization": AUTH})
    return json.load(urllib.request.urlopen(req))


def para_snapshot(frame):
    """Converte o frame da API (schema + data) no formato que o snapshot do Grafana guarda."""
    esquema, valores = frame["schema"], frame["data"]["values"]
    campos = []
    for i, f in enumerate(esquema["fields"]):
        campos.append({"name": f["name"], "type": f.get("type", "other"), "config": f.get("config", {}),
                       "values": valores[i] if i < len(valores) else []})
    return {"refId": esquema.get("refId"), "meta": esquema.get("meta", {}), "fields": campos,
            "length": len(campos[0]["values"]) if campos else 0}


painel_json = Path(__file__).parent / "grafana" / "dashboards" / "acidentes_prf_2025.json"
dash = json.loads(painel_json.read_text(encoding="utf-8"))
snap = copy.deepcopy(dash)
for p in snap["panels"]:
    if p["type"] == "row":
        continue
    quadros = []
    for t in p["targets"]:
        sql = t["rawSql"]
        for a, b in TODOS.items():
            sql = sql.replace(a, b)
        res = api("/api/ds/query", {"queries": [{**t, "rawSql": sql}], "from": str(INICIO), "to": str(FIM)})
        r = res["results"][t["refId"]]
        if r.get("error"):
            raise SystemExit(f"{p['title']}: {r['error']}")
        for fr in r.get("frames", []):
            fr["schema"]["refId"] = t["refId"]
            quadros.append(fr)  # formato DataFrameJSON (schema + data), lido por dataFrameFromJSON
    p["datasource"] = {"type": "datasource", "uid": "grafana"}
    p["targets"] = [{"refId": "A", "datasource": {"type": "datasource", "uid": "grafana"},
                     "queryType": "snapshot", "snapshot": quadros}]
    # O Geomap separa as camadas por refId; no snapshot os quadros mantêm o refId original
    print(f"{p['title'][:50]:50s} {sum(len(q['data']['values'][0]) if q['data']['values'] else 0 for q in quadros):>6} linhas")

for v in snap["templating"]["list"]:
    v["options"] = [{"selected": True, "text": "All", "value": "$__all"}]
    v["current"] = {"selected": True, "text": ["All"], "value": ["$__all"]}

externo = "--externo" in sys.argv
resp = api("/api/snapshots", {"dashboard": snap, "name": dash["title"], "expires": 0, "external": externo})
print(json.dumps(resp, indent=2))
