"""CEMPRE (raw SIDRA 6450/9528) -> data/clean/cempre_{mun,uf}.parquet, formato longo, sem estimar nada.

Colunas: cod_ibge, ano, cnae (Total | seção | divisão | grupo), nivel (0..3), variavel, valor, status, valor_publicado
(texto exatamente como a fonte), corte (Mapa_CNAE da v5, só para grupos), _arquivo_raw.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import REF, municipios, parse_sidra_value, read_sidra_csv, save  # noqa: E402
from lib.raw import RAW, read_text  # noqa: E402

VARS = {"706": "estabelecimentos", "707": "pessoal_ocupado", "708": "assalariados", "662": "salarios_mil"}


def cnae_dict(table: str) -> pd.DataFrame:
    meta = json.loads(read_text(RAW / f"ibge/sidra/{table}/metadados.json.gz"))
    cats = next(c for c in meta["classificacoes"] if c["id"] == 12762)["categorias"]
    rows = []
    for c in cats:
        nome = c["nome"]
        code = "Total" if nome == "Total" else nome.split(" ", 1)[0]
        nivel = 0 if code == "Total" else 1 if re.fullmatch(r"[A-U]", code) else 2 if re.fullmatch(r"\d{2}", code) \
            else 3 if re.fullmatch(r"\d{2}\.\d", code) else 4
        rows.append(dict(cat_id=str(c["id"]), cnae=code, cnae_nome=nome, nivel=nivel))
    return pd.DataFrame(rows)


def load(pattern: str) -> pd.DataFrame:
    parts = []
    for t in ("6450", "9528"):
        d = cnae_dict(t)
        for p in sorted((RAW / f"ibge/sidra/{t}").glob(pattern)):
            df = read_sidra_csv(p)
            df = df.rename(columns={"D1C": "cod_ibge", "D2C": "var", "D3C": "ano", "D4C": "cat_id", "V": "valor_publicado"})
            df = df.merge(d, on="cat_id", how="left", validate="m:1")
            assert df["cnae"].notna().all(), p
            parts.append(df)
    df = pd.concat(parts, ignore_index=True)
    df["variavel"] = df["var"].map(VARS)
    df["valor"], df["status"] = parse_sidra_value(df["valor_publicado"])
    df["cod_ibge"] = df["cod_ibge"].astype(int)
    df["ano"] = df["ano"].astype(int)
    mapa = pd.read_csv(REF / "mapa_cnae_cortes_v5.csv", dtype=str)[["grupo_cnae", "corte"]]
    df = df.merge(mapa.rename(columns={"grupo_cnae": "cnae"}), on="cnae", how="left")
    cols = ["cod_ibge", "ano", "cnae", "cnae_nome", "nivel", "variavel", "valor", "status", "valor_publicado", "corte",
            "_arquivo_raw"]
    return df[cols].sort_values(["ano", "cod_ibge", "variavel", "nivel", "cnae"]).reset_index(drop=True)


def main() -> None:
    mun = load("mun_*.csv.gz")
    known = set(municipios()["cod_ibge"])
    assert set(mun["cod_ibge"]) <= known
    assert (mun["status"] != "invalido").all()
    g = mun[mun.nivel == 3]
    assert g["corte"].notna().all(), g[g.corte.isna()]["cnae"].unique()
    save(mun, "cempre_mun")
    save(load("uf42_*.csv.gz"), "cempre_uf")
    print(mun.groupby(["variavel", "status"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
