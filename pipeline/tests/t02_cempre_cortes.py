"""Testes da estimativa CEMPRE município × corte e comparação com MUN_cortes da v5.

1. Σ cortes = total publicado do município.
2. mínimo <= estimativa <= máximo; publicado <= estimativa.
3. Linhas sem rateio (origem calculado_fonte) têm mínimo = máximo = estimativa.
4. Comparação com a v5 (PO): diferença relativa por município × corte × ano.
Acrescenta seção ao docs/reconciliacao_v5.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, ROOT  # noqa: E402

df = pd.read_parquet(CLEAN / "cempre_mun_corte.parquet")
chk = df.groupby(["variavel", "ano", "cod_ibge"]).agg(s=("estimativa", "sum"), t=("total_municipio", "first"))
gap = (chk.s - chk.t)
print("1) Σ cortes − total, por variável (máx abs, nº > 1):",
      gap.abs().groupby("variavel").max().round(2).to_dict(), (gap.abs() > 1).groupby("variavel").sum().to_dict())
tol = 1e-6
bad = df[(df.minimo > df.estimativa + tol) | (df.estimativa > df.maximo + tol) | (df.publicado > df.estimativa + tol)]
print("2) linhas fora do intervalo:", len(bad))
ex = df[df.origem == "calculado_fonte"]
print("3) exatas com intervalo aberto:", int(((ex.maximo - ex.minimo).abs() > tol).sum()))

wb = openpyxl.load_workbook(ROOT / "references" / "PMEs_SC_cortes_setoriais_v5(1).xlsx", read_only=True, data_only=True)
rows = [r[:11] for r in wb["MUN_cortes"].iter_rows(min_row=5, values_only=True) if r and r[0] is not None]
v5 = pd.DataFrame(rows, columns=["ano", "cod_ibge", "municipio", "corte", "estab", "po", "assal", "sal", "pct", "min", "max"])
v5 = v5.astype({"ano": int, "cod_ibge": int})
po = df[df.variavel == "pessoal_ocupado"].merge(v5, on=["ano", "cod_ibge", "corte"])
po["dif_abs"] = (po.estimativa - po.po).abs()
po["dif_rel"] = np.where(po.po > 0, po.dif_abs / po.po, np.nan)
est_rows = po[po.origem == "estimado"]
lines = [
    "## 4. CEMPRE município × corte: estimativa nova × MUN_cortes da v5 (PO)\n",
    f"- Linhas comparadas: {len(po):,}. Linhas que deixaram de ser estimativa (viraram dedução exata ou publicação "
    f"usando seções/divisões publicadas): {int(((po.origem == 'calculado_fonte') & (po.pct > 0)).sum()):,}.",
    f"- Entre as linhas exatas na versão nova, diferença máxima para a v5: {po[po.origem == 'calculado_fonte'].dif_abs.max():,.0f} pessoas.",
    f"- Linhas estimadas: diferença mediana {est_rows.dif_rel.median():.1%}, p90 {est_rows.dif_rel.quantile(.9):.1%}, "
    f"máxima {est_rows.dif_abs.max():,.0f} pessoas.",
    f"- Estimativa da v5 fora do intervalo [mín, máx] da versão nova: {int(((po.po < po.minimo - 1) | (po.po > po.maximo + 1)).sum()):,} linhas.",
    "",
    "Por corte (linhas estimadas na versão nova):\n",
    "| Corte | Linhas estimadas | % das linhas | Mediana dif. vs v5 | Mediana % estimado (nova) | Mediana % estimado (v5) |",
    "|---|---|---|---|---|---|",
]
for c, g in po.groupby("corte"):
    e = g[g.origem == "estimado"]
    lines.append(f"| {c} | {len(e):,} | {len(e) / len(g):.0%} | {e.dif_rel.median():.1%} | {g.pct_estimado.median():.0%} | {g.pct.median():.0%} |")
txt = "\n".join(lines) + "\n"
p = ROOT / "docs" / "reconciliacao_v5.md"
base = p.read_text(encoding="utf-8").split("## 4.")[0]
p.write_text(base + txt, encoding="utf-8")
print(txt)
