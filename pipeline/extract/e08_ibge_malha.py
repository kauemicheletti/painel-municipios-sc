"""Malha municipal de SC (IBGE, API de malhas v3) para o mapa do painel. GeoJSON, qualidade intermediária."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import build_manifest, fetch_http  # noqa: E402

URL = ("https://servicodados.ibge.gov.br/api/v3/malhas/estados/42?formato=application/vnd.geo%2Bjson"
       "&qualidade=intermediaria&intrarregiao=municipio")

if __name__ == "__main__":
    p = fetch_http(URL, "ibge/malhas/sc_municipios.geojson", "IBGE - API de malhas v3",
                   "Malha municipal de SC (GeoJSON, qualidade intermediária), usada só para desenhar o mapa")
    print(p, p.stat().st_size)
    build_manifest()
