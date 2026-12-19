"""Roda o pipeline inteiro, na ordem. Downloads já feitos são reaproveitados (só baixa o que falta).

Uso:  .venv\\Scripts\\python -I pipeline\\run_all.py            (tudo)
      .venv\\Scripts\\python -I pipeline\\run_all.py --sem-download
      ... --auditoria   (acrescenta a auditoria amostral contra as fontes ao vivo; ver docs/03_auditoria_amostral.md)
Para atualizar um arquivo bruto: apague-o (e seu .meta.json) em data/raw e rode de novo.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
EXTRACT = ["extract/e01_ibge_base.py", "extract/e02_rais_download.py", "extract/e02b_rais_stage.py",
           "extract/e03_ibge_socio.py", "extract/e04_inep_mds.py", "extract/e05_siconfi.py", "extract/e06_datasus.py",
           "extract/e07_rfb_cnpj.py", "extract/e07b_rfb_stage.py", "extract/e08_ibge_malha.py"]
BUILD = ["clean/c01_cempre.py", "clean/c02_socio.py", "clean/c03_cempre_cortes.py", "clean/c04_rais.py",
         "clean/c05_financas.py", "clean/c06_cnpj.py", "mart/m01_build.py",
         "tests/t01_reconcilia_v5.py", "tests/t02_cempre_cortes.py", "tests/t03_sanidade.py"]

if __name__ == "__main__":
    steps = ([] if "--sem-download" in sys.argv else EXTRACT) + BUILD
    if "--auditoria" in sys.argv:  # consulta as fontes ao vivo (~30 min): só quando pedido
        steps.append("tests/t04_auditoria_amostral.py")
    for s in steps:
        print(f"\n=== {s}", flush=True)
        r = subprocess.run([PY, "-I", str(ROOT / "pipeline" / s)], cwd=ROOT)
        if r.returncode != 0:
            sys.exit(f"falhou em {s}")
    print("\nPipeline concluído. Abra o painel: dashboard/index.html (pasta publicável; via servidor local, ver README).")
