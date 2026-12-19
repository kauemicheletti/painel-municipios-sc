"""Monta a camada final (mart) e os dados do dashboard.

Saídas:
- data/mart/indicadores.parquet  — formato longo: cod_ibge, ano, indicador, valor, minimo, maximo, origem, status, arquivo_raw
- data/mart/catalogo.csv         — dicionário de cada indicador (nome, unidade, tema, fonte, origem, método, agregação)
- data/mart/municipios.csv       — municípios e regiões
- dashboard/data/data.js         — versão compacta para o navegador
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, REF, ROOT, municipios  # noqa: E402
from lib.indicadores import Ind, Registro  # noqa: E402
from lib.raw import RAW, build_manifest  # noqa: E402

MART = ROOT / "data" / "mart"
CORTES = {"Comércio": "comercio", "Indústria": "industria", "Agropecuária": "agro", "Serviços básicos": "serv_basicos",
          "Serviços técnicos": "serv_tecnicos", "Serviços especializados": "serv_especializados",
          "Tecnologia": "tecnologia", "Hotelaria e Turismo": "turismo", "Fora do escopo": "fora_escopo"}
PORTES = {"micro": "Micro", "pequena": "Pequena", "media": "Média", "grande": "Grande"}
NOTA_CORTE = ("Corte setorial = grupos CNAE 2.0 conforme Mapa_CNAE da planilha v5 (Eurostat KIS/LKIS, setor TIC "
              "OCDE/IBGE, ACT IPEA/MTur); ver pipeline/ref/mapa_cnae_cortes_v5.csv.")


def cempre(R: Registro) -> None:
    T = "Empresas e emprego — CEMPRE (IBGE)"
    mun = pd.read_parquet(CLEAN / "cempre_mun.parquet")
    tot = mun[(mun.nivel == 0) & (mun.status != "nao_disponivel")]
    for v, i, n, u in [("estabelecimentos", "cempre_estab", "Unidades locais (estabelecimentos) — total", "unidades"),
                       ("pessoal_ocupado", "cempre_po", "Pessoal ocupado — total", "pessoas"),
                       ("assalariados", "cempre_assal", "Pessoal assalariado — total", "pessoas"),
                       ("salarios_mil", "cempre_salarios", "Salários e outras remunerações — total", "R$ mil correntes")]:
        d = tot[tot.variavel == v][["cod_ibge", "ano", "valor", "status", "_arquivo_raw"]].rename(columns={"_arquivo_raw": "arquivo_raw"})
        R.add(Ind(i, n, u, T, "IBGE/CEMPRE", "fonte", f"SIDRA 6450 (2006–2021) e 9528 (2022–2024), linha Total, v{ {'estabelecimentos':706,'pessoal_ocupado':707,'assalariados':708,'salarios_mil':662}[v] }",
                  "Total"), d)
    g = mun[(mun.nivel == 3) & (mun.variavel == "estabelecimentos") & (mun.status != "nao_disponivel")]
    est = g.groupby(["cod_ibge", "ano", "corte"], as_index=False).agg(valor=("valor", "sum"), arquivo_raw=("_arquivo_raw", "first"))
    cc = pd.read_parquet(CLEAN / "cempre_mun_corte.parquet")
    # rastreio de cada estimativa: arquivo municipal do ano + arquivo estadual (médias usadas no rateio)
    arq_mun = mun[mun.nivel == 3].drop_duplicates(["ano", "cod_ibge"]).set_index(["ano", "cod_ibge"])["_arquivo_raw"]
    cc = cc.join(arq_mun.rename("arquivo_raw"), on=["ano", "cod_ibge"])
    cc["arquivo_raw"] = cc["arquivo_raw"] + " ; " + cc["ano"].map(
        lambda a: f"ibge/sidra/{6450 if a <= 2021 else 9528}/uf42_{a}.csv.gz")
    for corte, k in CORTES.items():
        R.add(Ind(f"cempre_estab_{k}", f"Estabelecimentos — {corte}", "unidades", T, "IBGE/CEMPRE", "calculado_fonte",
                  "Σ das unidades locais dos grupos CNAE do corte (100% publicadas). " + NOTA_CORTE, corte),
              est[est.corte == corte])
        for v, i, n, u in [("pessoal_ocupado", "po", "Pessoal ocupado", "pessoas"),
                           ("assalariados", "assal", "Pessoal assalariado", "pessoas")]:
            d = cc[(cc.corte == corte) & (cc.variavel == v)].rename(columns={"estimativa": "valor"})
            d = d.assign(status=np.where(d.origem == "estimado", "rateio_sigilo", "publicado_ou_deduzido"))
            R.add(Ind(f"cempre_{i}_{k}", f"{n} — {corte}", u, T, "IBGE/CEMPRE", "estimado",
                      "Σ dos grupos do corte. Grupos sigilosos ('X'): dedução exata pela hierarquia CNAE publicada no "
                      "município quando possível; senão rateio da sobra proporcional a estab. × média estadual por estab. "
                      "Cada valor traz mínimo e máximo possíveis. Linhas exatas têm origem calculado_fonte. " + NOTA_CORTE, corte),
                  d[["cod_ibge", "ano", "valor", "minimo", "maximo", "origem", "status", "arquivo_raw"]])


def rais(R: Registro) -> None:
    T = "Empresas e emprego — RAIS (MTE)"
    df = pd.read_parquet(CLEAN / "rais_mun_corte_porte.parquet")
    df = df[df.porte != "sem_vinculo"]
    MET = ("Soma dos microdados de estabelecimentos da RAIS (vínculos ativos em 31/12). Só estabelecimentos com ≥1 "
           "vínculo. Quebra de série em 2023 (eSocial). ")
    grid = pd.MultiIndex.from_product([municipios().cod_ibge, sorted(df.ano.unique())], names=["cod_ibge", "ano"]).to_frame(index=False)
    arq = df.groupby("ano")["arquivo_raw"].first()

    def add(mask, i, n, sub, extra=""):
        d = df[mask].groupby(["cod_ibge", "ano"], as_index=False)[["estabelecimentos", "vinculos"]].sum()
        d = grid.merge(d, how="left").fillna(0)
        d["arquivo_raw"] = d.ano.map(arq)
        R.add(Ind(f"rais_vinc_{i}", f"Empregos formais (vínculos) — {n}", "vínculos", T, "MTE/RAIS", "calculado_fonte",
                  MET + extra, sub), d.rename(columns={"vinculos": "valor"})[["cod_ibge", "ano", "valor", "arquivo_raw"]])
        R.add(Ind(f"rais_estab_{i}", f"Estabelecimentos empregadores — {n}", "estabelecimentos", T, "MTE/RAIS",
                  "calculado_fonte", MET + extra, sub),
              d.rename(columns={"estabelecimentos": "valor"})[["cod_ibge", "ano", "valor", "arquivo_raw"]])

    PORTE_TXT = ("Porte do ESTABELECIMENTO pela régua Sebrae de empregados (indústria/construção: micro ≤19, pequena 20–99, "
                 "média 100–499; demais: micro ≤9, pequena 10–49, média 50–99). ")
    add(df.ano > 0, "total", "total", "Total")
    for p, n in PORTES.items():
        add(df.porte == p, p, f"porte {n.lower()}", "Por porte", PORTE_TXT)
    for corte, k in CORTES.items():
        add(df.corte == corte, k, corte, corte, NOTA_CORTE)
        add((df.corte == corte) & df.porte.isin(["pequena", "media"]), f"pm_{k}", f"{corte}, pequenas e médias", corte,
            PORTE_TXT + NOTA_CORTE)


def extra(R: Registro, nome: str) -> None:
    """Indicadores já prontos em data/clean/ind_<nome>.parquet + catalogo_<nome>.csv (finanças, cnpj)."""
    p = CLEAN / f"ind_{nome}.parquet"
    if not p.exists():
        print(f"({nome} ainda não processado — pulando)")
        return
    df = pd.read_parquet(p)
    cat = pd.read_csv(CLEAN / f"catalogo_{nome}.csv", dtype=str).fillna("")
    for _, c in cat.iterrows():
        R.add(Ind(**c.to_dict()), df[df.indicador == c.id].drop(columns="indicador"))


def main() -> None:
    R = Registro()
    soc = pd.read_parquet(CLEAN / "ind_socio.parquet")
    cat = pd.read_csv(CLEAN / "catalogo_socio.csv").fillna("")
    for _, c in cat.iterrows():
        R.add(Ind(**c.to_dict()), soc[soc.indicador == c.id].drop(columns="indicador"))
    cempre(R)
    rais(R)
    extra(R, "cnpj")
    extra(R, "financas")
    df = R.frame()
    for c in ("minimo", "maximo"):
        if c not in df:
            df[c] = np.nan
    catalogo = R.catalogo()
    aditivo = catalogo.unidade.isin(["pessoas", "unidades", "vínculos", "estabelecimentos", "nascimentos", "óbitos", "leitos",
                                     "famílias", "benefícios", "km²", "R$ mil correntes", "R$ mil (2017)", "R$", "R$ correntes (soma)"])
    catalogo["agregacao"] = np.where(aditivo, "soma", "nenhuma")
    catalogo = enriquecer(catalogo, sidra_meta())
    MART.mkdir(parents=True, exist_ok=True)
    df.to_parquet(MART / "indicadores.parquet", index=False)
    catalogo.to_csv(MART / "catalogo.csv", index=False, encoding="utf-8-sig")
    mun = municipios()
    mun.to_csv(MART / "municipios.csv", index=False, encoding="utf-8-sig")
    man = build_manifest()
    print("indicadores:", len(catalogo), "| valores:", len(df))
    print(df.groupby("origem").size().to_dict())
    js(df, catalogo, mun, pd.read_csv(man))


# ------------------------------------------------------------------ rastreabilidade: tabelas, variáveis, filtros
TABELAS_FIXAS = {  # pasta do arquivo bruto -> nome da base na fonte (as pastas são criadas pelos scripts de extract)
    "mte/rais": "MTE/PDET — RAIS, microdados de Estabelecimentos (arquivo nacional anual)",
    "mte/rais/layouts": "MTE/PDET — RAIS, dicionário (layout) dos microdados",
    "datasus/sim": "DATASUS — SIM, Declarações de Óbito (DO) de SC, arquivo anual .dbc",
    "datasus/sinasc": "DATASUS — SINASC, Declarações de Nascido Vivo (DN) de SC, arquivo anual .dbc",
    "datasus/cnes_lt": "DATASUS — CNES, Leitos (LT) de SC, competência dezembro, .dbc",
    "inep/ideb": "INEP — Ideb, planilha de divulgação por município (edição 2025)",
    "mds/misocial": "MDS/SAGI — MI Social (API), todos os municípios de SC no mês de dezembro",
    "tesouro/siconfi/dca_I-C": "Tesouro/Siconfi — DCA Anexo I-C (Receitas Orçamentárias), um arquivo por município e ano",
    "tesouro/siconfi/dca_I-E": "Tesouro/Siconfi — DCA Anexo I-E (Despesas por Função), um arquivo por município e ano",
    "rfb/cnpj": "Receita Federal — Dados Abertos do CNPJ (snapshot mensal)",
    "ibge/localidades": "IBGE — API de localidades (municípios de SC)",
    "ibge/malhas": "IBGE — API de malhas v3 (limites municipais de SC)",
}


def chave_tabela(arquivo: str) -> str:
    """Pasta que identifica a base de um arquivo bruto (a mesma regra está no index.html)."""
    p = arquivo.split("/")[:-1]
    if p[:2] == ["ibge", "sidra"]:
        return "/".join(p[:3])
    if re.fullmatch(r"(19|20)\d\d(-\d\d)?", p[-1]):
        p = p[:-1]
    return "/".join(p)


def sidra_meta() -> dict:
    out = {}
    for f in (RAW / "ibge/sidra").glob("*/metadados.json.gz"):
        out[f.parent.name] = json.loads(gzip.open(f).read().decode("utf-8"))
    return out


def tabelas(man: pd.DataFrame, meta: dict) -> dict:
    out = {}
    for k in sorted(man.arquivo.map(chave_tabela).unique()):
        if k.startswith("ibge/sidra/"):
            t = k.split("/")[2]
            out[k] = f"IBGE/SIDRA — Tabela {t}: {meta[t]['nome']}" if t in meta else f"IBGE/SIDRA — Tabela {t}"
        else:
            out[k] = TABELAS_FIXAS.get(k, k)
    return out


def enriquecer(cat: pd.DataFrame, meta: dict) -> pd.DataFrame:
    """variaveis: nomes oficiais (metadados SIDRA) das variáveis citadas no método; filtro_cnae: grupos do corte."""
    vnome = {(t, str(v["id"])): f"{v['nome']} ({v['unidade']})" for t, m in meta.items() for v in m["variaveis"]}
    mapa = pd.read_csv(REF / "mapa_cnae_cortes_v5.csv", dtype=str)
    grupos = mapa.groupby("corte").grupo_cnae.apply(lambda s: ", ".join(sorted(s))).to_dict()
    var, filt = [], []
    for c in cat.itertuples():
        ts = [t for t in dict.fromkeys(re.findall(r"\b(\d{3,5})\b", c.metodo)) if t in meta]
        vs = re.findall(r"\bv(\d{2,6})", c.metodo)
        var.append("; ".join(f"v{v} = {vnome[(t, v)]} [tabela {t}]" for v in vs for t in ts if (t, v) in vnome))
        filt.append(f"Grupos CNAE 2.0 do corte '{c.subtema}': {grupos[c.subtema]}" if c.subtema in grupos else "")
    # CEMPRE: variável e categorias CNAE (classificação 12762) do indicador, por tabela, para montar o link
    # de consulta só com as células que entram na conta (ids lidos dos metadados oficiais).
    cat12762 = {t: {x["nome"].split(" ")[0]: x["id"] for c in meta[t]["classificacoes"] if c["id"] == 12762
                    for x in c["categorias"]} for t in ("6450", "9528") if t in meta}
    cvar = {"estab": "706", "po": "707", "assal": "708", "salarios": "662"}
    sf = []
    for c in cat.itertuples():
        m = re.fullmatch(r"cempre_(estab|po|assal|salarios)(?:_(.+))?", c.id)
        if not m:
            sf.append(""); continue
        if m.group(2) is None:
            ids = {t: str(d["Total"]) for t, d in cat12762.items()}
        else:
            gs = mapa[mapa.corte == c.subtema].grupo_cnae
            ids = {t: ",".join(str(d[g]) for g in sorted(gs) if g in d) for t, d in cat12762.items()}
        sf.append(json.dumps({"v": cvar[m.group(1)], "c12762": ids}))
    return cat.assign(variaveis=var, filtro_cnae=filt, sidra_filtro=sf)


def mapa_svg(largura: int = 900) -> dict:
    """GeoJSON do IBGE -> caminhos SVG (projeção equiretangular com correção de latitude)."""
    g = json.loads(gzip.open(RAW / "ibge/malhas/sc_municipios.geojson.gz").read().decode("utf-8"))
    polys = {}
    for f in g["features"]:
        geo = f["geometry"]
        polys[int(f["properties"]["codarea"])] = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
    pts = np.array([p for ps in polys.values() for poly in ps for ring in poly for p in ring])
    lon0, lat0, lat1 = pts[:, 0].min(), pts[:, 1].max(), pts[:, 1].min()
    kx = np.cos(np.radians((lat0 + lat1) / 2))
    s = largura / ((pts[:, 0].max() - lon0) * kx)
    altura = (lat0 - lat1) * s
    paths = {}
    for cod, ps in polys.items():
        d = []
        for poly in ps:
            for ring in poly:
                xy = [(round((x - lon0) * kx * s, 1), round((lat0 - y) * s, 1)) for x, y in ring]
                xy = [p for i, p in enumerate(xy) if i == 0 or p != xy[i - 1]]
                d.append("M" + "L".join(f"{x:g} {y:g}" for x, y in xy) + "Z")
        paths[cod] = "".join(d)
    return {"w": largura, "h": round(float(altura), 1), "p": paths}


def js(df: pd.DataFrame, cat: pd.DataFrame, mun: pd.DataFrame, man: pd.DataFrame) -> None:
    """Formato compacto: por indicador e ano, um vetor de valores na ordem de `municipios`.
    origem/min/máx só aparecem onde diferem do padrão do indicador."""
    order = {c: i for i, c in enumerate(mun.cod_ibge)}
    origens = ["fonte", "calculado_fonte", "estimado", "calculado_estimado"]
    out = {}
    for ind, g in df.groupby("indicador", sort=False):
        base = cat.set_index("id").at[ind, "origem"]
        years = {}
        for ano, h in g.groupby("ano"):
            n = len(mun)
            vals = [None] * n
            idx = h.cod_ibge.map(order).to_numpy()
            v = h.valor.to_numpy()
            for i, x in zip(idx, v):
                vals[i] = None if pd.isna(x) else float(f"{x:.6g}")
            entry = {"v": vals}
            arqs_y = sorted(set(a.strip() for s in h.arquivo_raw.dropna() for a in str(s).split(" ; ")))
            per_mun = h.arquivo_raw.nunique() > 1
            if not per_mun:  # mesmo(s) arquivo(s) bruto(s) para todos os municípios deste indicador-ano
                entry["a"] = arqs_y
            else:  # arquivo varia por município (CEMPRE em lotes, Siconfi): "a" = combinações, "ai" = índice por município
                combos = sorted(h.arquivo_raw.dropna().astype(str).unique())
                pos = {c: k for k, c in enumerate(combos)}
                ai = [-1] * len(mun)
                for i, s in zip(idx, h.arquivo_raw):
                    if pd.notna(s):
                        ai[i] = pos[str(s)]
                entry["a"], entry["ai"] = combos, ai
            o = h.origem.to_numpy()
            if (o != base).any():
                entry["o"] = {int(i): origens.index(x) for i, x in zip(idx, o) if x != base}
            if h.minimo.notna().any():
                entry["lo"] = {int(i): float(f"{x:.6g}") for i, x, oo in zip(idx, h.minimo, o) if pd.notna(x) and oo != "calculado_fonte"}
                entry["hi"] = {int(i): float(f"{x:.6g}") for i, x, oo in zip(idx, h.maximo, o) if pd.notna(x) and oo != "calculado_fonte"}
            years[int(ano)] = entry
        out[ind] = years
    data = {
        "gerado_em": pd.Timestamp.now().strftime("%d/%m/%Y"),
        "municipios": mun.to_dict(orient="records"),
        "catalogo": cat.to_dict(orient="records"),
        "valores": out,
        "fontes": man[["arquivo", "fonte", "url", "baixado_em_utc", "sha256_original"]].to_dict(orient="records"),
        "tabelas": tabelas(man, sidra_meta()),
        "mapa": mapa_svg(),
    }
    dash = ROOT / "dashboard" / "data"
    dash.mkdir(parents=True, exist_ok=True)
    txt = "window.DATA=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";"
    (dash / "data.js").write_text(txt, encoding="utf-8")
    print(f"dashboard/data/data.js: {len(txt) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
