"""Indicadores socioeconômicos municipais -> data/clean/ind_socio.parquet + catálogo.

Fontes (todas em data/raw, ver manifest.csv): IBGE SIDRA (população, Censo 2022, PIB, Censo Agro), INEP (Ideb),
DATASUS (SIM, SINASC, CNES), MDS (MI Social).
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, municipios, parse_sidra_value, read_sidra_csv, save  # noqa: E402
from lib.indicadores import Ind, Registro  # noqa: E402
from lib.raw import RAW, read_text  # noqa: E402

R = Registro()
MUN = municipios()
M6 = dict(zip(MUN.cod_ibge6, MUN.cod_ibge))
IBGE = "IBGE"


def sidra(table: str, key: str) -> pd.DataFrame:
    p = RAW / f"ibge/sidra/{table}/{key}.csv.gz"
    df = read_sidra_csv(p)
    df["valor"], df["status"] = parse_sidra_value(df["V"])
    df = df.rename(columns={"D1C": "cod_ibge", "D2C": "var", "D3C": "ano"})
    df["arquivo_raw"] = df.pop("_arquivo_raw")
    return df


def pick(df, var, **cats):
    d = df[df["var"] == var]
    for col, val in cats.items():
        d = d[d[col] == val]
    return d[["cod_ibge", "ano", "valor", "status", "arquivo_raw"]]


def popx(pop: pd.DataFrame) -> pd.DataFrame:
    return pop[["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]].rename(columns={"arquivo_raw": "arq_pop"})


def ratio(num: pd.DataFrame, den: pd.DataFrame, k: float = 1.0) -> pd.DataFrame:
    j = num.merge(den, on=["cod_ibge", "ano"], suffixes=("_n", "_d"))
    j["valor"] = np.where(j.valor_d > 0, k * j.valor_n / j.valor_d, np.nan)
    j["arquivo_raw"] = j.arquivo_raw_n + " ; " + j.arquivo_raw_d if "arquivo_raw_n" in j else ""
    return j[["cod_ibge", "ano", "valor", "arquivo_raw"]]


# ---------------------------------------------------------------- População e território
def populacao() -> pd.DataFrame:
    T = "População e território"
    est = pick(sidra("6579", "pop_estimada"), "9324")
    c07 = pick(sidra("793", "contagem07_pop"), "93")
    c10 = pick(sidra("202", "censo10_pop"), "93")
    a22 = sidra("4714", "censo22_pop_area")
    c22 = pick(a22, "93")
    pop = pd.concat([est, c07, c10, c22]).astype({"cod_ibge": int, "ano": int})
    pop = pop[pop.ano >= 2002]
    # anos sem número oficial (ex.: 2023): interpolação linear entre os anos vizinhos com dado oficial -> estimado
    full = []
    for cod, g in pop.groupby("cod_ibge"):
        g = g.set_index("ano").sort_index()
        idx = range(g.index.min(), max(g.index.max(), 2025) + 1)
        s = g["valor"].reindex(idx)
        interp = s.interpolate(limit_area="inside")
        o = pd.DataFrame({"cod_ibge": cod, "ano": list(idx), "valor": interp.values,
                          "origem": np.where(s.isna(), "estimado", "fonte"),
                          "status": np.where(s.isna(), "interpolado", "publicado"),
                          "arquivo_raw": g["arquivo_raw"].reindex(idx).fillna("interpolação entre anos vizinhos").values})
        full.append(o.dropna(subset=["valor"]))
    pop_all = pd.concat(full)
    R.add(Ind("pop", "População residente", "pessoas", T, IBGE, "fonte",
              "Estimativas anuais (SIDRA 6579, v9324); Contagem 2007 (793); Censos 2010 (202) e 2022 (4714). "
              "Anos sem número oficial (2023) = interpolação linear entre os vizinhos, marcados como estimado."), pop_all)
    R.add(Ind("area_km2", "Área territorial", "km²", T, IBGE, "fonte", "Censo 2022, SIDRA 4714, v6318"), pick(a22, "6318"))
    R.add(Ind("densidade", "Densidade demográfica", "hab/km²", T, IBGE, "fonte", "Censo 2022, SIDRA 4714, v614"),
          pick(a22, "614"))
    R.add(Ind("cresc_pop_10_22", "Taxa de crescimento geométrico 2010–2022", "% a.a.", T, IBGE, "fonte",
              "Censo 2022, SIDRA 4709, v10605"), pick(sidra("4709", "censo22_pop_cresc"), "10605"))
    sit = sidra("10211", "censo22_situacao")
    sit = sit[sit["var"] == "93"]
    urb = sit[sit.D5N == "Urbana"][["cod_ibge", "ano", "valor", "arquivo_raw"]]
    tot = sit[sit.D5N == "Total"][["cod_ibge", "ano", "valor", "arquivo_raw"]]
    R.add(Ind("pct_urbana", "População urbana", "%", T, IBGE, "calculado_fonte",
              "Censo 2022, SIDRA 10211: urbana ÷ total × 100"), ratio(urb, tot, 100))
    env = sidra("10097", "censo22_envelhec")
    env = env[env.D5N == "Total"] if "D5N" in env else env
    for v, i, n, u in [("10613", "idade_mediana", "Idade mediana", "anos"),
                       ("9175", "indice_envelhecimento", "Índice de envelhecimento (60+ ÷ 0–14 × 100)", "razão"),
                       ("8845", "razao_sexo", "Razão de sexo (homens por 100 mulheres)", "razão")]:
        R.add(Ind(i, n, u, T, IBGE, "fonte", f"Censo 2022, SIDRA 10097, v{v}"), pick(env, v))
    idade = sidra("9514", "censo22_idade")
    idade = idade[idade["var"] == "93"]
    nome = idade["D5N"]
    single = idade[nome.str.fullmatch(r"(\d+) anos?|Menos de 1 ano|100 anos ou mais")].copy()
    single["idade"] = single["D5N"].str.extract(r"^(\d+)")[0].fillna("0").astype(int)
    tot = idade[nome == "Total"][["cod_ibge", "ano", "valor", "arquivo_raw"]]
    chk = single.groupby("cod_ibge")["valor"].sum().sort_index()
    assert np.allclose(chk.values, tot.set_index("cod_ibge")["valor"].sort_index().values), "idades simples não somam o total"
    for i, n, lo, hi in [("pct_0_14", "População de 0 a 14 anos", 0, 14), ("pct_15_64", "População de 15 a 64 anos", 15, 64),
                         ("pct_65mais", "População de 65 anos ou mais", 65, 200)]:
        s = single[single.idade.between(lo, hi)].groupby(["cod_ibge", "ano"], as_index=False)["valor"].sum()
        s["arquivo_raw"] = single["arquivo_raw"].iloc[0]
        R.add(Ind(i, n, "%", T, IBGE, "calculado_fonte", f"Censo 2022, SIDRA 9514: Σ idades {lo}–{hi} ÷ total × 100"),
              ratio(s, tot, 100))
    return pop_all


# ---------------------------------------------------------------- Renda e economia
def economia(pop: pd.DataFrame) -> None:
    T = "Renda e economia"
    pib = sidra("5938", "pib")
    pib = pib.astype({"cod_ibge": int, "ano": int})
    for v, i, n in [("37", "pib", "PIB a preços correntes"), ("543", "impostos", "Impostos líquidos sobre produtos"),
                    ("498", "vab_total", "VAB total"), ("513", "vab_agro", "VAB agropecuária"),
                    ("517", "vab_industria", "VAB indústria"),
                    ("6575", "vab_servicos", "VAB serviços (exceto adm. pública)"),
                    ("525", "vab_adm_publica", "VAB administração pública")]:
        d = pick(pib, v)
        d = d[d.status == "publicado"]  # 2022–2023 sem abertura do VAB municipal: vem como '...'
        R.add(Ind(i, n, "R$ mil correntes", T, IBGE, "fonte", f"PIB dos Municípios, SIDRA 5938, v{v}"), d)
    p = pick(pib, "37")
    j = p.merge(popx(pop), on=["cod_ibge", "ano"], suffixes=("", "_pop"))
    j["valor"] = j["valor"] * 1000 / j["valor_pop"]
    j["origem"] = np.where(j["origem"] == "estimado", "calculado_estimado", "calculado_fonte")
    j["arquivo_raw"] = j["arquivo_raw"] + " ; " + j["arq_pop"]
    R.add(Ind("pib_pc", "PIB per capita", "R$ correntes", T, IBGE, "calculado_fonte",
              "PIB (5938, v37) × 1000 ÷ população do ano. Em anos de população interpolada vira calculado_estimado."),
          j[["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]])
    for t, k, v, i, n in [("10295", "censo22_renda_pc", "13431", "renda_pc_media", "Rendimento domiciliar per capita médio"),
                          ("10295", "censo22_renda_pc", "13534", "renda_pc_mediana", "Rendimento domiciliar per capita mediano"),
                          ("10289", "censo22_renda_trab", "13536", "renda_trab_media", "Rendimento médio de todos os trabalhos (14+)"),
                          ("10289", "censo22_renda_trab", "13537", "renda_trab_mediana", "Rendimento mediano de todos os trabalhos (14+)")]:
        R.add(Ind(i, n, "R$/mês (2022)", T, IBGE, "fonte", f"Censo 2022, SIDRA {t}, v{v}"), pick(sidra(t, k), v))
    # Censo Agropecuário 2017
    av = sidra("6898", "agro17_valor")
    po = sidra("6889", "agro17_po")
    tip = "D4N"
    R.add(Ind("agro_estab", "Estabelecimentos agropecuários", "unidades", T, IBGE, "fonte",
              "Censo Agro 2017, SIDRA 6889, v183, total", "Censo Agro 2017"), pick(po[po[tip] == "Total"], "183"))
    R.add(Ind("agro_po", "Pessoal ocupado nos estabelecimentos agropecuários", "pessoas", T, IBGE, "fonte",
              "Censo Agro 2017, SIDRA 6889, v185, total", "Censo Agro 2017"), pick(po[po[tip] == "Total"], "185"))
    R.add(Ind("agro_valor_prod", "Valor da produção agropecuária", "R$ mil (2017)", T, IBGE, "fonte",
              "Censo Agro 2017, SIDRA 6898, v1999, total", "Censo Agro 2017"), pick(av[av[tip] == "Total"], "1999"))
    fam = pick(po[po[tip] == "Agricultura familiar - sim"], "183")
    R.add(Ind("agro_pct_familiar", "Estabelecimentos da agricultura familiar", "%", T, IBGE, "calculado_fonte",
              "Censo Agro 2017, SIDRA 6889: familiar ÷ total × 100", "Censo Agro 2017"),
          ratio(fam, pick(po[po[tip] == "Total"], "183"), 100))


# ---------------------------------------------------------------- Educação
def educacao() -> None:
    T = "Educação"
    R.add(Ind("alfabetizacao", "Taxa de alfabetização (15 anos ou mais)", "%", T, IBGE, "fonte",
              "Censo 2022, SIDRA 10091, v2513"), pick(sidra("10091", "censo22_alfabet"), "2513"))
    for etapa, nome in [("anos_iniciais", "anos iniciais"), ("anos_finais", "anos finais"), ("ensino_medio", "ensino médio")]:
        z = next((RAW / "inep/ideb").glob(f"divulgacao_{etapa}_municipios_*.zip"))
        with zipfile.ZipFile(z) as f:
            n = next(x for x in f.namelist() if x.endswith(".xlsx"))
            df = pd.read_excel(f.open(n), header=9, dtype=str)
        df = df[df.SG_UF == "SC"]
        redes = df.REDE.unique().tolist()
        rede = "Pública" if "Pública" in redes else "Municipal"
        df = df[df.REDE == rede]
        cols = [c for c in df.columns if c.startswith("VL_OBSERVADO_")]
        long = df.melt(id_vars=["CO_MUNICIPIO"], value_vars=cols, var_name="c", value_name="v")
        long["ano"] = long.c.str[-4:].astype(int)
        long["valor"] = pd.to_numeric(long.v.str.replace(",", "."), errors="coerce")
        long = long.dropna(subset=["valor"]).rename(columns={"CO_MUNICIPIO": "cod_ibge"})
        R.add(Ind(f"ideb_{etapa}", f"Ideb — {nome} (rede {rede.lower()})", "índice 0–10", T, "INEP", "fonte",
                  f"INEP, planilha de divulgação do Ideb por município ({z.name}), coluna VL_OBSERVADO_<ano>, REDE = {rede}"),
              long[["cod_ibge", "ano", "valor"]], z.relative_to(RAW).as_posix())


# ---------------------------------------------------------------- Saúde e saneamento
def read_dbc(p: Path, cols: list[str]) -> pd.DataFrame:
    from dbfread import DBF
    from pyreaddbc import dbc2dbf
    fd, tmp = tempfile.mkstemp(suffix=".dbf"); os.close(fd)
    try:
        dbc2dbf(str(p), tmp)
        return pd.DataFrame(iter(DBF(tmp, encoding="latin-1", load=True)))[cols]
    finally:
        os.remove(tmp)


def saude(pop: pd.DataFrame) -> None:
    T = "Saúde e saneamento"
    nv, ob, lt = [], [], []
    for p in sorted((RAW / "datasus/sinasc").glob("*.DBC")):
        d = read_dbc(p, ["CODMUNRES"])
        y = int(p.stem[-4:])
        g = d.groupby("CODMUNRES").size().rename("valor").reset_index()
        g["ano"] = y; g["arquivo_raw"] = p.relative_to(RAW).as_posix(); nv.append(g)
    for p in sorted((RAW / "datasus/sim").glob("*.DBC")):
        d = read_dbc(p, ["CODMUNRES", "IDADE"])
        y = int(p.stem[-4:])
        idade = d.IDADE.astype(str).str.strip()
        inf = idade.str[0].isin(list("0123")) | (idade == "400")  # < 1 ano (unidade: min, h, dias, meses)
        g = d[inf].groupby("CODMUNRES").size().rename("valor").reset_index()
        g["ano"] = y; g["arquivo_raw"] = p.relative_to(RAW).as_posix(); ob.append(g)
    for p in sorted((RAW / "datasus/cnes_lt").glob("*.DBC")):
        d = read_dbc(p, ["CODUFMUN", "QT_EXIST", "QT_SUS"])
        y = 2000 + int(p.stem[4:6])
        g = d.groupby("CODUFMUN")[["QT_EXIST", "QT_SUS"]].sum().reset_index().rename(columns={"CODUFMUN": "CODMUNRES"})
        g["ano"] = y; g["arquivo_raw"] = p.relative_to(RAW).as_posix(); lt.append(g)

    def fix(df):
        df["cod_ibge"] = pd.to_numeric(df.CODMUNRES.astype(str).str[:6], errors="coerce").map(M6)
        return df.dropna(subset=["cod_ibge"])

    nv, ob, lt = fix(pd.concat(nv)), fix(pd.concat(ob)), fix(pd.concat(lt))
    # municípios sem registro no ano = 0 (o arquivo cobre todo o estado)
    grid = pd.MultiIndex.from_product([MUN.cod_ibge, sorted(nv.ano.unique())], names=["cod_ibge", "ano"]).to_frame(index=False)
    nv = grid.merge(nv, how="left").fillna({"valor": 0}); nv["arquivo_raw"] = nv.groupby("ano")["arquivo_raw"].transform("first")
    ob = grid.merge(ob, how="left").fillna({"valor": 0}); ob["arquivo_raw"] = ob.groupby("ano")["arquivo_raw"].transform("first")
    R.add(Ind("nascidos_vivos", "Nascidos vivos (residência da mãe)", "nascimentos", T, "DATASUS/SINASC", "calculado_fonte",
              "Contagem de registros do SINASC (DNSC<ano>.dbc) por CODMUNRES"), nv)
    R.add(Ind("obitos_infantis", "Óbitos de menores de 1 ano (residência)", "óbitos", T, "DATASUS/SIM", "calculado_fonte",
              "Contagem de registros do SIM (DOSC<ano>.dbc) com IDADE < 1 ano (códigos 0xx–3xx e 400), por CODMUNRES"), ob)
    j = ob.merge(nv, on=["cod_ibge", "ano"], suffixes=("_o", "_n"))
    j["valor"] = np.where(j.valor_n > 0, 1000 * j.valor_o / j.valor_n, np.nan)
    j["arquivo_raw"] = j.arquivo_raw_o + " ; " + j.arquivo_raw_n
    R.add(Ind("mort_infantil", "Taxa de mortalidade infantil", "por mil nascidos vivos", T, "DATASUS", "calculado_fonte",
              "Óbitos < 1 ano ÷ nascidos vivos × 1000 (método direto). Atenção: instável em municípios pequenos."),
          j[["cod_ibge", "ano", "valor", "arquivo_raw"]])
    lt = grid.merge(lt, how="left").dropna(subset=["arquivo_raw"])
    lt = grid[grid.ano.isin(lt.ano.unique())].merge(lt, how="left").fillna({"QT_EXIST": 0, "QT_SUS": 0})
    lt["arquivo_raw"] = lt.groupby("ano")["arquivo_raw"].transform("first")
    R.add(Ind("leitos", "Leitos de internação existentes (dez.)", "leitos", T, "DATASUS/CNES", "calculado_fonte",
              "Σ QT_EXIST no CNES-LT, competência dezembro"), lt.rename(columns={"QT_EXIST": "valor"}))
    R.add(Ind("leitos_sus", "Leitos SUS (dez.)", "leitos", T, "DATASUS/CNES", "calculado_fonte",
              "Σ QT_SUS no CNES-LT, competência dezembro"), lt.rename(columns={"QT_SUS": "valor"}))
    pj = lt.merge(popx(pop), on=["cod_ibge", "ano"])
    pj["valor"] = 1000 * pj["QT_EXIST"] / pj["valor"]
    pj["origem"] = np.where(pj.origem == "estimado", "calculado_estimado", "calculado_fonte")
    pj["arquivo_raw"] = pj["arquivo_raw"] + " ; " + pj["arq_pop"]
    R.add(Ind("leitos_por_mil", "Leitos por mil habitantes", "leitos/mil hab", T, "DATASUS/CNES + IBGE", "calculado_fonte",
              "Leitos existentes ÷ população × 1000"), pj[["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]])
    es = sidra("6805", "censo22_esgoto"); es = es[es["var"] == "381"]
    ag = sidra("6803", "censo22_agua"); ag = ag[ag["var"] == "381"]
    sel = lambda d, n: d[d.D4N == n][["cod_ibge", "ano", "valor", "arquivo_raw"]]  # noqa: E731
    R.add(Ind("pct_esgoto_rede", "Domicílios com esgoto em rede geral, pluvial ou fossa ligada à rede", "%", T, IBGE,
              "calculado_fonte", "Censo 2022, SIDRA 6805: categoria 'Rede geral, rede pluvial ou fossa ligada à rede' ÷ total"),
          ratio(sel(es, "Rede geral, rede pluvial ou fossa ligada à rede"), sel(es, "Total"), 100))
    R.add(Ind("pct_agua_rede", "Domicílios que usam a rede geral de água como forma principal", "%", T, IBGE,
              "calculado_fonte", "Censo 2022, SIDRA 6803: 'Possui ligação à rede geral e a utiliza como forma principal' ÷ total"),
          ratio(sel(ag, "Possui ligação à rede geral e a utiliza como forma principal"), sel(ag, "Total"), 100))


# ---------------------------------------------------------------- Assistência social (MDS)
def assistencia(pop: pd.DataFrame) -> None:
    import json
    T = "Assistência social"
    rows = []
    for p in sorted((RAW / "mds/misocial").glob("sc_*.json.gz")):
        for d in json.loads(read_text(p))["response"]["docs"]:
            d = {k: v for k, v in d.items()}
            d["_arq"] = p.relative_to(RAW).as_posix()
            d["_ano"] = int(p.name[3:7])
            rows.append(d)
    df = pd.DataFrame(rows)
    df["cod_ibge"] = pd.to_numeric(df.codigo_ibge, errors="coerce").astype(int).map(M6)
    campos = [("cadun_qtd_familias_cadastradas_i", "cadunico_familias", "Famílias no Cadastro Único", "famílias"),
              ("cadun_qtd_pessoas_cadastradas_i", "cadunico_pessoas", "Pessoas no Cadastro Único", "pessoas"),
              ("qtd_familias_beneficiarias_bolsa_familia_i", "bolsa_familias", "Famílias beneficiárias do Bolsa Família", "famílias"),
              ("valor_repassado_bolsa_familia_f", "bolsa_valor", "Valor repassado pelo Bolsa Família (mês)", "R$"),
              ("bpc_ben_i", "bpc_beneficios", "Benefícios de Prestação Continuada (BPC)", "benefícios")]
    for campo, i, n, u in campos:
        if campo not in df:
            continue
        d = df[["cod_ibge", "_ano", campo, "_arq"]].rename(columns={"_ano": "ano", campo: "valor", "_arq": "arquivo_raw"})
        d = d.dropna(subset=["valor"])
        R.add(Ind(i, n, u, T, "MDS/SAGI", "fonte", f"MI Social (SAGI/MDS), campo {campo}, mês de dezembro"), d)
        if i == "cadunico_pessoas":
            pj = d.merge(popx(pop), on=["cod_ibge", "ano"], suffixes=("", "_p"))
            pj["valor"] = 100 * pj.valor / pj.valor_p
            pj["origem"] = np.where(pj.origem == "estimado", "calculado_estimado", "calculado_fonte")
            pj["arquivo_raw"] = pj["arquivo_raw"] + " ; " + pj["arq_pop"]
            R.add(Ind("pct_pop_cadunico", "População no Cadastro Único", "% da população", T, "MDS + IBGE",
                      "calculado_fonte", "Pessoas no CadÚnico ÷ população × 100"),
                  pj[["cod_ibge", "ano", "valor", "origem", "arquivo_raw"]])


def main() -> None:
    pop = populacao()
    economia(pop)
    educacao()
    saude(pop)
    assistencia(pop)
    df = R.frame()
    assert set(df.cod_ibge) <= set(MUN.cod_ibge), "código de município desconhecido"
    save(df, "ind_socio")
    R.catalogo().to_csv(CLEAN / "catalogo_socio.csv", index=False)
    sys.stdout.reconfigure(encoding="utf-8")
    print(df.groupby(["indicador", "origem"]).agg(n=("valor", "size"), anos=("ano", lambda s: f"{s.min()}–{s.max()}")).to_string())


if __name__ == "__main__":
    main()
