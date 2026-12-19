"""Extrai microdados do DATASUS (FTP oficial) para SC, camada raw (.dbc como publicado).

- SIM (óbitos por residência, CID-10): DOSC<ano>.dbc — usado para óbitos infantis (< 1 ano).
- SINASC (nascidos vivos por residência): DNSC<ano>.dbc.
- CNES Leitos (competência dezembro): LTSC<aa>12.dbc.
Só anos fechados (pastas definitivas); os preliminares ficam de fora.
"""
from __future__ import annotations

import ftplib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import fetch_ftp  # noqa: E402

HOST = "ftp.datasus.gov.br"
DIRS = {"sim": "/dissemin/publicos/SIM/CID10/DORES", "sinasc": "/dissemin/publicos/SINASC/1996_/Dados/DNRES",
        "cnes_lt": "/dissemin/publicos/CNES/200508_/Dados/LT"}
YEARS = range(2006, 2026)


def listing() -> dict[str, dict[str, str]]:
    out = {}
    with ftplib.FTP(HOST, timeout=60) as f:
        f.login(); f.encoding = "latin-1"
        for k, d in DIRS.items():
            f.cwd(d)
            out[k] = {n.upper(): n for n in f.nlst()}
    return out


def main() -> None:
    ls = listing()
    for y in YEARS:
        for k, name, desc in [("sim", f"DOSC{y}.DBC", f"SIM óbitos por residência SC {y}"),
                              ("sinasc", f"DNSC{y}.DBC", f"SINASC nascidos vivos por residência SC {y}"),
                              ("cnes_lt", f"LTSC{y % 100:02d}12.DBC", f"CNES leitos SC competência 12/{y}")]:
            real = ls[k].get(name)
            if not real:
                print("ausente", k, name, flush=True)
                continue
            fetch_ftp(HOST, f"{DIRS[k]}/{real}", f"datasus/{k}/{real.upper()}", "DATASUS", desc)
        print(y, "ok", flush=True)


if __name__ == "__main__":
    main()
