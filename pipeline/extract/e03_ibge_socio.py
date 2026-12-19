"""Extrai tabelas SIDRA socioeconômicas por município de SC (camada raw, valores como a API devolve).

Cada item de SPECS vira uma consulta: tabela, variáveis, períodos e classificações. Classificações omitidas
= categoria Total (padrão do SIDRA). Os metadados de cada tabela também são guardados (dicionário de códigos).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import fetch_http, read_text  # noqa: E402

API = "https://apisidra.ibge.gov.br/values"
GEO = "n6/in%20n3%2042"

# (id, tabela, variáveis, períodos, classificações | "ALL" = todas as categorias de todas as classificações, descrição)
SPECS = [
    ("pib", "5938", "37,543,498,513,517,6575,525", "all", "", "PIB dos Municípios: PIB, impostos e VAB por atividade (R$ mil correntes)"),
    ("pop_estimada", "6579", "9324", "all", "", "Estimativas de população residente (1º de julho)"),
    ("censo10_pop", "202", "93", "2010", "", "Censo 2010: população residente"),
    ("contagem07_pop", "793", "93", "2007", "", "Contagem da População 2007: população residente"),
    ("censo22_pop_area", "4714", "93,6318,614", "2022", "", "Censo 2022: população, área (km²) e densidade"),
    ("censo22_pop_cresc", "4709", "93,5936,10605", "2022", "", "Censo 2022: população, variação e taxa de crescimento 2010–2022"),
    ("censo22_idade", "9514", "93", "2022", "/c2/6794/c287/all/c286/113635", "Censo 2022: população por idade"),
    ("censo22_situacao", "10211", "93", "2022", "/c2661/32776/c1/all", "Censo 2022: população urbana e rural"),
    ("censo22_envelhec", "10097", "9175,10613,8845", "2022", "/c2661/32776/c1/6795", "Censo 2022: índice de envelhecimento, idade mediana, razão de sexo"),
    ("censo22_alfabet", "10091", "2513", "2022", "/c2/6794/c58/95253/c2661/32776/c1/6795", "Censo 2022: taxa de alfabetização 15+"),
    ("censo22_renda_pc", "10295", "13604,13431,13534", "2022", "", "Censo 2022: rendimento domiciliar per capita médio e mediano"),
    ("censo22_renda_trab", "10289", "13424,13536,13537", "2022", "", "Censo 2022: rendimento médio e mediano de todos os trabalhos"),
    ("censo22_esgoto", "6805", "381", "2022", "ALL", "Censo 2022: domicílios por tipo de esgotamento sanitário"),
    ("censo22_agua", "6803", "381", "2022", "ALL", "Censo 2022: domicílios por abastecimento de água"),
    ("agro17_valor", "6898", "40,1999", "2017", "/c829/46302,46303,46304", "Censo Agro 2017: estabelecimentos com produção e valor da produção"),
    ("agro17_po", "6889", "183,185", "2017", "/c829/46302,46303,46304", "Censo Agro 2017: estabelecimentos e pessoal ocupado"),
]


def classif_all(table: str) -> str:
    p = fetch_http(f"https://servicodados.ibge.gov.br/api/v3/agregados/{table}/metadados",
                   f"ibge/sidra/{table}/metadados.json", "IBGE SIDRA", f"Metadados da tabela {table}")
    meta = json.loads(read_text(p))
    return "".join(f"/c{c['id']}/all" for c in meta["classificacoes"])


def main() -> None:
    for key, t, v, per, cls, desc in SPECS:
        if cls == "ALL":
            cls = classif_all(t)
        else:
            classif_all(t)  # guarda o dicionário mesmo assim
        url = f"{API}/t/{t}/{GEO}/v/{v}/p/{per}{cls}/f/a?formato=csv"
        fetch_http(url, f"ibge/sidra/{t}/{key}.csv", "IBGE SIDRA", desc)
        print(key, "ok", flush=True)


if __name__ == "__main__":
    main()
