"""Finanças municipais (Siconfi/DCA) -> data/clean/ind_financas.parquet + catalogo_financas.csv

Receitas: Anexo I-C, coluna 'Receitas Brutas Realizadas'. Despesas: Anexo I-E, coluna 'Despesas Liquidadas'.
O plano de contas da receita mudou em 2018; por isso as contas são localizadas pelo NOME, escolhendo a conta de nível
mais alto (menos subdivisões) que casa com o padrão — evita somar a conta e suas subcontas.
Valores em R$ correntes, como declarados pelo município. Município sem declaração no ano fica vazio.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, save  # noqa: E402
from lib.indicadores import Ind, Registro  # noqa: E402
from lib.raw import RAW, read_text  # noqa: E402

T = "Finanças municipais"
FONTE = "Tesouro/Siconfi"
REC = [  # id, nome, padrão no nome da conta (ou cod_conta exato)
    ("rec_total", "Receita bruta realizada total", "cod:TotalReceitas"),
    ("rec_correntes", "Receitas correntes (brutas)", r"^1\.0\.0\.0\.00\.0?0\.0?0 - Receitas Correntes"),
    ("rec_tributaria", "Receita tributária própria (impostos, taxas e contrib. de melhoria)",
     r"^1\.1\.0\.0\.00\.0?0\.0?0 - (Receita Tributária|Impostos, Taxas e Contribuições de Melhoria)"),
    # "ramo|padrão": a conta precisa estar no ramo (1.1 = tributos; 1.7 = transferências correntes), o que exclui
    # multas e juros de dívida ativa (ramo 1.9 até 2017) e receitas de capital
    ("rec_iptu", "IPTU", r"RO1.1|(IPTU|Propriedade Predial e Territorial Urbana)"),
    ("rec_iss", "ISS", r"RO1.1|(ISSQN|ISS\b|Imposto sobre Serviços de Qualquer Natureza)"),
    ("rec_itbi", "ITBI", r"RO1.1|(ITBI|Transmissão .?Inter Vivos)"),
    ("rec_fpm", "Cota-parte do FPM", r"RO1.7|(FPM|Fundo de Participação dos Municípios)"),
    ("rec_icms", "Cota-parte do ICMS", r"RO1.7|Cota-Parte do (ICMS|Imposto sobre Operações Relativas à Circulação)"),
    ("rec_transf_correntes", "Transferências correntes", r"^1\.7\.0\.0\.00\.0?0\.0?0 - Transferências Correntes"),
]
DESP = [
    ("desp_total", "Despesa liquidada total", r"^Despesas \(?Exceto Intraorçamentárias\)?$"),  # rótulo perde os parênteses em anos recentes
    ("desp_saude", "Despesa liquidada — Saúde", r"^10 - Saúde$"),
    ("desp_educacao", "Despesa liquidada — Educação", r"^12 - Educação$"),
    ("desp_assistencia", "Despesa liquidada — Assistência social", r"^08 - Assistência Social$"),
    ("desp_urbanismo", "Despesa liquidada — Urbanismo", r"^15 - Urbanismo$"),
    ("desp_saneamento", "Despesa liquidada — Saneamento", r"^17 - Saneamento$"),
    ("desp_agricultura", "Despesa liquidada — Agricultura", r"^20 - Agricultura$"),
]


def depth(cod: str) -> int:
    segs = re.findall(r"\d+", cod)
    return sum(1 for s in segs if int(s) != 0) if segs else 0


def pick(items: list[dict], coluna: str, pat: str):
    its = [i for i in items if i["coluna"] == coluna]
    if pat.startswith("cod:"):
        m = [i for i in its if i["cod_conta"] == pat[4:]]
    else:
        ramo, pat = pat.split("|", 1) if pat.startswith("RO1.") else ("", pat)
        rx = re.compile(pat)
        m = [i for i in its if rx.search(i["conta"]) and not i["cod_conta"].startswith("RI")  # exclui intraorçamentárias
             and i["cod_conta"].startswith(ramo)]
    if not m:
        return None
    best = min(depth(i["cod_conta"]) for i in m)
    top = [i for i in m if depth(i["cod_conta"]) == best]
    vals = {round(i["valor"], 2) for i in top}
    # uma conta (ou cópias idênticas) = valor direto; várias contas irmãs (ex.: FPM mensal + 1% julho + 1% dezembro) = soma
    return (top[0]["valor"], "fonte") if len(vals) == 1 else (sum(i["valor"] for i in top), "calculado_fonte")


def main() -> None:
    rows = []
    for an, coluna, specs in [("I-C", "Receitas Brutas Realizadas", REC), ("I-E", "Despesas Liquidadas", DESP)]:
        for p in sorted((RAW / f"tesouro/siconfi/dca_{an}").glob("*/*.json.gz")):
            items = json.loads(read_text(p)).get("items", [])
            if not items:
                continue
            ano, cod = int(p.parent.name), int(p.name.split(".")[0])
            for i, n, pat in specs:
                v = pick(items, coluna, pat)
                if v is not None:
                    rows.append((cod, ano, i, *v, p.relative_to(RAW).as_posix()))
    df = pd.DataFrame(rows, columns=["cod_ibge", "ano", "indicador", "valor", "origem", "arquivo_raw"])
    R = Registro()
    for i, n, pat in REC + DESP:
        an = "I-C" if i.startswith("rec") else "I-E"
        col = "Receitas Brutas Realizadas" if an == "I-C" else "Despesas Liquidadas"
        R.add(Ind(i, n, "R$ correntes (soma)", T, FONTE, "fonte",
                  f"DCA Anexo {an}, coluna '{col}', conta de nível mais alto cujo nome casa com: {pat}; "
                  "se várias contas irmãs casam (ex.: FPM mensal + cotas de 1%), soma delas (calculado_fonte)"),
              df[df.indicador == i].drop(columns="indicador"))
    pop = pd.read_parquet(CLEAN / "ind_socio.parquet")
    pop = pop[pop.indicador == "pop"][["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]].rename(columns={"arquivo_raw": "arq_pop"})
    for i, n in [("rec_total", "Receita total per capita"), ("rec_tributaria", "Receita tributária própria per capita"),
                 ("desp_saude", "Despesa com saúde per capita"), ("desp_educacao", "Despesa com educação per capita")]:
        j = df[df.indicador == i].merge(pop, on=["cod_ibge", "ano"], suffixes=("", "_p"))
        j["valor"] = j.valor / j.valor_p
        j["origem"] = np.where(j.origem_p == "estimado", "calculado_estimado", "calculado_fonte")
        j["arquivo_raw"] = j.arquivo_raw + " ; " + j.arq_pop
        R.add(Ind(f"{i}_pc", n, "R$ por habitante", T, FONTE + " + IBGE", "calculado_fonte", f"{i} ÷ população do ano"),
              j[["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]])
    a = df[df.indicador == "rec_tributaria"].merge(df[df.indicador == "rec_correntes"], on=["cod_ibge", "ano"])
    a["valor"] = 100 * a.valor_x / a.valor_y
    a["arquivo_raw"] = a.arquivo_raw_x
    R.add(Ind("autonomia_fiscal", "Receita tributária própria / receitas correntes", "%", T, FONTE, "calculado_fonte",
              "rec_tributaria ÷ rec_correntes × 100"), a[["cod_ibge", "ano", "valor", "arquivo_raw"]])
    print("valores somados de várias contas (origem calculado_fonte):",
          df[df.origem == "calculado_fonte"].groupby("indicador").size().to_dict())
    out = R.frame()
    save(out, "ind_financas")
    R.catalogo().to_csv(CLEAN / "catalogo_financas.csv", index=False)
    print(out.groupby("indicador").agg(n=("valor", "size"), anos=("ano", lambda s: f"{s.min()}–{s.max()}")).to_string())


if __name__ == "__main__":
    main()
