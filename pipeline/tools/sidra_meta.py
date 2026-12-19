"""Imprime metadados resumidos de tabelas SIDRA (uso exploratório).
Uso: python pipeline/tools/sidra_meta.py 6450 9528 ...
"""
import sys, requests

sys.stdout.reconfigure(encoding="utf-8")
for t in sys.argv[1:]:
    m = requests.get(f"https://servicodados.ibge.gov.br/api/v3/agregados/{t}/metadados", timeout=60).json()
    per = requests.get(f"https://servicodados.ibge.gov.br/api/v3/agregados/{t}/periodos", timeout=60).json()
    print(f"=== {t}: {m['nome']} [{m.get('pesquisa')}]")
    print("  níveis:", m["nivelTerritorial"].get("Administrativo"))
    print("  períodos:", ",".join(p["id"] for p in per))
    for v in m["variaveis"]:
        print(f"  var {v['id']}: {v['nome']} ({v.get('unidade')})")
    for c in m.get("classificacoes", []):
        cats = c["categorias"]
        print(f"  class {c['id']}: {c['nome']} — {len(cats)} cats: " + "; ".join(f"{k['id']}={k['nome']}" for k in cats[:6]))
