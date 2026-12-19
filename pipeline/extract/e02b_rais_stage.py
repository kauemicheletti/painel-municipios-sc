"""Staging da RAIS: descompacta cada arquivo nacional e guarda só as linhas de SC, SEM alterar nenhum valor.

Saída: data/staging/rais_estab/rais_estab_sc_<ano>.parquet — todas as colunas originais como texto, nomes
originais, mais `_ano` e `_arquivo_raw` (proveniência). O filtro é: código do município começa com 42.
O arquivo descompactado temporário é apagado ao final.
"""
from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

import duckdb
import py7zr

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "mte" / "rais"
OUT = ROOT / "data" / "staging" / "rais_estab"
TMP = ROOT / "data" / "tmp"


def stage(arq: Path) -> None:
    year = int(re.search(r"(\d{4})", arq.name).group(1))
    dest = OUT / f"rais_estab_sc_{year}.parquet"
    if dest.exists():
        return
    tmp = TMP / f"rais_{year}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    if arq.suffix == ".7z":
        with py7zr.SevenZipFile(arq) as z:
            z.extractall(tmp)
    else:
        with zipfile.ZipFile(arq) as z:
            z.extractall(tmp)
    files = [p for p in tmp.rglob("*") if p.is_file()]
    assert len(files) == 1, files
    src = files[0]
    head = src.open("rb").readline().decode("latin-1")
    sep = ";" if head.count(";") > head.count(",") else ","
    con = duckdb.connect()
    con.execute(f"""create view src as select * from read_csv('{src.as_posix()}', delim='{sep}', header=true,
                    all_varchar=true, encoding='latin-1', quote='"', strict_mode=false)""").fetchall()
    cols = [r[0] for r in con.execute("describe src").fetchall()]
    mun = next(c for c in cols if c.lower().startswith("munic"))
    OUT.mkdir(parents=True, exist_ok=True)
    n_total = con.execute("select count(*) from src").fetchall()[0][0]
    con.execute(f"""copy (select *, {year} as _ano, '{arq.relative_to(ROOT / 'data' / 'raw').as_posix()}' as _arquivo_raw
                from src where trim("{mun}") like '42%') to '{dest.as_posix()}' (format parquet)""").fetchall()
    n_sc = con.execute(f"select count(*) from '{dest.as_posix()}'").fetchall()[0][0]
    print(year, f"linhas Brasil={n_total:,} SC={n_sc:,} sep='{sep}' col_municipio='{mun}'", flush=True)
    con.close()
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    years = set(sys.argv[1:])
    for arq in sorted(RAW.glob("estab_*.*")):
        if arq.suffix in (".7z", ".zip") and (not years or any(y in arq.name for y in years)):
            stage(arq)
