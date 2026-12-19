"""Estrutura padrão dos indicadores municipais (formato longo) e do catálogo (dicionário de dados).

Cada linha de indicador: cod_ibge, ano, indicador, valor, origem, status, arquivo_raw.
`origem` (classificação pedida pelo usuário):
  fonte              — número exatamente como a fonte publica (só muda o tipo para número)
  calculado_fonte    — conta exata a partir de dados da fonte (soma de microdados, razão, per capita, %)
  estimado           — número que a fonte não publica e que foi estimado (método no catálogo)
  calculado_estimado — conta que usa ao menos um número estimado
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import pandas as pd

ORIGENS = ["fonte", "calculado_fonte", "estimado", "calculado_estimado"]
COLS = ["cod_ibge", "ano", "indicador", "valor", "minimo", "maximo", "origem", "status", "arquivo_raw"]


@dataclass
class Ind:
    id: str
    nome: str
    unidade: str
    tema: str
    fonte: str
    origem: str
    metodo: str  # como sai da fonte: tabela/variável/campo ou fórmula
    subtema: str = ""


class Registro:
    def __init__(self) -> None:
        self.parts: list[pd.DataFrame] = []
        self.cat: dict[str, Ind] = {}

    def add(self, ind: Ind, df: pd.DataFrame, arquivo: str | pd.Series = "") -> None:
        """df precisa de cod_ibge, ano, valor; opcionalmente status, origem, arquivo_raw (por linha)."""
        assert ind.origem in ORIGENS, ind
        d = df.copy()
        d["indicador"] = ind.id
        if "origem" not in d:
            d["origem"] = ind.origem
        if "status" not in d:
            d["status"] = "publicado"
        if "arquivo_raw" not in d:
            d["arquivo_raw"] = arquivo
        for c in ("minimo", "maximo"):
            d[c] = pd.to_numeric(d[c], errors="coerce").astype(float) if c in d else float("nan")
        d["cod_ibge"] = d["cod_ibge"].astype(int)
        d["ano"] = d["ano"].astype(int)
        d["valor"] = pd.to_numeric(d["valor"], errors="coerce").astype(float)
        assert not d.duplicated(["cod_ibge", "ano"]).any(), f"duplicado em {ind.id}"
        assert set(d["origem"]) <= set(ORIGENS)
        self.parts.append(d[COLS])
        self.cat[ind.id] = ind

    def frame(self) -> pd.DataFrame:
        return pd.concat(self.parts, ignore_index=True)

    def catalogo(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(i) for i in self.cat.values()])
