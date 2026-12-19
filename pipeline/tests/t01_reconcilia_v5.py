"""Reconcilia o que baixei da fonte com os números da planilha v5.

1. Raw_estado (v5) × cempre_uf (fonte): mesmo ano, CNAE e variável.
2. Calc_municipios entradas "azuis" (v5) × somas recalculadas a partir de cempre_mun:
   estabelecimentos por corte, PO publicado (Σ grupos publicados) por corte, estab. em grupos sigilosos, PO total.
3. MUN_PIB_VAB (v5) × SIDRA 5938.
Saída: docs/reconciliacao_v5.md + data/clean/_reconciliacao_v5_divergencias.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, ROOT, read_sidra_csv, parse_sidra_value  # noqa: E402
from lib.raw import RAW  # noqa: E402

XLSX = ROOT / "references" / "PMEs_SC_cortes_setoriais_v5(1).xlsx"
CORTES = ["Comércio", "Indústria", "Agropecuária", "Serviços básicos", "Serviços técnicos", "Serviços especializados",
          "Tecnologia", "Hotelaria e Turismo", "Fora do escopo"]


def sheet(wb, name, header_row, min_col=None, max_col=None):
    it = wb[name].iter_rows(min_row=header_row, values_only=True, max_col=max_col)
    hdr = next(it)
    return pd.DataFrame([r for r in it if r and r[0] is not None], columns=hdr)


def num(s):
    return pd.to_numeric(s, errors="coerce")


def main() -> None:
    out, divs = [], []
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)

    # 1. Estado
    v5 = sheet(wb, "Raw_estado", 6, max_col=6)
    v5.columns = ["ano", "cnae", "estabelecimentos", "pessoal_ocupado", "assalariados", "salarios_mil"]
    v5 = v5.melt(["ano", "cnae"], var_name="variavel", value_name="v5")
    v5["ano"] = v5["ano"].astype(int)
    uf = pd.read_parquet(CLEAN / "cempre_uf.parquet")[["ano", "cnae", "variavel", "valor_publicado"]]
    m = v5.merge(uf, on=["ano", "cnae", "variavel"], how="outer", indicator=True)
    m["v5s"] = m["v5"].map(lambda x: str(int(x)) if isinstance(x, float) else str(x))
    m["fs"] = m["valor_publicado"].astype(str)
    ok = (m["_merge"] == "both") & (m["v5s"] == m["fs"])
    out.append(f"## 1. Estado: Raw_estado × SIDRA 6450/9528\n\n- Células comparadas: {len(m):,}; iguais: {ok.sum():,}; "
               f"diferentes: {(~ok & (m._merge == 'both')).sum():,}; só na v5: {(m._merge == 'left_only').sum():,}; "
               f"só na fonte: {(m._merge == 'right_only').sum():,}\n")
    d = m[~ok].assign(teste="estado")
    divs.append(d)

    # 2. Municípios
    cm = sheet(wb, "Calc_municipios", 6, max_col=32)
    cm = cm.rename(columns={"Ano": "ano", "Código IBGE": "cod_ibge"})
    cm["ano"] = cm["ano"].astype(int); cm["cod_ibge"] = cm["cod_ibge"].astype(int)
    mun = pd.read_parquet(CLEAN / "cempre_mun.parquet", columns=["cod_ibge", "ano", "cnae", "nivel", "variavel", "valor", "status", "corte"])
    g = mun[mun.nivel == 3]
    est = g[g.variavel == "estabelecimentos"].pivot_table(index=["ano", "cod_ibge"], columns="corte", values="valor", aggfunc="sum")
    po = g[g.variavel == "pessoal_ocupado"]
    po_pub = po[po.status != "sigilo"].pivot_table(index=["ano", "cod_ibge"], columns="corte", values="valor", aggfunc="sum")
    sig = po[po.status == "sigilo"][["ano", "cod_ibge", "cnae", "corte"]].merge(
        g[g.variavel == "estabelecimentos"][["ano", "cod_ibge", "cnae", "valor"]], on=["ano", "cod_ibge", "cnae"])
    est_sig = sig.pivot_table(index=["ano", "cod_ibge"], columns="corte", values="valor", aggfunc="sum")
    tot = mun[(mun.nivel == 0) & (mun.variavel == "pessoal_ocupado")].set_index(["ano", "cod_ibge"])["valor"]
    blocks = {"Estabelecimentos: ": est, "PO publicado (Σ grupos publicados): ": po_pub,
              "PO: estabelecimentos em grupos sigilosos: ": est_sig}
    cm = cm.set_index(["ano", "cod_ibge"])
    lines = []
    for pref, mine in blocks.items():
        mine = mine.reindex(cm.index).fillna(0)
        for c in CORTES:
            a, b = num(cm[pref + c]).fillna(0), mine.get(c, pd.Series(0, index=cm.index)).fillna(0)
            diff = (a - b).abs() > 0.5
            lines.append(f"| {pref.strip(': ')} | {c} | {len(a):,} | {diff.sum():,} | {(a - b).abs().max():,.0f} |")
            if diff.any():
                divs.append(pd.DataFrame({"teste": pref + c, "ano": a[diff].index.get_level_values(0),
                                          "cod_ibge": a[diff].index.get_level_values(1), "v5": a[diff].values,
                                          "fonte": b[diff].values}))
    a = num(cm["PO: total publicado do município"]).fillna(0)
    b = tot.reindex(cm.index).fillna(0)
    lines.append(f"| PO total do município | — | {len(a):,} | {((a - b).abs() > 0.5).sum():,} | {(a - b).abs().max():,.0f} |")
    out.append("## 2. Municípios: entradas de Calc_municipios × somas a partir da fonte\n\n"
               "| Bloco | Corte | Linhas | Divergentes | Maior diferença |\n|---|---|---|---|---|\n" + "\n".join(lines) + "\n")

    # 3. PIB
    pv = sheet(wb, "MUN_PIB_VAB", 4)
    pv["ano"] = pv["ano"].astype(int); pv["cod_ibge"] = pv["cod_ibge"].astype(int)
    src = read_sidra_csv(next((RAW / "ibge/sidra/5938").glob("pib.csv.gz")))
    src["valor"], _ = parse_sidra_value(src["V"])
    src = src.rename(columns={"D1C": "cod_ibge", "D2C": "var", "D3C": "ano"})
    src["cod_ibge"] = src["cod_ibge"].astype(int); src["ano"] = src["ano"].astype(int)
    mp = {"37": "PIB", "498": "VAB_total", "513": "VAB_agropecuaria", "517": "VAB_industria",
          "6575": "VAB_servicos_privados", "525": "VAB_adm_publica"}
    lines = []
    for k, col in mp.items():
        s = src[src["var"] == k].set_index(["ano", "cod_ibge"])["valor"]
        x = pv.set_index(["ano", "cod_ibge"])[col].pipe(num)
        j = pd.concat([x.rename("v5"), s.rename("fonte")], axis=1).dropna(how="all")
        both = j.dropna()
        diff = (both.v5 - both.fonte).abs() > 0.5
        lines.append(f"| {col} | {len(both):,} | {diff.sum():,} | {j.v5.isna().sum():,} | {j.fonte.isna().sum():,} |")
    out.append("## 3. PIB municipal: MUN_PIB_VAB × SIDRA 5938\n\n| Variável | Comparadas | Divergentes | Só na fonte | Só na v5 |\n"
               "|---|---|---|---|---|\n" + "\n".join(lines) + "\n")

    txt = "# Reconciliação: dados baixados da fonte × planilha v5\n\nGerado por `pipeline/tests/t01_reconcilia_v5.py`.\n\n" + "\n".join(out)
    (ROOT / "docs" / "reconciliacao_v5.md").write_text(txt, encoding="utf-8")
    pd.concat(divs, ignore_index=True).to_csv(CLEAN / "_reconciliacao_v5_divergencias.csv", index=False)
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
