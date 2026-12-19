"""Extrai Ideb (INEP) e indicadores de assistência social (MDS/SAGI, MI Social) para a camada raw.

- INEP: planilhas oficiais de divulgação do Ideb por município (anos iniciais, finais, ensino médio).
  Cada arquivo traz a série histórica completa. Tenta a edição mais recente primeiro.
- MDS: todos os campos do MI Social para os municípios de SC, mês de dezembro de cada ano
  (Bolsa Família, Cadastro Único, BPC, rede SUAS).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import fetch_http  # noqa: E402

BROWSER = {"User-Agent": "Mozilla/5.0"}  # o servidor do INEP recusa clientes sem UA de navegador


def inep() -> None:
    for etapa in ["anos_iniciais", "anos_finais", "ensino_medio"]:
        for ed in [2025, 2023]:
            url = f"https://download.inep.gov.br/ideb/resultados/divulgacao_{etapa}_municipios_{ed}.zip"
            try:
                fetch_http(url, f"inep/ideb/divulgacao_{etapa}_municipios_{ed}.zip", "INEP Ideb",
                           f"Ideb por município, {etapa}, edição {ed}", gz=False, headers=BROWSER, retries=2)
                print("ideb", etapa, ed, "ok", flush=True)
                break
            except RuntimeError as e:
                print("ideb", etapa, ed, "indisponível:", str(e)[:120], flush=True)


def mds() -> None:
    for y in range(2012, 2026):
        url = ("https://aplicacoes.mds.gov.br/sagi/servicos/misocial/?q=*:*&fl=*"
               f"&fq=codigo_ibge:42*&fq=anomes_s:{y}12&rows=1000&wt=json")
        fetch_http(url, f"mds/misocial/sc_{y}12.json", "MDS/SAGI MI Social",
                   f"MI Social, municípios de SC, dezembro de {y} (todos os campos)")
        print("mds", y, "ok", flush=True)


if __name__ == "__main__":
    inep()
    mds()
