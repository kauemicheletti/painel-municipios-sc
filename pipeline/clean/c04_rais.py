"""RAIS estabelecimentos (staging SC) -> data/clean/rais_mun_corte_porte.parquet

Para cada município × ano × corte × porte: nº de estabelecimentos com vínculo ativo em 31/12 e nº de vínculos ativos.
Tudo é soma de microdados publicados (origem calculado_fonte), sem estimativa.

- Corte: grupo CNAE (3 primeiros dígitos da classe) -> Mapa_CNAE da v5.
- Porte: régua Sebrae por nº de empregados aplicada à quantidade de vínculos ativos DO ESTABELECIMENTO
  (o arquivo público não identifica a empresa, então não é porte da empresa).
  Indústria/construção (regua_empregados 'Indústria/construção'): micro ≤19, pequena 20–99, média 100–499, grande 500+.
  Demais: micro ≤9, pequena 10–49, média 50–99, grande 100+.
- Atenção: a RAIS passou a vir do eSocial; há quebra de série (o número de estabelecimentos declarados muda em 2023).
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import REF, ROOT, municipios, save  # noqa: E402

STG = ROOT / "data" / "staging" / "rais_estab"


def col(cols, *keys):
    for c in cols:
        lc = c.lower()
        if all(k in lc for k in keys):
            return c
    raise KeyError(keys)


def main() -> None:
    mapa = pd.read_csv(REF / "mapa_cnae_cortes_v5.csv", dtype=str)
    mapa["grupo3"] = mapa.grupo_cnae.str.replace(".", "", regex=False)
    mapa["industria"] = mapa.regua_empregados.str.startswith("Indústria")
    mun = municipios()
    con = duckdb.connect()
    con.register("mapa", mapa[["grupo3", "corte", "industria"]])
    con.register("mun", mun[["cod_ibge", "cod_ibge6"]])
    parts = []
    for f in sorted(STG.glob("rais_estab_sc_*.parquet")):
        cols = [r[0] for r in con.execute(f"describe select * from '{f.as_posix()}'").fetchall()]
        c_cnae = col(cols, "cnae 2.0 classe")
        c_vinc = col(cols, "ativos")
        c_mun = col(cols, "munic")
        q = f"""
        with b as (
          select _ano as ano, _arquivo_raw as arquivo_raw,
                 try_cast(trim("{c_mun}") as integer) as m6,
                 substr(regexp_replace("{c_cnae}", '[^0-9]', '', 'g'), 1, 3) as grupo3,
                 try_cast(trim("{c_vinc}") as bigint) as vinc
          from '{f.as_posix()}')
        select b.ano, mun.cod_ibge, coalesce(mapa.corte, 'Sem CNAE válido') as corte,
               case when b.vinc = 0 then 'sem_vinculo'
                    when coalesce(mapa.industria, false) then
                         case when b.vinc <= 19 then 'micro' when b.vinc <= 99 then 'pequena'
                              when b.vinc <= 499 then 'media' else 'grande' end
                    else case when b.vinc <= 9 then 'micro' when b.vinc <= 49 then 'pequena'
                              when b.vinc <= 99 then 'media' else 'grande' end end as porte,
               count(*) as estabelecimentos, sum(b.vinc) as vinculos, any_value(b.arquivo_raw) as arquivo_raw,
               sum(case when b.vinc is null then 1 else 0 end) as linhas_vinc_invalido,
               sum(case when b.m6 is not null and mun.cod_ibge is null then 1 else 0 end) as linhas_mun_desconhecido
        from b left join mapa using (grupo3) left join mun on mun.cod_ibge6 = b.m6
        group by all"""
        d = con.execute(q).df()
        bad = int(d.linhas_vinc_invalido.sum()); unk = int(d.linhas_mun_desconhecido.sum())
        print(f.name, "linhas:", int(d.estabelecimentos.sum()), "vínculos:", int(d.vinculos.sum()),
              "| vínculo inválido:", bad, "| município desconhecido:", unk, flush=True)
        parts.append(d.drop(columns=["linhas_vinc_invalido", "linhas_mun_desconhecido"]))
    df = pd.concat(parts, ignore_index=True)
    assert df.cod_ibge.notna().all(), "município fora da lista do IBGE"
    df["cod_ibge"] = df.cod_ibge.astype(int)
    save(df, "rais_mun_corte_porte")
    print(df[df.corte == "Sem CNAE válido"].groupby("ano").estabelecimentos.sum().to_dict())


if __name__ == "__main__":
    main()
