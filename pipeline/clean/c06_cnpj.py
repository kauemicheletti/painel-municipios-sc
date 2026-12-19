"""CNPJ (RFB) staging SC -> data/clean/ind_cnpj.parquet + catalogo_cnpj.csv + ref/mapa_municipio_rfb_ibge.csv

Unidade de contagem: ESTABELECIMENTO (matriz ou filial) localizado no município, pelo CNAE principal do estabelecimento.
"Empresarial" = natureza jurídica do grupo 2 (entidades empresariais: MEI/empresário individual, Ltda, S/A etc.);
fica de fora administração pública (1xxx), entidades sem fins lucrativos (3xxx) e outras.

Porte (RFB, declarado pela empresa; vale para a empresa toda, inclusive filiais):
  MEI = optante MEI na data do snapshot; ME = porte '01' (exceto MEI); EPP = porte '03'; Demais = porte '05'.
  O porte da RFB é o enquadramento por faturamento da LC 123/2006 (ME ≤ R$ 360 mil/ano; EPP ≤ R$ 4,8 milhões/ano).

Dois tipos de indicador:
  1) Posição no snapshot (ano = ano do snapshot): estabelecimentos com situação cadastral ATIVA. calculado_fonte.
  2) Séries anuais 2006–(ano do snapshot − 1), reconstituídas a partir do snapshot:
     aberturas  = data de início de atividade no ano (calculado_fonte);
     baixas     = situação BAIXADA com data da situação no ano (calculado_fonte);
     existentes = início ≤ 31/12 e não baixado até 31/12 (calculado_fonte; inclui inaptos/suspensos, porque o
                  histórico dessas situações não é publicado);
     MEI        = optante MEI em 31/12 pelas datas de opção/exclusão (ESTIMADO: a RFB só publica o último período
                  de opção, então quem entrou e saiu do MEI mais de uma vez fica com histórico incompleto).
  CNPJ com situação NULA são excluídos de tudo.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import CLEAN, REF, ROOT, municipios, save  # noqa: E402
from lib.indicadores import Ind, Registro  # noqa: E402

T = "Empresas — CNPJ (Receita Federal)"
FONTE = "RFB/CNPJ"
CORTES = {"Comércio": "comercio", "Indústria": "industria", "Agropecuária": "agro", "Serviços básicos": "serv_basicos",
          "Serviços técnicos": "serv_tecnicos", "Serviços especializados": "serv_especializados",
          "Tecnologia": "tecnologia", "Hotelaria e Turismo": "turismo", "Fora do escopo": "fora_escopo"}
NOTA_CORTE = ("Corte pelo CNAE principal do estabelecimento (grupo CNAE -> Mapa_CNAE da v5, "
              "pipeline/ref/mapa_cnae_cortes_v5.csv).")
# grafias da RFB que não batem com o IBGE após normalização (conferido manualmente)
MANUAL = {"BALNEARIO DE PICARRAS": "BALNEARIO PICARRAS"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def mapa_municipios(con, stg: Path) -> pd.DataFrame:
    rfb = con.execute(f"""select e.municipio_rfb as cod_rfb, m.descricao as nome_rfb, count(*) as n
        from '{stg.as_posix()}/estabelecimentos*.parquet' e
        left join '{stg.as_posix()}/municipios.parquet' m on m.codigo = e.municipio_rfb
        group by all""").df()
    ibge = municipios()[["cod_ibge", "municipio"]].copy()
    ibge["chave"] = ibge.municipio.map(norm)
    rfb["chave"] = rfb.nome_rfb.map(norm).replace({norm(k): norm(v) for k, v in MANUAL.items()})
    m = rfb.merge(ibge, on="chave", how="left")
    sem = m[m.cod_ibge.isna()]
    if len(sem):
        # erro de cadastro na própria RFB (UF=SC com município de outro estado): descartado e registrado.
        # Se forem muitos, é grafia a corrigir em MANUAL -> para.
        print("DESCARTADOS (UF=SC com município fora de SC na RFB):\n", sem.to_string())
        assert sem.n.sum() <= 50, "muitos estabelecimentos sem par: ajuste MANUAL"
        m = m[m.cod_ibge.notna()].copy()
    assert not m.cod_ibge.duplicated().any(), "dois códigos RFB no mesmo município IBGE"
    assert len(m) == len(ibge), f"{len(m)} municípios RFB com estabelecimentos x {len(ibge)} IBGE"
    m["cod_ibge"] = m.cod_ibge.astype(int)
    m["metodo"] = "nome normalizado (sem acento/pontuação)"
    m.loc[m.nome_rfb.map(norm).isin([norm(k) for k in MANUAL]), "metodo"] = "exceção manual (grafia diferente)"
    out = m[["cod_rfb", "nome_rfb", "cod_ibge", "municipio", "metodo"]].sort_values("cod_ibge")
    out.to_csv(REF / "mapa_municipio_rfb_ibge.csv", index=False, encoding="utf-8")
    return out


def main() -> None:
    stg_root = ROOT / "data/staging/rfb_cnpj"
    meses = [p.name for p in stg_root.iterdir() if p.is_dir()] if stg_root.exists() else []
    if not meses or not (stg_root / max(meses) / "simples.parquet").exists():
        print("(staging do CNPJ incompleto — rode e07_rfb_cnpj.py e e07b_rfb_stage.py; pulando)")
        return
    mes = max(meses)
    stg = stg_root / mes
    ano_snap = int(mes[:4])
    con = duckdb.connect()
    mm = mapa_municipios(con, stg)
    mapa = pd.read_csv(REF / "mapa_cnae_cortes_v5.csv", dtype=str)
    mapa["grupo3"] = mapa.grupo_cnae.str.replace(".", "", regex=False)
    con.register("mapa", mapa[["grupo3", "corte"]])
    con.register("mm", mm[["cod_rfb", "cod_ibge"]])
    S = stg.as_posix()
    # uma linha por estabelecimento com tudo que é preciso (datas vazias '0'/'00000000' -> null)
    con.execute(f"""create table e as
      with s as (select * from '{S}/simples.parquet'),
           emp as (select * from '{S}/empresas*.parquet')
      select mm.cod_ibge,
             coalesce(mapa.corte, 'Sem CNAE válido') as corte,
             substr(emp.natureza_juridica, 1, 1) = '2' as empresarial,
             e.situacao = '02' as ativo,
             e.situacao = '08' as baixado,
             e.matriz_filial = '1' as matriz,
             try_strptime(nullif(e.data_inicio, '0'), '%Y%m%d')::date as dt_inicio,
             try_strptime(nullif(e.data_situacao, '0'), '%Y%m%d')::date as dt_situacao,
             coalesce(s.opcao_mei, 'N') = 'S' as mei_hoje,
             try_strptime(s.data_opcao_mei, '%Y%m%d')::date as dt_mei_in,
             try_strptime(s.data_exclusao_mei, '%Y%m%d')::date as dt_mei_out,
             case when coalesce(s.opcao_mei, 'N') = 'S' then 'mei' when emp.porte = '01' then 'me'
                  when emp.porte = '03' then 'epp' when emp.porte = '05' then 'demais' else 'nao_informado' end as porte
      from '{S}/estabelecimentos*.parquet' e
      join mm on mm.cod_rfb = e.municipio_rfb
      left join emp using (cnpj_basico)
      left join s using (cnpj_basico)
      left join mapa on mapa.grupo3 = substr(e.cnae_principal, 1, 3)
      where e.situacao <> '01'""")
    chk = con.execute("""select count(*), sum(case when dt_inicio is null then 1 else 0 end),
        sum(case when empresarial is null then 1 else 0 end), sum(case when corte = 'Sem CNAE válido' then 1 else 0 end),
        sum(case when baixado and dt_situacao is null then 1 else 0 end) from e""").fetchall()[0]
    print(f"snapshot {mes}: {chk[0]:,} estabelecimentos não nulos | sem data início {chk[1]:,} | sem empresa {chk[2]:,} "
          f"| sem CNAE válido {chk[3]:,} | baixado sem data {chk[4]:,}")

    arq_e = " ; ".join(f"rfb/cnpj/{mes}/Estabelecimentos{i}.zip" for i in range(10))
    arq_emp = " ; ".join(f"rfb/cnpj/{mes}/Empresas{i}.zip" for i in range(10))
    arq_dom = f"rfb/cnpj/{mes}/Municipios.zip"
    ARQ = f"{arq_e} ; {arq_emp} ; {arq_dom}"
    ARQ_S = f"{ARQ} ; rfb/cnpj/{mes}/Simples.zip"
    grid1 = municipios()[["cod_ibge"]].assign(ano=ano_snap)
    anos = list(range(2006, ano_snap))
    gridA = pd.MultiIndex.from_product([municipios().cod_ibge, anos], names=["cod_ibge", "ano"]).to_frame(index=False)
    R = Registro()

    def snap(i, nome, cond, sub, metodo, arq=ARQ):
        d = con.execute(f"select cod_ibge, count(*) as valor from e where ativo and {cond} group by 1").df()
        d = grid1.merge(d, how="left").fillna({"valor": 0})
        R.add(Ind(i, nome + f" — ativos em {mes}", "estabelecimentos", T, FONTE, "calculado_fonte",
                  f"Contagem de estabelecimentos com situação cadastral ATIVA no snapshot {mes} do CNPJ. " + metodo, sub),
              d, arq)

    snap("cnpj_ativos_todos", "Estabelecimentos (todas as naturezas jurídicas)", "true", "Total", "Inclui órgãos públicos e entidades sem fins lucrativos.")
    snap("cnpj_ativos", "Estabelecimentos empresariais", "empresarial", "Total", "Natureza jurídica grupo 2 (entidades empresariais).")
    snap("cnpj_sedes", "Empresas com sede no município (matrizes)", "empresarial and matriz", "Total", "Só matrizes, natureza grupo 2.")
    POR = {"mei": "MEI", "me": "Microempresa (ME, exceto MEI)", "epp": "Empresa de pequeno porte (EPP)",
           "demais": "Demais portes", "nao_informado": "Porte não informado"}
    TXT_P = ("Porte declarado à RFB (LC 123/2006: ME ≤ R$ 360 mil de receita bruta anual; EPP ≤ R$ 4,8 milhões); MEI pela "
             "opção no Simples Nacional. Natureza grupo 2. ")
    for p, n in POR.items():
        snap(f"cnpj_{p}", n, f"empresarial and porte = '{p}'", "Por porte", TXT_P, ARQ_S)
    for corte, k in CORTES.items():
        snap(f"cnpj_{k}", f"Estabelecimentos empresariais — {corte}", f"empresarial and corte = '{corte}'", corte, NOTA_CORTE)
        snap(f"cnpj_mpe_{k}", f"ME + EPP (sem MEI) — {corte}", f"empresarial and corte = '{corte}' and porte in ('me','epp')",
             corte, TXT_P + NOTA_CORTE, ARQ_S)
        snap(f"cnpj_mei_{k}", f"MEI — {corte}", f"empresarial and corte = '{corte}' and porte = 'mei'", corte, TXT_P + NOTA_CORTE, ARQ_S)

    yrs = "(select unnest(range(2006, %d)) as ano)" % ano_snap

    def serie(i, nome, expr, sub, metodo, origem="calculado_fonte", arq=ARQ, cond="true"):
        d = con.execute(f"""select e.cod_ibge, y.ano, count(*) as valor from e join {yrs} y on {expr}
                            where e.empresarial and {cond} group by all""").df()
        d = gridA.merge(d, how="left").fillna({"valor": 0})
        if origem == "estimado":
            d["status"] = "reconstituido"
        R.add(Ind(i, nome, "estabelecimentos", T, FONTE, origem, f"Reconstituído do snapshot {mes} do CNPJ. " + metodo, sub), d, arq)

    ab = "year(e.dt_inicio) = y.ano"
    ex = "e.dt_inicio <= make_date(y.ano,12,31) and not (e.baixado and coalesce(e.dt_situacao, date '1900-01-01') <= make_date(y.ano,12,31))"
    serie("cnpj_aberturas", "Aberturas de estabelecimentos empresariais no ano", ab, "Fluxos",
          "Data de início de atividade no ano (inclui os que depois fecharam).")
    serie("cnpj_baixas", "Baixas de estabelecimentos empresariais no ano", "e.baixado and year(e.dt_situacao) = y.ano", "Fluxos",
          "Situação BAIXADA com data da situação cadastral no ano.")
    serie("cnpj_existentes", "Estabelecimentos empresariais existentes em 31/12", ex, "Total",
          "Abertos até 31/12 e não baixados até 31/12 (inclui inaptos/suspensos: o histórico dessas situações não é publicado).")
    serie("cnpj_mei_existentes", "MEI existentes em 31/12", ex + " and e.dt_mei_in <= make_date(y.ano,12,31) and "
          "(e.dt_mei_out is null or e.dt_mei_out > make_date(y.ano,12,31))", "Por porte",
          "ESTIMADO: optante MEI em 31/12 pelas datas de opção/exclusão do Simples; a RFB só publica o último período de "
          "opção, então reentradas no MEI subestimam anos antigos.", "estimado", ARQ_S)
    for corte, k in CORTES.items():
        serie(f"cnpj_aberturas_{k}", f"Aberturas de estab. empresariais no ano — {corte}", ab, corte,
              "Data de início de atividade no ano; natureza jurídica grupo 2. " + NOTA_CORTE, cond=f"e.corte = '{corte}'")
        serie(f"cnpj_existentes_{k}", f"Estab. empresariais existentes em 31/12 — {corte}", ex, corte,
              "Abertos e não baixados até 31/12; natureza jurídica grupo 2. " + NOTA_CORTE, cond=f"e.corte = '{corte}'")

    out = R.frame()
    save(out, "ind_cnpj")
    R.catalogo().to_csv(CLEAN / "catalogo_cnpj.csv", index=False)
    tot = out[out.indicador.isin(["cnpj_ativos", "cnpj_mei", "cnpj_me", "cnpj_epp", "cnpj_demais"])].groupby("indicador").valor.sum()
    print("SC (snapshot):", tot.astype(int).to_dict())


if __name__ == "__main__":
    main()
