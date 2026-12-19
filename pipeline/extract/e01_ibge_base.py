"""Extrai a base territorial e o CEMPRE (IBGE) para a camada raw.

- Municípios de SC com regiões (API de localidades do IBGE).
- Metadados das tabelas SIDRA 6450 (2006–2021) e 9528 (2022–2024), incluindo o dicionário CNAE.
- CEMPRE por município × (total, seção, divisão, grupo CNAE 2.0): unidades locais (706), pessoal ocupado (707),
  assalariados (708), salários em R$ mil (662). Valores exatamente como a API devolve ("X" = sigilo, "-" = zero).
- CEMPRE estadual (n3/42) nas mesmas categorias, para reconciliação com a planilha v5.
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import fetch_http, read_text  # noqa: E402

API = "https://apisidra.ibge.gov.br/values"
VARS = "706,707,708,662"
CHUNK = 50


def municipios() -> list[str]:
    p = fetch_http("https://servicodados.ibge.gov.br/api/v1/localidades/estados/42/municipios",
                   "ibge/localidades/municipios_sc.json", "IBGE Localidades",
                   "Municípios de SC com micro/mesorregião e regiões imediata/intermediária")
    return sorted(str(m["id"]) for m in json.loads(read_text(p)))


def cnae_ids(table: str) -> list[str]:
    p = fetch_http(f"https://servicodados.ibge.gov.br/api/v3/agregados/{table}/metadados",
                   f"ibge/sidra/{table}/metadados.json", "IBGE SIDRA", f"Metadados da tabela {table} (dicionário CNAE)")
    meta = json.loads(read_text(p))
    cats = next(c for c in meta["classificacoes"] if c["id"] == 12762)["categorias"]
    keep = re.compile(r"^(Total$|[A-U] |\d{2} |\d{2}\.\d )")  # total, seção, divisão, grupo (exclui classe)
    return [str(c["id"]) for c in cats if keep.match(c["nome"])]


def main() -> None:
    munis = municipios()
    jobs = []
    for year in range(2006, 2025):
        t = "6450" if year <= 2021 else "9528"
        ids = ",".join(cnae_ids(t))
        url = f"{API}/t/{t}/n3/42/v/{VARS}/p/{year}/c12762/{ids}/f/c?formato=csv"
        jobs.append((url, f"ibge/sidra/{t}/uf42_{year}.csv", f"CEMPRE SC {year}, total a grupo CNAE"))
        for i in range(0, len(munis), CHUNK):
            part = munis[i:i + CHUNK]
            url = f"{API}/t/{t}/n6/{','.join(part)}/v/{VARS}/p/{year}/c12762/{ids}/f/c?formato=csv"
            jobs.append((url, f"ibge/sidra/{t}/mun_{year}_p{i // CHUNK:02d}.csv",
                         f"CEMPRE municípios {part[0]}..{part[-1]} {year}, total a grupo CNAE"))
    print(f"{len(jobs)} consultas", flush=True)
    done = 0
    with ThreadPoolExecutor(3) as ex:
        futs = {ex.submit(fetch_http, u, r, "IBGE SIDRA / CEMPRE", d): r for u, r, d in jobs}
        for f in as_completed(futs):
            f.result()
            done += 1
            if done % 10 == 0:
                print(f"{done}/{len(jobs)}", flush=True)
    print("ok")


if __name__ == "__main__":
    main()
