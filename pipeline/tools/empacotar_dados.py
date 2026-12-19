"""Empacota data/ em arquivos de até 1,9 GB para guardar nas Releases do GitHub.

Uso:   python -I pipeline/tools/empacotar_dados.py <pasta_saida>
Saída: um .tar por grupo (partes .part001, .part002... quando passa do limite)
       e SHA256SUMS.txt com o hash de cada arquivo gerado.

Para remontar depois de baixar (na raiz do projeto):
       python -I pipeline/tools/empacotar_dados.py --restaurar <pasta_com_os_downloads>
"""
import hashlib
import sys
import tarfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / "data"
LIMITE = 1900 * 1024 * 1024  # abaixo dos 2 GiB por arquivo das Releases

GRUPOS = {
    "dados-processados": ["mart", "clean", "staging", "raw/manifest.csv"],
    "brutos-ibge-datasus-inep-mds-tesouro": ["raw/ibge", "raw/datasus", "raw/inep", "raw/mds", "raw/tesouro"],
    "brutos-mte-rais": ["raw/mte"],
    "brutos-rfb-cnpj": ["raw/rfb"],
}


class Divisor:
    """Arquivo de escrita que troca de parte ao atingir LIMITE."""

    def __init__(self, base: Path):
        self.base, self.n, self.usado, self.f, self.partes = base, 0, 0, None, []
        self._nova()

    def _nova(self):
        if self.f:
            self.f.close()
        self.n += 1
        p = self.base.with_name(f"{self.base.name}.part{self.n:03d}")
        self.partes.append(p)
        self.f, self.usado = open(p, "wb"), 0

    def write(self, b):
        mv = memoryview(b)
        while mv:
            if self.usado >= LIMITE:
                self._nova()
            k = min(len(mv), LIMITE - self.usado)
            self.f.write(mv[:k])
            self.usado += k
            mv = mv[k:]
        return len(b)

    def close(self):
        self.f.close()


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def empacotar(saida: Path):
    saida.mkdir(parents=True, exist_ok=True)
    gerados = []
    for nome, itens in GRUPOS.items():
        base = saida / f"{nome}.tar"
        div = Divisor(base)
        with tarfile.open(fileobj=div, mode="w|") as tar:
            for item in itens:
                tar.add(DATA / item, arcname=f"data/{item}")
        div.close()
        if len(div.partes) == 1:  # coube num arquivo só: sem sufixo .part
            div.partes[0].replace(base)
            div.partes = [base]
        gerados += div.partes
        print(nome, [p.name for p in div.partes], flush=True)
    linhas = [f"{sha256(p)}  {p.name}" for p in gerados]
    (saida / "SHA256SUMS.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("ok:", len(gerados), "arquivos")


def restaurar(pasta: Path):
    for nome in GRUPOS:
        unico = pasta / f"{nome}.tar"
        partes = [unico] if unico.exists() else sorted(pasta.glob(f"{nome}.tar.part*"))
        if not partes:
            print("faltando:", nome)
            continue
        juntos = pasta / f"{nome}.tar.junto"
        if len(partes) > 1:
            with open(juntos, "wb") as out:
                for p in partes:
                    with open(p, "rb") as f:
                        while bloco := f.read(1 << 20):
                            out.write(bloco)
            alvo = juntos
        else:
            alvo = partes[0]
        with tarfile.open(alvo) as tar:
            tar.extractall(RAIZ, filter="data")
        if alvo == juntos:
            juntos.unlink()
        print("restaurado:", nome)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--restaurar":
        restaurar(Path(sys.argv[2]))
    elif len(sys.argv) == 2:
        empacotar(Path(sys.argv[1]))
    else:
        print(__doc__)
