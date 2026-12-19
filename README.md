# Municípios de SC: base de dados rastreável e painel

Base municipal de Santa Catarina (295 municípios) montada **direto das fontes oficiais**, com cada valor marcado pela origem e ligado ao arquivo bruto de onde saiu. Inclui um painel para selecionar municípios e variáveis e exportar para Excel.

## Como usar o painel

```powershell
.venv\Scripts\python -m http.server 8765 --bind 127.0.0.1 --directory dashboard
```

Depois abra http://127.0.0.1:8765 no navegador.

1. **Municípios**: busque pelo nome ou adicione um grupo inteiro (região intermediária ou imediata, meso ou microrregião).
2. **Indicadores**: ficam agrupados por tema. Cada um tem uma etiqueta de origem e um tooltip com o método.
3. **Anos**: escolha o ano mais recente de cada indicador ou um intervalo.
4. **Ver**: aba *Tabela* (clique em qualquer número para ver a tabela de origem, a seleção exata e o link de consulta), *Gráfico de linha* (até 8 municípios), *Mapa* (um indicador e um ano para os 295 municípios; hachura = estimado; clique seleciona) e *Metodologia e fontes*.
5. **Baixar Excel**: o arquivo traz as abas `dados` (largo), `dados_longo` (um valor por linha, com origem, mín–máx, tabela na fonte, seleção exata, link de consulta e arquivo bruto), `dicionario` e `fontes` (URL, data e SHA-256 de cada arquivo bruto usado).

A seleção fica gravada no endereço da página (depois do `#`). Copiar o link reproduz a mesma seleção.

## Origem de cada número

| Origem | Significado | Como aparece |
|---|---|---|
| Direto da fonte | Número exatamente como a fonte publica | normal |
| Calculado da fonte | Conta exata sobre dados da fonte (soma de microdados, razão, per capita, %) | normal |
| **Estimado** | A fonte não publica (sigilo do IBGE ou ano sem dado) e o valor foi estimado | amarelo, itálico, com mín–máx |
| **Calculado de estimado** | Conta que usa ao menos um valor estimado | laranja, itálico |

## Estrutura

```
dashboard/                 SITE ESTÁTICO (é esta pasta que se publica; não precisa de servidor próprio)
  index.html               estrutura da página
  assets/css/style.css     aparência
  assets/js/app.js         lógica (filtros, tabela, gráfico, mapa, metodologia, exportação)
  data/data.js             GERADO pelo pipeline (não editar à mão)
  vendor/                  bibliotecas de terceiros (SheetJS + licença)
pipeline/                  código Python: extract → clean → mart → tests
  extract/  eNN_*.py       baixa as fontes para data/raw (e filtra SC para data/staging)
  clean/    cNN_*.py       padroniza em formato longo com origem por valor
  mart/     m01_build.py   junta tudo e gera dashboard/data/data.js
  tests/    tNN_*.py       reconciliação com a v5 e sanidade
  lib/                     funções comuns (download com hash, caminhos, indicadores)
  ref/                     tabelas de referência versionadas (mapa CNAE→corte, mapa município RFB→IBGE)
  run_all.py               roda tudo em ordem
data/                      NÃO versionado (gerado; dezenas de GB)
  raw/                     bruto IMUTÁVEL, como a fonte entrega; cada arquivo com .meta.json (URL, data, SHA-256)
  raw/manifest.csv         consolidado de todos os .meta.json
  staging/                 RAIS e CNPJ: só as linhas de SC, sem alterar valores
  clean/                   tabelas padronizadas (formato longo)
  mart/                    indicadores.parquet, catalogo.csv, municipios.csv
  tmp/                     descompactação temporária (pode apagar)
docs/                      auditoria da planilha v5, reconciliação, metodologia; docs/design/capturas = telas das rodadas de redesenho
references/                planilha v5 original (usada só pelos testes de reconciliação)
logs/                      saídas das execuções longas (não versionado)
requirements.txt           dependências Python
```

### Para alterar o site

- Texto e layout: `dashboard/index.html`; cores e espaçamentos: `dashboard/assets/css/style.css` (variáveis no topo); comportamento: `dashboard/assets/js/app.js`.
- Os dados nunca se editam no site: mude o pipeline e rode `pipeline/mart/m01_build.py`, que regrava `dashboard/data/data.js`.
- Para publicar (GitHub Pages, Netlify, servidor da instituição), basta copiar a pasta `dashboard/` inteira.
- **Ao publicar uma versão nova**, aumente o `?v=` dos três links em `index.html` (CSS, dados e JS); sem isso, quem já abriu o painel pode continuar vendo a versão antiga guardada no navegador.
- **Compressão:** `data.js` tem ~14 MB, mas cai para ~2,7 MB com gzip/brotli. GitHub Pages e Netlify comprimem sozinhos; em servidor próprio, ative a compressão para `.js`.
- **Segurança:** o site é estático, sem login, sem banco e sem chamadas externas. `index.html` traz uma Content-Security-Policy que só permite scripts e estilos do próprio site e bloqueia conexões de rede; links externos abrem com `noopener`. Se o servidor permitir cabeçalhos, acrescente `X-Content-Type-Options: nosniff` e `Referrer-Policy: no-referrer`. Procedência da biblioteca de terceiros: `dashboard/vendor/README.md`.

### Publicar no GitHub Pages

Site no ar: https://kauemicheletti.github.io/painel-municipios-sc/ (repositório `kauemicheletti/painel-municipios-sc`).

O GitHub Pages serve a branch `gh-pages`, que contém só a pasta `dashboard/`. Para publicar uma versão nova, depois do commit na `main`:

```powershell
git push origin main; git push origin "$(git subtree split --prefix dashboard main):refs/heads/gh-pages" --force
```

O `.gitignore` deixa de fora `data/`, `logs/`, `references/*.xlsx` e `.venv/`; os dados ficam nas Releases do repositório (veja "Dados na nuvem").
## Dados na nuvem

Tudo o que fica fora do repositório (`data/`, ~9 GB) está guardado nas Releases:
https://github.com/kauemicheletti/painel-municipios-sc/releases/latest

| Arquivo | Conteúdo |
|---|---|
| `dados-processados.tar` | `data/mart`, `data/clean`, `data/staging` e `data/raw/manifest.csv` |
| `brutos-ibge-datasus-inep-mds-tesouro.tar` | arquivos brutos dessas fontes, com os `.meta.json` |
| `brutos-mte-rais.tar` | microdados RAIS (MTE) |
| `brutos-rfb-cnpj.tar.part001…` | CNPJ da Receita Federal, em partes de até 1,9 GB |
| `SHA256SUMS.txt` | hash de cada arquivo acima |

Para remontar `data/` depois de baixar tudo numa pasta:

```powershell
.venv\Scripts\python -I pipeline\tools\empacotar_dados.py --restaurar <pasta com os downloads>
```

Para gerar uma nova versão dos pacotes: `.venv\Scripts\python -I pipeline\tools\empacotar_dados.py data\_release`, depois `gh release create` com os arquivos de `data\_release`.
## Reproduzir ou atualizar

Primeira vez (Python 3.13):

```powershell
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\python -I pipeline\run_all.py
```

Esse comando baixa só o que falta, recalcula tudo e roda os testes. Para atualizar uma fonte, apague o arquivo em `data/raw` (com o `.meta.json`) e rode de novo. A primeira execução baixa cerca de 3 GB (RAIS e DATASUS) mais uns 7 GB do CNPJ e leva algumas horas, porque o Siconfi limita a taxa de consultas.

## Auditar um número

1. No painel, clique no número; ou, na aba `dados_longo` do Excel, veja `origem`, `tabela_na_fonte`, `selecao_e_metodo` e `consulta_na_fonte` (IBGE: link já filtrado no município, ano, variável e categorias; microdados: arquivo oficial + filtro descrito).
2. Em `data/raw/manifest.csv` (ou na aba `fontes`), o arquivo tem URL, data e SHA-256. Baixe pela URL e compare o hash.
3. Para os "calculados", o método de cada indicador está no `dicionario` (`metodo`) e no código em `pipeline/clean/`.
4. Para os "estimados" do CEMPRE, veja `docs/02_metodologia.md` e `pipeline/clean/c03_cempre_cortes.py`.

**Auditoria amostral automática:** `.venv\Scripts\python -I pipeline\run_all.py --auditoria` (ou só `pipeline\tests\t04_auditoria_amostral.py`) sorteia 59 valores por fonte × origem, confere cada um na API oficial ou recalculando dos arquivos brutos com código independente, e grava o resultado em `docs/03_auditoria_amostral.md`.
