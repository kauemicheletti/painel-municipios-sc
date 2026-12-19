"""CEMPRE município × corte setorial, com as células sigilosas ("X") tratadas de forma explícita.

Para cada município-ano e variável (PO, assalariados, salários), percorre a hierarquia CNAE de cima para baixo
(Total -> seção -> divisão -> grupo), usando TUDO o que o IBGE publica no município:

  piso L(n)   = valor publicado de n, ou Σ dos pisos dos filhos (o mínimo garantido pelo que é publicado)
  sobra(p)    = est(p) − Σ publicados entre os filhos − Σ pisos dos filhos sigilosos      (>= 0)
  est(c)      = L(c) + sobra(p) × w(c) / Σ w(irmãos sigilosos)                              (c sigiloso)
  w(c)        = Σ, nos grupos sigilosos abaixo de c, de estab(g) × [variável por estabelecimento de g no estado]
  exato       = se c é o ÚNICO filho sigiloso e o pai é exato, est(c) é dedução exata (não é estimativa)
  H(A)        = para um nó exato A: A − Σ dos descendentes publicados "de topo" = massa oculta sob A

Por corte: conhecido = Σ grupos publicados ou deduzidos; estimativa = Σ est(grupos).
Intervalo (exato dentro da hierarquia): cada grupo não exato pertence ao nó exato A mais próximo acima;
máximo = conhecido + Σ_A H(A); mínimo = conhecido + Σ dos H(A) cujos grupos ocultos são todos deste corte.
origem: calculado_fonte se mínimo = máximo (a hierarquia publicada determina o corte); senão estimado.
Saída: data/clean/cempre_mun_corte.parquet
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
from lib.raw import RAW, read_text  # noqa: E402

VARS = ["pessoal_ocupado", "assalariados", "salarios_mil"]


def hierarchy() -> dict[str, str]:
    """pai de cada código CNAE (Total, seção, divisão, grupo), pela ordem do dicionário do IBGE."""
    meta = json.loads(read_text(RAW / "ibge/sidra/6450/metadados.json.gz"))
    cats = next(c for c in meta["classificacoes"] if c["id"] == 12762)["categorias"]
    parent, sec, div = {}, None, None
    for c in cats:
        code = "Total" if c["nome"] == "Total" else c["nome"].split(" ", 1)[0]
        if code == "Total":
            continue
        if re.fullmatch(r"[A-U]", code):
            sec = code; parent[code] = "Total"
        elif re.fullmatch(r"\d{2}", code):
            div = code; parent[code] = sec
        elif re.fullmatch(r"\d{2}\.\d", code):
            parent[code] = div
    return parent


def state_ratio(uf: pd.DataFrame, parent: dict[str, str], var: str) -> dict[tuple[int, str], float]:
    """variável por estabelecimento no estado, por ano e grupo; se o grupo é sigiloso no estado, usa o do pai."""
    e = uf[uf.variavel == "estabelecimentos"].set_index(["ano", "cnae"])["valor"]
    v = uf[(uf.variavel == var) & (uf.status != "sigilo")].set_index(["ano", "cnae"])["valor"]
    out = {}
    for (ano, cnae) in e.index:
        node = cnae
        while node is not None:
            if (ano, node) in v.index and e.get((ano, node), 0) > 0:
                out[(ano, cnae)] = v[(ano, node)] / e[(ano, node)]
                break
            node = parent.get(node)
    return out


def solve(nodes: pd.DataFrame, parent: dict[str, str], children: dict[str, list[str]], ratio: dict, ano: int):
    """nodes: index cnae, colunas valor, status, estab. Devolve dict de grupo -> (est, mín, máx, exato)."""
    pub = {k: v for k, v, s in zip(nodes.index, nodes.valor, nodes.status) if s != "sigilo"}
    estab = nodes["estab"].to_dict()
    floor: dict[str, float] = {}

    def L(n):
        if n in floor:
            return floor[n]
        floor[n] = pub[n] if n in pub else sum(L(c) for c in children.get(n, []) if c in estab)
        return floor[n]

    def w(n):
        kids = [c for c in children.get(n, []) if c in estab]
        if not kids:  # grupo
            return 0.0 if n in pub else estab.get(n, 0) * ratio.get((ano, n), 0.0)
        return sum(w(c) for c in kids if c not in pub)

    res = {}       # grupo -> (estimativa, exato)
    H = {}         # nó exato -> massa oculta abaixo dele (não coberta por descendentes publicados)
    anc = {}       # grupo não exato -> nó exato mais próximo acima
    total = pub.get("Total", np.nan)

    def go(p, est_p, exact_p, A):
        kids = [c for c in children.get(p, []) if c in estab]
        if exact_p:
            A = p
            H[p] = max(est_p - sum(pub[c] if c in pub else L(c) for c in kids), 0.0) if kids else 0.0
        if not kids:
            res[p] = (est_p, exact_p)
            if not exact_p:
                anc[p] = A
            return
        hidden = [c for c in kids if c not in pub]
        known = sum(pub[c] for c in kids if c in pub)
        sobra = max(est_p - known - sum(L(c) for c in hidden), 0.0)
        wts = {c: w(c) for c in hidden}
        tw = sum(wts.values())
        for c in kids:
            if c in pub:
                go(c, pub[c], True, A)
            else:
                share = wts[c] / tw if tw > 0 else 1 / len(hidden)
                go(c, L(c) + sobra * share, exact_p and len(hidden) == 1, A)

    go("Total", total, True, "Total")
    return res, H, anc, total


def main() -> None:
    parent = hierarchy()
    children: dict[str, list[str]] = {}
    for c, p in parent.items():
        children.setdefault(p, []).append(c)
    mapa = pd.read_csv(Path(__file__).resolve().parents[1] / "ref/mapa_cnae_cortes_v5.csv", dtype=str)
    corte_of = dict(zip(mapa.grupo_cnae, mapa.corte))
    mun = pd.read_parquet(CLEAN / "cempre_mun.parquet", columns=["cod_ibge", "ano", "cnae", "variavel", "valor", "status"])
    uf = pd.read_parquet(CLEAN / "cempre_uf.parquet")
    est = mun[mun.variavel == "estabelecimentos"].set_index(["ano", "cod_ibge", "cnae"])["valor"]
    out = []
    for var in VARS:
        ratio = state_ratio(uf, parent, var)
        d = mun[mun.variavel == var].join(est.rename("estab"), on=["ano", "cod_ibge", "cnae"])
        d = d[d.status != "nao_disponivel"]
        for (ano, cod), g in d.groupby(["ano", "cod_ibge"], sort=False):
            g = g.set_index("cnae")
            g = g[(g.estab > 0) | (g.index == "Total")]
            res, H, anc, total = solve(g, parent, children, ratio, ano)
            r = pd.DataFrame([(k, e, x) for k, (e, x) in res.items() if k in corte_of], columns=["cnae", "est", "exato"])
            r["corte"] = r.cnae.map(corte_of)
            r["pub"] = np.where(r.cnae.isin(g.index[g.status != "sigilo"]), r.est, 0.0)
            r["conhecido"] = np.where(r.exato, r.est, 0.0)
            r["A"] = r.cnae.map(anc)
            agg = r.groupby("corte").agg(publicado=("pub", "sum"), conhecido=("conhecido", "sum"), estimativa=("est", "sum"),
                                         grupos_rateio=("exato", lambda s: int((~s).sum()))).reset_index()
            # intervalo: cada nó exato A tem massa oculta H(A) repartida entre os grupos não exatos abaixo dele
            hid = r[~r.exato]
            cortes_de_A = hid.groupby("A")["corte"].agg(set)
            lo = {c: 0.0 for c in agg.corte}; hi = {c: 0.0 for c in agg.corte}
            for A, cs in cortes_de_A.items():
                for c in cs:
                    hi[c] += H.get(A, 0.0)
                    if len(cs) == 1:
                        lo[c] += H.get(A, 0.0)
            agg["minimo"] = agg.conhecido + agg.corte.map(lo)
            agg["maximo"] = agg.conhecido + agg.corte.map(hi)
            agg["ano"], agg["cod_ibge"], agg["variavel"], agg["total_municipio"] = ano, cod, var, total
            out.append(agg)
        print(var, "ok", flush=True)
    df = pd.concat(out, ignore_index=True)
    exato = (df.maximo - df.minimo).abs() < 0.5  # a hierarquia determina o corte inteiro
    df.loc[exato, "estimativa"] = df.loc[exato, "minimo"]
    df["pct_estimado"] = np.where(exato | (df.estimativa <= 0), 0.0, 1 - df.conhecido / df.estimativa)
    df["origem"] = np.where(exato, "calculado_fonte", "estimado")
    # total do município também sigiloso: sem âncora, não se estima (fica vazio); o mínimo continua válido
    sem = df.total_municipio.isna() & (df.origem == "estimado")
    df.loc[sem, ["estimativa", "maximo", "pct_estimado"]] = np.nan
    print("linhas sem total publicado (deixadas vazias):", int(sem.sum()))
    cols = ["cod_ibge", "ano", "corte", "variavel", "estimativa", "publicado", "conhecido", "minimo", "maximo",
            "pct_estimado", "grupos_rateio", "origem", "total_municipio"]
    save(df[cols].sort_values(["variavel", "ano", "cod_ibge", "corte"]), "cempre_mun_corte")
    # coerência: Σ cortes = total do município (a menos de sobras negativas truncadas)
    chk = df.groupby(["variavel", "ano", "cod_ibge"]).agg(s=("estimativa", "sum"), t=("total_municipio", "first"))
    print("máx |Σ cortes − total|:", (chk.s - chk.t).abs().groupby("variavel").max().to_dict())
    print(df.groupby(["variavel", "origem"]).size().unstack())


if __name__ == "__main__":
    main()
