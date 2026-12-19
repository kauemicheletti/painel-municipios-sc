"""Extrai as Declarações de Contas Anuais (DCA) dos municípios de SC na API do Siconfi (Tesouro Nacional).

Anexo I-C: receitas orçamentárias. Anexo I-E: despesas por função. Um arquivo JSON por município × ano × anexo,
exatamente como a API devolve.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import RAW, fetch_http, read_text  # noqa: E402

ANEXOS = {"I-C": "DCA-Anexo I-C", "I-E": "DCA-Anexo I-E"}
YEARS = range(2013, 2026)


def main() -> None:
    munis = sorted(str(m["id"]) for m in json.loads(read_text(RAW / "ibge/localidades/municipios_sc.json.gz")))
    jobs = []
    for y in YEARS:
        for k, anexo in ANEXOS.items():
            for m in munis:
                url = (f"https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio={y}"
                       f"&no_anexo={quote(anexo)}&id_ente={m}")
                jobs.append((url, f"tesouro/siconfi/dca_{k}/{y}/{m}.json", f"Siconfi DCA {anexo}, {m}, {y}"))
    print(len(jobs), "consultas", flush=True)
    # A API limita a taxa de chamadas: uma por vez, com pausa de 1 s entre downloads novos.
    erros = 0
    for n, (u, r, d) in enumerate(jobs, 1):
        dest = RAW / (r + ".gz")
        if dest.exists() and dest.with_name(dest.name + ".meta.json").exists():
            continue
        try:
            fetch_http(u, r, "Tesouro Nacional / Siconfi", d, retries=6)
        except RuntimeError as e:
            erros += 1
            print("ERRO", e, flush=True)
        time.sleep(1)
        if n % 250 == 0:
            print(n, flush=True)
    print("ok, erros:", erros)


if __name__ == "__main__":
    main()
