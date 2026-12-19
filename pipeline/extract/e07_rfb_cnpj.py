"""Extrai os Dados Abertos do CNPJ (Receita Federal), snapshot mensal mais recente.

Origem oficial: dados.gov.br, conjunto "Cadastro Nacional da Pessoa Jurídica - CNPJ", recurso
"Inscrições no CNPJ" -> compartilhamento público https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9
(lido por WebDAV público: usuário = token do compartilhamento, senha vazia).

Baixa: Estabelecimentos0-9, Empresas0-9, Simples e as tabelas de domínio (Municipios, Cnaes, Naturezas, Motivos).
Sócios não são baixados (dados pessoais, fora do escopo).
Uso: python -I pipeline/extract/e07_rfb_cnpj.py [AAAA-MM]   (padrão: pasta mais recente)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.raw import SESSION, build_manifest, fetch_stream  # noqa: E402

SHARE = "YggdBLfdninEJX9"
DAV = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
PUB = f"https://arquivos.receitafederal.gov.br/index.php/s/{SHARE}"
FONTE = "RFB - Dados Abertos do CNPJ"
QUER = re.compile(r"^(Estabelecimentos\d|Empresas\d|Simples|Municipios|Cnaes|Naturezas|Motivos)\.zip$")


def listar(path: str = "") -> list[tuple[str, int | None]]:
    r = SESSION.request("PROPFIND", DAV + path, auth=(SHARE, ""), headers={"Depth": "1"}, timeout=120)
    r.raise_for_status()
    out = []
    for resp in re.findall(r"<d:response>(.*?)</d:response>", r.text, re.S):
        href = re.search(r"<d:href>([^<]+)", resp).group(1)
        size = re.search(r"<d:getcontentlength>(\d+)", resp)
        out.append((href.split("/webdav/")[1], int(size.group(1)) if size else None))
    return out


def main() -> None:
    mes = sys.argv[1] if len(sys.argv) > 1 else max(
        p.strip("/") for p, _ in listar() if re.fullmatch(r"\d{4}-\d{2}/", p))
    arquivos = [(p, s) for p, s in listar(mes + "/") if QUER.match(p.split("/")[-1])]
    print(f"snapshot {mes}: {len(arquivos)} arquivos, {sum(s for _, s in arquivos) / 1e9:.1f} GB")
    for p, s in sorted(arquivos, key=lambda x: x[1]):
        nome = p.split("/")[-1]
        fetch_stream(DAV + p, f"rfb/cnpj/{mes}/{nome}", FONTE,
                     f"CNPJ {mes}: {nome} (compartilhamento público RFB {PUB}, pasta {mes})",
                     auth=(SHARE, ""), expected_size=s, url_log=f"{PUB} :: {p}")
        print("ok", nome, flush=True)
    build_manifest()


if __name__ == "__main__":
    main()
