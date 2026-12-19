"""Camada RAW: baixa arquivos exatamente como a fonte entrega e registra no manifesto.

Regras:
- Nada em data/raw é editado depois de baixado (imutável). Para atualizar, apaga-se o arquivo e baixa de novo.
- Cada arquivo tem uma linha em data/raw/manifest.csv: caminho, fonte, url, data/hora UTC, bytes, sha256.
- O sha256 é do conteúdo exato devolvido pela fonte (antes de qualquer compressão local).
- Respostas de API em texto são guardadas comprimidas (.gz) para economizar disco; o hash continua sendo do original.
"""
from __future__ import annotations

import csv
import datetime as dt
import ftplib
import gzip
import hashlib
import json
import time
from pathlib import Path

import requests
import truststore

# Usa o repositório de certificados do sistema (completa cadeias incompletas, ex.: INEP) sem desligar a verificação.
truststore.inject_into_ssl()

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "manifest.csv"
FIELDS = ["arquivo", "fonte", "url", "baixado_em_utc", "bytes_original", "sha256_original", "descricao"]

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "dados-municipais-sc/1.0 (pesquisa academica)"


def _meta(dest: Path) -> Path:
    return dest.with_name(dest.name + ".meta.json")


def _done(dest: Path) -> bool:
    """Arquivo só conta como baixado se tiver o registro de proveniência ao lado."""
    return dest.exists() and _meta(dest).exists()


def _log(dest: Path, fonte: str, url: str, nbytes: int, sha: str, desc: str) -> None:
    """Grava a proveniência num arquivo .meta.json ao lado do dado (seguro com downloads em paralelo).
    O manifest.csv consolidado é gerado por build_manifest()."""
    rec = dict(arquivo=dest.relative_to(RAW).as_posix(), fonte=fonte, url=url,
               baixado_em_utc=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               bytes_original=nbytes, sha256_original=sha, descricao=desc)
    _meta(dest).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")


def build_manifest() -> Path:
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in RAW.rglob("*.meta.json")]
    rows.sort(key=lambda r: r["arquivo"])
    with MANIFEST.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    return MANIFEST


def fetch_http(url: str, rel: str, fonte: str, desc: str = "", gz: bool = True, retries: int = 4,
               timeout: int = 300, verify: bool = True, headers: dict | None = None,
               method: str = "GET", data: dict | str | None = None) -> Path:
    """Baixa URL para data/raw/<rel>(.gz). Pula se já existe. `data` = corpo de POST (ex.: TabNet)."""
    dest = RAW / (rel + (".gz" if gz else ""))
    if _done(dest):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for i in range(retries):
        try:
            r = SESSION.request(method, url, timeout=timeout, verify=verify, headers=headers, data=data)
            if r.status_code == 429:  # limite de taxa: espera o que o servidor pedir (ou 30 s) e tenta de novo
                time.sleep(float(r.headers.get("Retry-After") or 30))
                r = SESSION.request(method, url, timeout=timeout, verify=verify, headers=headers, data=data)
            r.raise_for_status()
            content = r.content
            break
        except Exception as e:  # noqa: BLE001
            if i == retries - 1:
                raise RuntimeError(f"falhou {url}: {e}") from e
            time.sleep(5 * (i + 1))
    tmp = dest.with_suffix(dest.suffix + ".part")
    if gz:
        with gzip.open(tmp, "wb") as f:
            f.write(content)
    else:
        tmp.write_bytes(content)
    tmp.replace(dest)
    url_log = url if data is None else f"POST {url} :: {data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)}"
    _log(dest, fonte, url_log, len(content), hashlib.sha256(content).hexdigest(), desc)
    return dest


def fetch_ftp(host: str, path: str, rel: str, fonte: str, desc: str = "") -> Path:
    """Baixa arquivo binário por FTP anônimo, sem recomprimir."""
    dest = RAW / rel
    if _done(dest):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    h = hashlib.sha256()
    n = 0
    for i in range(4):
        try:
            with ftplib.FTP(host, timeout=120) as f, tmp.open("wb") as out:
                f.login()
                f.encoding = "latin-1"
                h = hashlib.sha256(); n = 0

                def cb(b: bytes) -> None:
                    nonlocal n
                    out.write(b); h.update(b); n += len(b)
                f.retrbinary(f"RETR {path}", cb, blocksize=1 << 20)
            break
        except Exception as e:  # noqa: BLE001
            if i == 3:
                raise RuntimeError(f"falhou ftp://{host}{path}: {e}") from e
            time.sleep(10 * (i + 1))
    tmp.replace(dest)
    _log(dest, fonte, f"ftp://{host}{path}", n, h.hexdigest(), desc)
    return dest


def fetch_stream(url: str, rel: str, fonte: str, desc: str = "", auth: tuple | None = None,
                 expected_size: int | None = None, url_log: str | None = None) -> Path:
    """Baixa arquivo grande em streaming, sem recomprimir; confere o tamanho esperado quando informado."""
    dest = RAW / rel
    if _done(dest):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for i in range(5):
        try:
            h = hashlib.sha256(); n = 0
            with SESSION.get(url, auth=auth, stream=True, timeout=300) as r, tmp.open("wb") as out:
                r.raise_for_status()
                for b in r.iter_content(1 << 22):
                    out.write(b); h.update(b); n += len(b)
            if expected_size is not None and n != expected_size:
                raise RuntimeError(f"tamanho {n} != esperado {expected_size}")
            break
        except Exception as e:  # noqa: BLE001
            if i == 4:
                raise RuntimeError(f"falhou {url}: {e}") from e
            time.sleep(20 * (i + 1))
    tmp.replace(dest)
    _log(dest, fonte, url_log or url, n, h.hexdigest(), desc)
    return dest


def read_text(p: Path, encoding: str = "utf-8") -> str:
    if p.suffix == ".gz":
        with gzip.open(p, "rb") as f:
            return f.read().decode(encoding)
    return p.read_text(encoding=encoding)
