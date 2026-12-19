"""Baixa os microdados de ESTABELECIMENTOS da RAIS (MTE/PDET), 2006–2025, para data/raw/mte/rais/.

Arquivo nacional, um por ano, sem identificação de CNPJ. Contém, por estabelecimento: município, CNAE 2.0 classe,
quantidade de vínculos ativos em 31/12, tamanho do estabelecimento, natureza jurídica, etc.
Também baixa os layouts oficiais (dicionário de colunas).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import fetch_ftp  # noqa: E402

HOST = "ftp.mtps.gov.br"
BASE = "/pdet/microdados/RAIS"
FILES = {2006: "Estb2006.zip", 2007: "ESTB2007.7z", 2008: "Estb2008.7z", 2009: "ESTB2009.7z", 2010: "ESTB2010.7z",
         2011: "ESTB2011.7z", 2012: "Estb2012.7z", 2013: "ESTB2013.7z", 2014: "ESTB2014.7z", 2015: "ESTB2015.7z",
         2016: "ESTB2016.7z", 2017: "ESTB2017.7z"}
FILES.update({y: "RAIS_ESTAB_PUB.7z" for y in range(2018, 2026)})
LAYOUTS = ["12RAIS_estabelecimento_layout.2002a2013.xls", "RAIS_estabelecimento_layout2014a2017.xls",
           "RAIS_estabelecimento_layout2018e2019.xls"]

if __name__ == "__main__":
    for lay in LAYOUTS:
        fetch_ftp(HOST, f"{BASE}/Layouts/estabelecimento/{lay}", f"mte/rais/layouts/{lay}", "MTE/PDET RAIS",
                  "Layout oficial do arquivo de estabelecimentos")
    years = [int(a) for a in sys.argv[1:]] or sorted(FILES, reverse=True)
    for y in years:
        ext = FILES[y].rsplit(".", 1)[1]
        fetch_ftp(HOST, f"{BASE}/{y}/{FILES[y]}", f"mte/rais/estab_{y}.{ext}", "MTE/PDET RAIS",
                  f"RAIS estabelecimentos {y} (Brasil)")
        print(y, "ok", flush=True)
