"""Funções comuns da camada clean."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # console do Windows

import pandas as pd

from lib.raw import RAW, read_text

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "data" / "clean"
REF = ROOT / "pipeline" / "ref"

# Símbolos do IBGE (convenção de tabelas): número = publicado; X = sigilo; - = zero absoluto; .. / ... = não se aplica / não disponível
STATUS = {"X": "sigilo", "-": "zero", "..": "nao_se_aplica", "...": "nao_disponivel"}


def parse_sidra_value(s: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Converte a coluna V do SIDRA em (valor numérico, status)."""
    s = s.astype(str).str.strip()
    num = pd.to_numeric(s, errors="coerce")
    status = s.map(STATUS).fillna("publicado")
    status[num.isna() & (status == "publicado")] = "invalido"
    num[status == "zero"] = 0.0
    return num, status


def read_sidra_csv(p: Path) -> pd.DataFrame:
    """Lê CSV do SIDRA (formato=csv): 1ª linha = códigos das colunas, 2ª linha = rótulos."""
    txt = read_text(p)
    df = pd.read_csv(io.StringIO(txt), sep=";", dtype=str, skiprows=[1])
    df["_arquivo_raw"] = p.relative_to(RAW).as_posix()
    return df


def municipios() -> pd.DataFrame:
    js = json.loads(read_text(RAW / "ibge/localidades/municipios_sc.json.gz"))
    rows = []
    for m in js:
        mi = m.get("microrregiao") or {}
        ri = m.get("regiao-imediata") or {}
        rows.append(dict(
            cod_ibge=int(m["id"]), cod_ibge6=int(str(m["id"])[:6]), municipio=m["nome"],
            microrregiao=mi.get("nome"), mesorregiao=(mi.get("mesorregiao") or {}).get("nome"),
            regiao_imediata=ri.get("nome"),
            regiao_intermediaria=(ri.get("regiao-intermediaria") or {}).get("nome")))
    return pd.DataFrame(rows).sort_values("cod_ibge").reset_index(drop=True)


def save(df: pd.DataFrame, name: str) -> Path:
    CLEAN.mkdir(parents=True, exist_ok=True)
    p = CLEAN / f"{name}.parquet"
    df.to_parquet(p, index=False)
    print(f"{name}: {len(df):,} linhas", flush=True)
    return p
