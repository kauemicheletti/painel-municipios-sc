"""Testes de sanidade da camada final (data/mart). Falha com AssertionError; imprime resumo.

- todo valor tem origem válida e município conhecido; estimados com mín <= valor <= máx
- percentuais em [0, 100]; Ideb em [0, 10]
- partes <= todo (IPTU <= tributária <= correntes; saúde <= despesa total; vínculos por porte somam o total)
- população de SC no Censo 2022 = 7.610.361 (valor publicado pelo IBGE)
- RAIS: Σ vínculos dos cortes = total
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import ROOT, municipios  # noqa: E402

M = ROOT / "data" / "mart"
df = pd.read_parquet(M / "indicadores.parquet")
cat = pd.read_csv(M / "catalogo.csv")
ok = []


def check(name, cond, detail=""):
    assert cond, f"FALHOU: {name} {detail}"
    ok.append(name)


check("origem válida", df.origem.isin(["fonte", "calculado_fonte", "estimado", "calculado_estimado"]).all())
check("município conhecido", df.cod_ibge.isin(municipios().cod_ibge).all())
check("indicadores no catálogo", set(df.indicador) == set(cat.id))
check("sem duplicatas", not df.duplicated(["cod_ibge", "ano", "indicador"]).any())
e = df[df.minimo.notna() & df.valor.notna()]
check("mín <= valor <= máx", ((e.minimo <= e.valor + 1e-6) & (e.valor <= e.maximo + 1e-6)).all())
pct = df[df.indicador.isin(cat[cat.unidade.isin(["%", "% da população"])].id)]
bad = pct[(pct.valor < -1e-9) | (pct.valor > 100 + 1e-9)]
check("percentuais em [0,100]", bad.empty, bad.head().to_string())
ide = df[df.indicador.str.startswith("ideb")]
check("Ideb em [0,10]", ide.valor.between(0, 10).all())
p22 = df[(df.indicador == "pop") & (df.ano == 2022)].valor.sum()
check("pop SC 2022 = 7.610.361", p22 == 7610361, p22)


def w(i):
    return df[df.indicador == i].set_index(["cod_ibge", "ano"]).valor


def le(a, b, tol=1.0):
    j = pd.concat([w(a).rename("a"), w(b).rename("b")], axis=1).dropna()
    return (j.a <= j.b + tol).mean(), len(j)


for a, b in [("rec_iptu", "rec_tributaria"), ("rec_iss", "rec_tributaria"), ("rec_tributaria", "rec_correntes"),
             ("desp_saude", "desp_total"), ("desp_educacao", "desp_total"), ("leitos_sus", "leitos"),
             ("obitos_infantis", "nascidos_vivos"), ("rais_vinc_pm_comercio", "rais_vinc_comercio"),
             ("bolsa_familias", "cadunico_familias")]:
    if a in set(df.indicador) and b in set(df.indicador):
        share, n = le(a, b)
        check(f"{a} <= {b}", share == 1.0, f"{share:.4f} de {n}")
por = sum(w(f"rais_vinc_{p}") for p in ["micro", "pequena", "media", "grande"])
check("RAIS: Σ portes = total", (por - w("rais_vinc_total")).abs().max() < 0.5)
cortes = ["comercio", "industria", "agro", "serv_basicos", "serv_tecnicos", "serv_especializados", "tecnologia", "turismo",
          "fora_escopo"]
sc = sum(w(f"rais_vinc_{c}") for c in cortes)
gap = (w("rais_vinc_total") - sc)
check("RAIS: Σ cortes ≈ total (diferença = CNAE inválido)", (gap >= -0.5).all() and gap.sum() / w("rais_vinc_total").sum() < 0.001)
po = sum(w(f"cempre_po_{c}") for c in cortes)
check("CEMPRE: Σ cortes = PO total", (po - w("cempre_po")).abs().max() < 1)
tot = df.groupby("indicador").size()
print(f"{len(ok)} verificações OK. Indicadores: {len(cat)}; valores: {len(df):,}")
print(df.groupby("origem").size().to_string())
rais = df[df.indicador == "rais_vinc_total"].groupby("ano").valor.sum()
print("RAIS vínculos SC por ano:", rais.astype(int).to_dict())
