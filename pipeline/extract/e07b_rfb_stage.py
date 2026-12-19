"""Staging do CNPJ (RFB): filtra Santa Catarina sem alterar valores e descarta campos pessoais.

Entrada: data/raw/rfb/cnpj/<mes>/*.zip (imutáveis). Saída: data/staging/rfb_cnpj/<mes>/*.parquet, tudo como texto.
- Estabelecimentos: só UF = 'SC'. Mantidos: CNPJ (básico/ordem/DV), matriz/filial, situação cadastral e data, motivo,
  data de início, CNAE principal, município (código RFB/TOM). Descartados: nome fantasia, endereço, telefones, e-mail.
- Empresas: só os CNPJ básicos presentes em SC. Mantidos: natureza jurídica, capital social, porte. Descartada: razão social
  (no MEI/empresário individual ela contém o nome da pessoa).
- Simples: só CNPJ básicos de SC, todas as colunas (opção Simples/MEI e datas).
- Tabelas de domínio (Municipios, Cnaes, Naturezas, Motivos): copiadas inteiras.
Layout: "Metadados CNPJ" da RFB (https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf).
"""
from __future__ import annotations

import io
import shutil
import sys
import zipfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import RAW  # noqa: E402

ROOT = RAW.parents[1]
TMP = ROOT / "data" / "tmp" / "rfb"

ESTAB = ["cnpj_basico", "cnpj_ordem", "cnpj_dv", "matriz_filial", "nome_fantasia", "situacao", "data_situacao",
         "motivo_situacao", "cidade_exterior", "pais", "data_inicio", "cnae_principal", "cnae_secundaria",
         "tipo_logradouro", "logradouro", "numero", "complemento", "bairro", "cep", "uf", "municipio_rfb",
         "ddd1", "tel1", "ddd2", "tel2", "ddd_fax", "fax", "email", "situacao_especial", "data_situacao_especial"]
ESTAB_KEEP = ["cnpj_basico", "cnpj_ordem", "cnpj_dv", "matriz_filial", "situacao", "data_situacao", "motivo_situacao",
              "data_inicio", "cnae_principal", "municipio_rfb"]
EMPRESAS = ["cnpj_basico", "razao_social", "natureza_juridica", "qualificacao_responsavel", "capital_social", "porte",
            "ente_federativo"]
SIMPLES = ["cnpj_basico", "opcao_simples", "data_opcao_simples", "data_exclusao_simples", "opcao_mei",
           "data_opcao_mei", "data_exclusao_mei"]
DOMINIO = ["codigo", "descricao"]


def extract(z: Path) -> Path:
    with zipfile.ZipFile(z) as zf:
        (m,) = zf.namelist()
        out = TMP / (z.stem + ".csv")
        TMP.mkdir(parents=True, exist_ok=True)
        ok = out.with_suffix(".ok")
        if out.exists() and ok.exists():  # extração anterior completa (marcador gravado só no fim)
            return out
        # a RFB publica em latin-1; o leitor do DuckDB recusa alguns bytes, então converte para UTF-8 aqui
        # (latin-1 mapeia todo byte para um caractere: a conversão é sem perda e reversível)
        with zf.open(m) as src, io.TextIOWrapper(src, encoding="latin-1", newline="") as tsrc, \
                out.open("w", encoding="utf-8", newline="") as dst:
            shutil.copyfileobj(tsrc, dst, 1 << 22)
        ok.touch()
    return out


def reader(csv: Path, cols: list[str]) -> str:
    spec = "{" + ", ".join(f"'{c}': 'VARCHAR'" for c in cols) + "}"
    return (f"read_csv('{csv.as_posix()}', delim=';', quote='\"', escape='\"', header=false, columns={spec}, "
            f"encoding='utf-8', strict_mode=false, null_padding=true, parallel=false)")  # há quebras de linha em campos entre aspas


def main() -> None:
    mes = sys.argv[1] if len(sys.argv) > 1 else max(p.name for p in (RAW / "rfb/cnpj").iterdir() if p.is_dir())
    src = RAW / "rfb/cnpj" / mes
    out = ROOT / "data/staging/rfb_cnpj" / mes
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("set preserve_insertion_order=false")

    def job(zipname: str, cols: list[str], keep: list[str], where: str) -> None:
        dest = out / (Path(zipname).stem.lower() + ".parquet")
        if dest.exists():
            return
        csv = extract(src / zipname)
        rel = (src / zipname).relative_to(RAW).as_posix()
        sel = ", ".join(keep)
        con.execute(f"copy (select {sel}, '{rel}' as _arquivo_raw from {reader(csv, cols)} {where}) "
                    f"to '{dest.as_posix()}' (format parquet)")
        n_tot = con.execute(f"select count(*) from {reader(csv, cols)}").fetchall()[0][0]
        n = con.execute(f"select count(*) from '{dest.as_posix()}'").fetchall()[0][0]
        print(f"{zipname}: {n_tot:,} linhas lidas -> {n:,} mantidas", flush=True)
        csv.unlink(); csv.with_suffix(".ok").unlink(missing_ok=True)

    for d in ["Municipios", "Cnaes", "Naturezas", "Motivos"]:
        job(f"{d}.zip", DOMINIO, DOMINIO, "")
    for i in range(10):
        job(f"Estabelecimentos{i}.zip", ESTAB, ESTAB_KEEP, "where uf = 'SC'")
    basicos = f"(select distinct cnpj_basico from '{out.as_posix()}/estabelecimentos*.parquet')"
    for i in range(10):
        job(f"Empresas{i}.zip", EMPRESAS, ["cnpj_basico", "natureza_juridica", "capital_social", "porte"],
            f"where cnpj_basico in {basicos}")
    job("Simples.zip", SIMPLES, SIMPLES, f"where cnpj_basico in {basicos}")


if __name__ == "__main__":
    main()
