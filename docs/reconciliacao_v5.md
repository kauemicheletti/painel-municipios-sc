# Reconciliação: dados baixados da fonte × planilha v5

Gerado por `pipeline/tests/t01_reconcilia_v5.py`.

## 1. Estado: Raw_estado × SIDRA 6450/9528

- Células comparadas: 29,944; iguais: 29,944; diferentes: 0; só na v5: 0; só na fonte: 0

## 2. Municípios: entradas de Calc_municipios × somas a partir da fonte

| Bloco | Corte | Linhas | Divergentes | Maior diferença |
|---|---|---|---|---|
| Estabelecimentos | Comércio | 5,592 | 0 | 0 |
| Estabelecimentos | Indústria | 5,592 | 0 | 0 |
| Estabelecimentos | Agropecuária | 5,592 | 0 | 0 |
| Estabelecimentos | Serviços básicos | 5,592 | 0 | 0 |
| Estabelecimentos | Serviços técnicos | 5,592 | 0 | 0 |
| Estabelecimentos | Serviços especializados | 5,592 | 0 | 0 |
| Estabelecimentos | Tecnologia | 5,592 | 0 | 0 |
| Estabelecimentos | Hotelaria e Turismo | 5,592 | 0 | 0 |
| Estabelecimentos | Fora do escopo | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Comércio | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Indústria | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Agropecuária | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Serviços básicos | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Serviços técnicos | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Serviços especializados | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Tecnologia | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Hotelaria e Turismo | 5,592 | 0 | 0 |
| PO publicado (Σ grupos publicados) | Fora do escopo | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Comércio | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Indústria | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Agropecuária | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Serviços básicos | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Serviços técnicos | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Serviços especializados | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Tecnologia | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Hotelaria e Turismo | 5,592 | 0 | 0 |
| PO: estabelecimentos em grupos sigilosos | Fora do escopo | 5,592 | 0 | 0 |
| PO total do município | — | 5,592 | 0 | 0 |

## 3. PIB municipal: MUN_PIB_VAB × SIDRA 5938

| Variável | Comparadas | Divergentes | Só na fonte | Só na v5 |
|---|---|---|---|---|
| PIB | 6,468 | 0 | 0 | 0 |
| VAB_total | 5,878 | 0 | 0 | 0 |
| VAB_agropecuaria | 5,878 | 0 | 0 | 0 |
| VAB_industria | 5,878 | 0 | 0 | 0 |
| VAB_servicos_privados | 5,878 | 0 | 0 | 0 |
| VAB_adm_publica | 5,878 | 0 | 0 | 0 |
## 4. CEMPRE município × corte: estimativa nova × MUN_cortes da v5 (PO)

- Linhas comparadas: 47,632. Linhas que deixaram de ser estimativa (viraram dedução exata ou publicação usando seções/divisões publicadas): 13,790.
- Entre as linhas exatas na versão nova, diferença máxima para a v5: 14,016 pessoas.
- Linhas estimadas: diferença mediana 17.7%, p90 68.6%, máxima 16,952 pessoas.
- Estimativa da v5 fora do intervalo [mín, máx] da versão nova: 25,523 linhas.

Por corte (linhas estimadas na versão nova):

| Corte | Linhas estimadas | % das linhas | Mediana dif. vs v5 | Mediana % estimado (nova) | Mediana % estimado (v5) |
|---|---|---|---|---|---|
| Agropecuária | 1,549 | 32% | 37.2% | 0% | 100% |
| Comércio | 645 | 12% | 0.5% | 0% | 10% |
| Fora do escopo | 2,570 | 46% | 18.7% | 0% | 100% |
| Hotelaria e Turismo | 4,945 | 89% | 12.9% | 33% | 40% |
| Indústria | 4,210 | 75% | 11.0% | 31% | 47% |
| Serviços básicos | 5,076 | 91% | 8.0% | 19% | 24% |
| Serviços especializados | 4,989 | 90% | 25.8% | 70% | 73% |
| Serviços técnicos | 3,434 | 65% | 33.4% | 28% | 91% |
| Tecnologia | 3,745 | 93% | 30.6% | 100% | 100% |
