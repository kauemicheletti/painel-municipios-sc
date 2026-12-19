"""Auditoria amostral: sorteia valores do DASHBOARD (dashboard/data/data.js) e confere cada um contra a fonte.

Estratos = fonte x origem (cada estrato é um caminho de código distinto no pipeline). Tamanho por estrato:
n = ceil(ln(alfa) / ln(1 - p)) = 59 para alfa = 5% e p = 5%: com 0 divergências em 59 sorteios, a taxa de erro do
estrato fica abaixo de 5% com 95% de confiança. Estratos menores que n entram inteiros. Dentro do estrato o sorteio
escolhe primeiro o indicador (uniforme) e depois a célula, para cobrir o maior número de indicadores.

Nível 1 (valor) — independente do código do pipeline:
  IBGE/SIDRA, Siconfi, MI Social: consulta AO VIVO na API, restrita ao município e ano;
  RAIS, CNPJ, DATASUS, INEP (arquivos grandes): recálculo com SQL/código próprio a partir do bruto/staging,
  seguindo o método escrito no catálogo.
Nível 2 (arquivo): para as fontes do recálculo, o tamanho publicado hoje na origem deve ser igual ao do arquivo
  guardado (bytes_original do manifest) e o SHA-256 local deve bater com o manifest.

Saídas: docs/03_auditoria_amostral.md e data/mart/auditoria_amostral.csv
Uso: python -I pipeline/tests/t04_auditoria_amostral.py [--seed N] [--n 59] [--so ESTRATO]
"""
from __future__ import annotations

import argparse, ftplib, hashlib, io, json, math, os, random, re, sys, tempfile, time, zipfile
from pathlib import Path
from urllib.parse import urlparse

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.common import REF, ROOT  # noqa: E402
from lib.raw import RAW, SESSION  # noqa: E402

ORIG = ["fonte", "calculado_fonte", "estimado", "calculado_estimado"]
CORTES = {"Comércio": "comercio", "Indústria": "industria", "Agropecuária": "agro", "Serviços básicos": "serv_basicos",
          "Serviços técnicos": "serv_tecnicos", "Serviços especializados": "serv_especializados",
          "Tecnologia": "tecnologia", "Hotelaria e Turismo": "turismo", "Fora do escopo": "fora_escopo"}
SLUG = {v: k for k, v in CORTES.items()}


def close(a, b):
    return a is not None and b is not None and abs(a - b) <= max(0.011, 1e-4 * abs(b))


# ------------------------------------------------------------------ dados do dashboard
D = json.loads((ROOT / "dashboard/data/data.js").read_text(encoding="utf-8")[len("window.DATA="):-1])
MUN = D["municipios"]
CAT = {c["id"]: c for c in D["catalogo"]}
MAN = pd.read_csv(RAW / "manifest.csv", dtype=str).set_index("arquivo")


def cell(i_d, y, i):
    e = D["valores"].get(i_d, {}).get(str(y))
    if not e or e["v"][i] is None:
        return None
    o = e.get("o", {})
    o = ORIG[o[str(i)]] if isinstance(o, dict) and str(i) in o else (ORIG[o[i]] if isinstance(o, list) and o[i] is not None else CAT[i_d]["origem"])
    a = e["a"][e["ai"][i]].split(" ; ") if "ai" in e and e["ai"][i] >= 0 else (e.get("a") or [])
    if "ai" not in e and len(a) == 1:
        a = a[0].split(" ; ")
    g = lambda k: e.get(k, {}).get(str(i)) if isinstance(e.get(k), dict) else (e[k][i] if k in e else None)  # noqa: E731
    return dict(ind=i_d, ano=int(y), i=i, cod=MUN[i]["cod_ibge"], v=e["v"][i], origem=o, lo=g("lo"), hi=g("hi"), arqs=a)


def pop(i, y):
    c = cell("pop", y, i)
    return c["v"] if c else None


# ------------------------------------------------------------------ amostragem
def amostra(n, seed):
    rnd = random.Random(seed)
    por = {}
    for i_d, anos in D["valores"].items():
        for y, e in anos.items():
            for i, v in enumerate(e["v"]):
                if v is not None:
                    c = cell(i_d, y, i)
                    por.setdefault((CAT[i_d]["fonte"], c["origem"]), {}).setdefault(i_d, []).append((y, i))
    out = []
    for k, inds in sorted(por.items()):
        tot = sum(len(x) for x in inds.values())
        pool = {i_d: rnd.sample(x, len(x)) for i_d, x in inds.items()}
        pick = []
        while len(pick) < min(n, tot):
            i_d = rnd.choice([j for j in pool if pool[j]])
            pick.append(cell(i_d, *pool[i_d].pop()))
        out += [dict(c, estrato=f"{k[0]} | {k[1]}", N=tot) for c in pick]
    return out


# ------------------------------------------------------------------ nível 1: ao vivo
CACHE = {}


def get_json(url, pausa=0.25):
    if url not in CACHE:
        for t in range(4):
            try:
                r = SESSION.get(url, timeout=90)
                r.raise_for_status()
                CACHE[url] = r.json()
                break
            except Exception:  # noqa: BLE001
                if t == 3:
                    raise
                time.sleep(5 * (t + 1))
        time.sleep(pausa)
    return CACHE[url]


def url_de(a, cod, ano):
    u = MAN.loc[a, "url"]
    if "apisidra" in u:
        u = re.sub(r"/n6/[^/]+", f"/n6/{cod}", u).replace("/p/all", f"/p/{ano}").replace("?formato=csv", "")
        u = re.sub(r"/n3/[^/]+", "", u) if "/n6/" in u else re.sub(r"/n3/[^/]+", f"/n6/{cod}", u)
    elif "misocial" in u:
        u = u.replace("codigo_ibge:42*", f"codigo_ibge:{cod // 10}")
    return u


def sidra_nums(js):
    out = []
    for r in js[1:]:
        v = r.get("V")
        out.append(0.0 if v == "-" else (float(v) if re.fullmatch(r"-?\d+(\.\d+)?", str(v)) else None))
    return [x for x in out if x is not None]


def nums_de(a, cod, ano):
    u = url_de(a, cod, ano)
    if "apisidra" in u:
        return sidra_nums(get_json(u)), u
    if "misocial" in u:
        ds = get_json(u)["response"]["docs"]
        return [float(v) for d in ds for v in d.values() if isinstance(v, (int, float))], u
    if "siconfi" in u:
        return [float(i["valor"]) for i in get_json(u, 1.1).get("items", [])], u
    return None, u


def razao(v, xs, ys):
    return any(close(v, k * x / y) for x in xs for y in ys if y for k in (1, 100, 1000))


def chave(js, txt):
    """coluna D?N cujo cabeçalho contém txt (ex.: 'CNAE', 'Idade')."""
    return next(k for k, h in js[0].items() if re.fullmatch(r"D\dN", k) and str(h).startswith(txt))


def num(v):
    return 0.0 if v == "-" else (float(v) if re.fullmatch(r"-?\d+(\.\d+)?", str(v)) else None)


def cempre_arvore(u, corte):
    """Dedução independente na hierarquia CNAE publicada (Total, seções, divisões, grupos) do município-ano.
    Valores 'X' são desconhecidos; repete até não mudar: pai conhecido com um só filho desconhecido -> filho = pai − Σ irmãos;
    pai desconhecido com todos os filhos conhecidos -> soma. Depois, a parte do corte S(n) é determinada se a soma dos
    filhos é conhecida, ou se T(n) e o complemento N(n) são conhecidos (S = T − N). Devolve (S(Total), Σ grupos visíveis do corte)."""
    js = get_json(re.sub(r"/c12762/[^/]+", "/c12762/all", u).replace("/f/c", "/f/a"))
    k = chave(js, "Classificação Nacional de Atividades")
    T, par, kids, sec, div = {}, {}, {}, None, None
    for r in js[1:]:
        cod = "Total" if r[k] == "Total" else r[k].split(" ", 1)[0]
        T[cod] = num(r["V"])
        if re.fullmatch(r"[A-U]", cod): sec = cod; par[cod] = "Total"
        elif re.fullmatch(r"\d{2}", cod): div = cod; par[cod] = sec
        elif re.fullmatch(r"\d{2}\.\d", cod): par[cod] = div
    for c, p in par.items():
        kids.setdefault(p, []).append(c)
    mudou = True
    while mudou:
        mudou = False
        for p, cs in kids.items():
            fal = [c for c in cs if T[c] is None]
            if T[p] is not None and len(fal) == 1:
                T[fal[0]] = T[p] - sum(T[c] for c in cs if T[c] is not None); mudou = True
            elif T[p] is not None and fal and T[p] - sum(T[c] for c in cs if T[c] is not None) <= 0.5:
                for c in fal: T[c] = 0.0  # contagens não são negativas: sem sobra, os sigilosos são zero
                mudou = True
            elif T[p] is None and not fal:
                T[p] = sum(T[c] for c in cs); mudou = True
    em = {g for g, ct in zip(_mapa.grupo_cnae, _mapa.corte) if ct == corte}

    def sn(n):
        if n not in kids:
            return (T[n], 0.0) if n in em else (0.0, T[n])
        ps = [sn(c) for c in kids[n]]
        s = None if any(x[0] is None for x in ps) else sum(x[0] for x in ps)
        o = None if any(x[1] is None for x in ps) else sum(x[1] for x in ps)
        if T[n] is not None:
            s = T[n] - o if s is None and o is not None else s
            o = T[n] - s if o is None and s is not None else o
        return s, o
    vis = sum(num(r["V"]) or 0 for r in js[1:] if r[k].split(" ", 1)[0] in em)
    return sn("Total")[0], vis


def v_live(c):
    ci = CAT[c["ind"]]
    if c["origem"] == "estimado" and c["ind"] == "pop":  # interpolada: deve ficar entre os anos vizinhos publicados
        viz = [pop(c["i"], c["ano"] + d) for d in (-1, 1)]
        ok = None not in viz and min(viz) - 0.5 <= c["v"] <= max(viz) + 0.5
        return ("ok" if ok else "divergente"), None, f"interpolação: valor entre os anos vizinhos do painel {viz}"
    ns, urls = [], []
    for a in c["arqs"]:
        if a in MAN.index:
            x, u = nums_de(a, c["cod"], c["ano"])
            if x is not None:
                ns.append(x); urls.append(u)
    if not urls:
        return "erro", None, "sem URL consultável"
    sf = json.loads(ci["sidra_filtro"]) if ci.get("sidra_filtro") else None
    if sf:  # CEMPRE por corte: só a variável e os grupos CNAE do corte
        u = urls[0]; tb = re.search(r"/t/(\d+)", u).group(1)
        u = re.sub(r"/v/[^/]+", f"/v/{sf['v']}", u)
        u = re.sub(r"/c12762/[^/]+", f"/c12762/{sf['c12762'][tb]}", u)
        k3 = c["ind"].split("_", 2)
        if len(k3) < 3 or k3[2] not in SLUG:  # total do município (sem corte): valor publicado, sem sigilo
            js = get_json(u); vis = sum(sidra_nums(js)); sig = sum(1 for r in js[1:] if r.get("V") == "X")
            return ("ok" if close(c["v"], vis) and sig == 0 else "divergente"), vis, f"{u} | publicado={vis:g}, sigilo={sig}"
        s, vis = cempre_arvore(u, SLUG[k3[2]])
        d = f"{u} (hierarquia completa) | grupos visíveis do corte={vis:g}, deduzido={s}"
        if c["origem"] == "calculado_fonte":  # a hierarquia publicada tem de determinar o corte e dar o mesmo valor
            return ("ok" if s is not None and abs(c["v"] - s) <= 0.5 else "divergente"), s, d
        # estimado: não pode ser dedutível, e a faixa [mín; máx] tem de conter o valor e respeitar o visível
        ok = s is None and vis - 0.5 <= c["lo"] <= c["v"] + 0.011 and c["v"] <= c["hi"] + 0.011
        return ("ok" if ok else "divergente"), vis, d + f", faixa=[{c['lo']:g}; {c['hi']:g}]"
    m = re.search(r"Σ idades (\d+)–(\d+)", ci["metodo"])
    if m:  # % de faixa etária: soma das idades simples ÷ total × 100, recalculada aqui
        u0 = next(u for u in urls if "/t/9514/" in u)
        js = get_json(u0); k = chave(js, "Idade"); lo, hi = int(m[1]), int(m[2])
        def idade(nm):
            x = re.fullmatch(r"(\d+) anos?( ou mais)?|Menos de 1 ano", nm)
            return None if not x else (0 if nm.startswith("Menos") else int(x[1]))
        tot = next(num(r["V"]) for r in js[1:] if r[k] == "Total")
        s = sum(num(r["V"]) or 0 for r in js[1:] if idade(r[k]) is not None and lo <= idade(r[k]) <= hi)
        return ("ok" if close(c["v"], 100 * s / tot) else "divergente"), 100 * s / tot, f"{u0} | Σ idades {lo}–{hi}={s:g} ÷ {tot:g}"
    todos = [x for l in ns for x in l]
    if c["origem"] == "fonte":
        return ("ok" if any(close(c["v"], x) for x in todos) else "divergente"), None, " ; ".join(urls)
    p = pop(c["i"], c["ano"])
    den = todos + ([p] if p else [])
    ok = razao(c["v"], todos, den)
    if not ok and "siconfi" in urls[0]:  # soma de 2 ou 3 contas da DCA (ex.: FPM mensal + cotas de 1%)
        from itertools import combinations
        xs = sorted({x for l in ns for x in l if 0 < x <= c["v"] + 0.011})
        ok = any(close(c["v"], sum(t)) for w in (2, 3) for t in combinations(xs, w))
    return ("ok" if ok else "divergente"), None, " ; ".join(urls) + f" | pop painel={p}"


# ------------------------------------------------------------------ nível 1: recálculo de microdados
CON = duckdb.connect()
_mapa = pd.read_csv(REF / "mapa_cnae_cortes_v5.csv", dtype=str)
_mapa["g3"] = _mapa.grupo_cnae.str.replace(".", "", regex=False)
_mapa["ind"] = _mapa.regua_empregados.str.startswith("Indústria")
CON.register("mapa", _mapa[["g3", "corte", "ind"]])


def v_rais(c):
    _, med, *resto = c["ind"].split("_", 2)
    q = resto[0] if resto else "total"
    f = (ROOT / f"data/staging/rais_estab/rais_estab_sc_{c['ano']}.parquet").as_posix()
    cols = [r[0] for r in CON.execute(f"describe select * from '{f}'").fetchall()]
    cn, vi, mu = (next(x for x in cols if x.startswith(p)) for p in ("CNAE 2.0 Classe", "Qtd Vínculos Ativos", "Município"))
    # 2023+: as colunas ganharam sufixo (ex.: "CNAE 2.0 Classe - Código", "Município - Código")
    base = f"""select try_cast(trim("{vi}") as bigint) vinc, coalesce(mapa.corte,'?') corte, coalesce(mapa.ind,false) ind
        from '{f}' r left join mapa on mapa.g3 = substr(regexp_replace(r."{cn}",'[^0-9]','','g'),1,3)
        where try_cast(trim(r."{mu}") as integer) = {c['cod'] // 10}"""
    porte = "case when ind then (case when vinc<=19 then 'micro' when vinc<=99 then 'pequena' when vinc<=499 then 'media' else 'grande' end) else (case when vinc<=9 then 'micro' when vinc<=49 then 'pequena' when vinc<=99 then 'media' else 'grande' end) end"
    cond = ["vinc > 0"]
    if q in ("micro", "pequena", "media", "grande"):
        cond.append(f"{porte} = '{q}'")
    elif q.startswith("pm_"):  # "pequenas e médias" (sem micro), como no nome do indicador
        cond += [f"{porte} in ('pequena','media')", f"corte = '{SLUG[q[3:]]}'"]
    elif q != "total":
        cond.append(f"corte = '{SLUG[q]}'")
    agg = "sum(vinc)" if med == "vinc" else "count(*)"
    x = CON.execute(f"select coalesce({agg},0) from ({base}) where {' and '.join(cond)}").fetchall()[0][0]
    return ("ok" if close(c["v"], x) else "divergente"), x, f"staging RAIS {c['ano']}, município {c['cod'] // 10}, {q}"


_cnpj = None


def v_cnpj(c):
    global _cnpj
    if _cnpj is None:
        S = max((ROOT / "data/staging/rfb_cnpj").iterdir()).as_posix()
        mm = pd.read_csv(REF / "mapa_municipio_rfb_ibge.csv", dtype={"cod_rfb": str})
        CON.register("mm", mm[["cod_rfb", "cod_ibge"]])
        CON.execute(f"""create table cn as select mm.cod_ibge cod, coalesce(mapa.corte,'?') corte,
            left(emp.natureza_juridica,1)='2' emp, e.situacao sit, e.matriz_filial='1' matriz,
            try_strptime(nullif(e.data_inicio,'0'),'%Y%m%d')::date ini, try_strptime(nullif(e.data_situacao,'0'),'%Y%m%d')::date dsit,
            coalesce(s.opcao_mei,'N')='S' mei, try_strptime(s.data_opcao_mei,'%Y%m%d')::date mi, try_strptime(s.data_exclusao_mei,'%Y%m%d')::date mo,
            emp.porte
          from '{S}/estabelecimentos*.parquet' e join mm on mm.cod_rfb=e.municipio_rfb
          left join '{S}/empresas*.parquet' emp using (cnpj_basico) left join '{S}/simples.parquet' s using (cnpj_basico)
          left join mapa on mapa.g3 = left(e.cnae_principal,3) where e.situacao <> '01'""")
        _cnpj = True
    i_d, ci, y = c["ind"], CAT[c["ind"]], c["ano"]
    d = f"date '{y}-12-31'"
    cond = [f"cod = {c['cod']}"]
    if i_d != "cnpj_ativos_todos":  # todas as demais contam só natureza jurídica grupo 2 (empresarial)
        cond.append("emp")
    k = i_d.split("_", 2)
    porte = {"mei": "mei", "me": "not mei and porte='01'", "epp": "not mei and porte='03'",
             "demais": "not mei and porte='05'", "nao_informado": "not mei and coalesce(porte,'00') not in ('01','03','05')"}
    if k[1] in ("aberturas", "baixas", "existentes", "mei"):
        serie = k[1] if not i_d.startswith("cnpj_mei_existentes") else "mei_existentes"
        if serie == "mei" and y == int(ci["metodo"].split("snapshot ")[1][:4]):  # snapshot: cnpj_mei / cnpj_mei_<corte>
            cond += ["sit='02'", "mei"]
            if len(k) > 2: cond.append(f"corte='{SLUG[k[2]]}'")
        else:
            corte = k[2] if len(k) > 2 and serie != "mei_existentes" else None
            ex = f"ini <= {d} and not (sit='08' and dsit <= {d})"
            cond.append({"aberturas": f"year(ini) = {y}", "baixas": f"sit='08' and year(dsit) = {y}", "existentes": ex,
                         "mei_existentes": f"{ex} and mi <= {d} and (mo is null or mo > {d})"}[serie])
            if corte: cond.append(f"corte='{SLUG[corte]}'")
    else:
        cond.append("sit='02'")
        q = "_".join(k[1:])
        if q == "sedes": cond.append("matriz")
        elif q in porte: cond.append(porte[q])
        elif q.startswith("mpe_"): cond += ["not mei and porte in ('01','03')", f"corte='{SLUG[q[4:]]}'"]
        elif q in CORTES.values(): cond.append(f"corte='{SLUG[q]}'")
    x = CON.execute(f"select count(*) from cn where {' and '.join(cond)}").fetchall()[0][0]
    return ("ok" if close(c["v"], x) else "divergente"), x, "staging CNPJ: " + " and ".join(cond[1:])


DBC = {}


def dbc(a, cols):
    if a not in DBC:
        from dbfread import DBF
        from pyreaddbc import dbc2dbf
        fd, tmp = tempfile.mkstemp(suffix=".dbf"); os.close(fd)
        try:
            dbc2dbf(str(RAW / a), tmp)
            DBC[a] = pd.DataFrame(iter(DBF(tmp, encoding="latin-1", load=True)))
        finally:
            os.remove(tmp)
    return DBC[a]


def v_datasus(c):
    c6 = str(c["cod"] // 10)
    def conta(a):
        d = dbc(a, None)
        if "/sinasc/" in a:
            return int((d.CODMUNRES.astype(str).str[:6] == c6).sum())
        if "/sim/" in a:
            idade = d.IDADE.astype(str).str.strip()
            return int(((d.CODMUNRES.astype(str).str[:6] == c6) & (idade.str[0].isin(list("0123")) | (idade == "400"))).sum())
        m = d.CODUFMUN.astype(str).str[:6] == c6
        return d[m][["QT_EXIST", "QT_SUS"]].astype(float).sum().to_dict()
    i_d = c["ind"]
    if i_d == "mort_infantil":
        o, n = (conta(next(a for a in c["arqs"] if k in a)) for k in ("/sim/", "/sinasc/"))
        x = 1000 * o / n if n else None
    else:
        r = conta(next(a for a in c["arqs"] if a.startswith("datasus")))
        x = r["QT_SUS"] if i_d == "leitos_sus" else r["QT_EXIST"] if isinstance(r, dict) else r
        if i_d == "leitos_por_mil":
            x = 1000 * x / pop(c["i"], c["ano"])
    return ("ok" if close(c["v"], x) else "divergente"), x, f"recontagem DBC {', '.join(c['arqs'])}"


INEP = {}


def v_inep(c):
    a = c["arqs"][0]
    if a not in INEP:
        with zipfile.ZipFile(RAW / a) as z:
            n = next(x for x in z.namelist() if x.endswith(".xlsx"))
            INEP[a] = pd.read_excel(z.open(n), header=9, dtype=str)
    d = INEP[a]
    col = f"VL_OBSERVADO_{c['ano']}"
    xs = pd.to_numeric(d[d.CO_MUNICIPIO == str(c["cod"])][col].str.replace(",", "."), errors="coerce").dropna().tolist()
    return ("ok" if any(close(c["v"], x) for x in xs) else "divergente"), xs, f"{a}: {col}, linhas do município (todas as redes)"


def verificar(c):
    f = CAT[c["ind"]]["fonte"]
    try:
        if f.startswith("MTE/RAIS"): return v_rais(c)
        if f.startswith("RFB/CNPJ"): return v_cnpj(c)
        if f.startswith("DATASUS"): return v_datasus(c)
        if f == "INEP": return v_inep(c)
        return v_live(c)
    except Exception as e:  # noqa: BLE001
        return "erro", None, f"{type(e).__name__}: {e}"[:300]


# ------------------------------------------------------------------ nível 2: arquivo guardado = publicado
def tamanho_remoto(a, url):
    if url.startswith("ftp://"):
        u = urlparse(url)
        with ftplib.FTP(u.hostname, timeout=60) as ftp:
            ftp.login(); ftp.voidcmd("TYPE I")
            return ftp.size(u.path)
    if " :: " in url:
        share, p = url.split(" :: ")
        tok = share.rstrip("/").split("/")[-1]
        r = SESSION.request("PROPFIND", f"{share.split('/index.php')[0]}/public.php/webdav/{p}", auth=(tok, ""),
                            headers={"Depth": "0"}, timeout=60)
        return int(re.search(r"<d:getcontentlength>(\d+)<", r.text).group(1))
    return int(SESSION.head(url, timeout=60, allow_redirects=True).headers["Content-Length"])


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def nivel2(cs):
    arqs = sorted({a for c in cs for a in c["arqs"] if a.split("/")[0] in ("mte", "rfb", "datasus", "inep") and a in MAN.index})
    rnd = random.Random(1)
    escolha = {}
    for a in arqs:  # até 3 arquivos por pasta de fonte
        escolha.setdefault("/".join(a.split("/")[:2]), []).append(a)
    out = []
    for k, l in escolha.items():
        for a in rnd.sample(l, min(3, len(l))):
            m = MAN.loc[a]
            try:
                for t in range(3):  # servidores do governo às vezes derrubam a conexão
                    try:
                        rem = tamanho_remoto(a, m.url); break
                    except Exception:  # noqa: BLE001
                        if t == 2: raise
                        time.sleep(10)
                loc = sha(RAW / a) == m.sha256_original if (RAW / a).stat().st_size == int(m.bytes_original) else None
                out.append(dict(arquivo=a, bytes_manifest=int(m.bytes_original), bytes_origem_hoje=rem,
                                tamanho_igual=rem == int(m.bytes_original), sha_local_ok=loc))
            except Exception as e:  # noqa: BLE001
                out.append(dict(arquivo=a, bytes_manifest=int(m.bytes_original), erro=f"{type(e).__name__}: {e}"[:200]))
    return pd.DataFrame(out)


# ------------------------------------------------------------------ relatório
def md(df):
    cols = list(df.columns)
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] +
                     ["| " + " | ".join(str(x).replace("|", "/") for x in r) + " |" for r in df.itertuples(index=False)])


def limite_sup(x, n):  # Wilson 95% (unilateral ~)
    if n == 0: return float("nan")
    z = 1.645; p = x / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--n", type=int, default=math.ceil(math.log(0.05) / math.log(0.95))); ap.add_argument("--so", default="")
    a = ap.parse_args()
    cs = [c for c in amostra(a.n, a.seed) if a.so in c["estrato"]]
    print(f"{len(cs)} valores sorteados (n={a.n} por estrato, semente {a.seed})", flush=True)
    for k, c in enumerate(cs, 1):
        c["status"], c["esperado"], c["detalhe"] = verificar(c)
        if k % 50 == 0: print(k, flush=True)
    df = pd.DataFrame(cs)
    df["municipio"] = [MUN[i]["municipio"] for i in df.i]
    df.drop(columns=["i"]).to_csv(ROOT / "data/mart/auditoria_amostral.csv", index=False, encoding="utf-8")
    n2 = nivel2(cs)
    g = df.groupby("estrato").agg(N=("N", "first"), n=("v", "size"), ok=("status", lambda s: (s == "ok").sum()),
                                   divergentes=("status", lambda s: (s == "divergente").sum()),
                                   erros=("status", lambda s: (s == "erro").sum()), indicadores=("ind", "nunique")).reset_index()
    g["limite_sup_erro_95"] = [f"{100 * limite_sup(r.divergentes, r.ok + r.divergentes):.1f}%" for r in g.itertuples()]
    L = ["# Auditoria amostral do dashboard", "",
         f"Gerado por `pipeline/tests/t04_auditoria_amostral.py` (semente {a.seed}). Detalhe de cada valor conferido: "
         "`data/mart/auditoria_amostral.csv` (URL consultada ou filtro do recálculo, valor esperado e status).", "",
         "**Desenho.** Estratos = fonte × origem, porque cada um passa por um caminho de código diferente. "
         f"n = ⌈ln 0,05 / ln 0,95⌉ = {a.n} por estrato: sem divergências, a taxa de erro do estrato é < 5% com 95% de confiança. "
         "IBGE, Siconfi e MI Social são consultados ao vivo; RAIS, CNPJ, DATASUS e INEP são recalculados com código próprio "
         "a partir dos arquivos brutos, e o arquivo guardado é comparado com o publicado hoje (nível 2).", "",
         "## Nível 1 — valores", "", g.pipe(md), "",
         "`limite_sup_erro_95` = limite superior (Wilson, 95%) da taxa de divergência no estrato.", ""]
    dv = df[df.status != "ok"]
    if len(dv):
        L += ["## Divergências e erros", "", dv[["estrato", "ind", "municipio", "ano", "v", "esperado", "status", "detalhe"]].pipe(md), ""]
    L += ["## Nível 2 — arquivo guardado × publicado hoje", "", n2.pipe(md) if len(n2) else "(nenhum)", ""]
    (ROOT / "docs/03_auditoria_amostral.md").write_text("\n".join(L), encoding="utf-8")
    print(g.to_string(index=False)); print(n2.to_string(index=False))
    if len(dv): print(dv[["estrato", "ind", "cod", "ano", "v", "esperado", "status"]].to_string(index=False))


if __name__ == "__main__":
    main()
