# Auditoria amostral do dashboard

Gerado por `pipeline/tests/t04_auditoria_amostral.py` (semente 20261219). Detalhe de cada valor conferido: `data/mart/auditoria_amostral.csv` (URL consultada ou filtro do recálculo, valor esperado e status).

**Desenho.** Estratos = fonte × origem, porque cada um passa por um caminho de código diferente. n = ⌈ln 0,05 / ln 0,95⌉ = 59 por estrato: sem divergências, a taxa de erro do estrato é < 5% com 95% de confiança. IBGE, Siconfi e MI Social são consultados ao vivo; RAIS, CNPJ, DATASUS e INEP são recalculados com código próprio a partir dos arquivos brutos, e o arquivo guardado é comparado com o publicado hoje (nível 2).

## Nível 1 — valores

| estrato | N | n | ok | divergentes | erros | indicadores | limite_sup_erro_95 |
|---|---|---|---|---|---|---|---|
| DATASUS / calculado_fonte | 5886 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| DATASUS/CNES + IBGE / calculado_estimado | 295 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| DATASUS/CNES + IBGE / calculado_fonte | 5593 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| DATASUS/CNES / calculado_fonte | 11800 | 59 | 59 | 0 | 0 | 2 | 4.4% |
| DATASUS/SIM / calculado_fonte | 5900 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| DATASUS/SINASC / calculado_fonte | 5900 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| IBGE / calculado_estimado | 295 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| IBGE / calculado_fonte | 8238 | 59 | 59 | 0 | 0 | 8 | 4.4% |
| IBGE / estimado | 295 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| IBGE / fonte | 52926 | 59 | 59 | 0 | 0 | 21 | 4.4% |
| IBGE/CEMPRE / calculado_fonte | 84351 | 59 | 59 | 0 | 0 | 22 | 4.4% |
| IBGE/CEMPRE / estimado | 61236 | 59 | 59 | 0 | 0 | 16 | 4.4% |
| IBGE/CEMPRE / fonte | 22364 | 59 | 59 | 0 | 0 | 4 | 4.4% |
| INEP / fonte | 7072 | 59 | 59 | 0 | 0 | 3 | 4.4% |
| MDS + IBGE / calculado_estimado | 295 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| MDS + IBGE / calculado_fonte | 3832 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| MDS/SAGI / fonte | 19458 | 59 | 59 | 0 | 0 | 5 | 4.4% |
| MTE/RAIS / calculado_fonte | 271400 | 59 | 59 | 0 | 0 | 31 | 4.4% |
| RFB/CNPJ / calculado_fonte | 134225 | 59 | 59 | 0 | 0 | 37 | 4.4% |
| RFB/CNPJ / estimado | 5900 | 59 | 59 | 0 | 0 | 1 | 4.4% |
| Tesouro/Siconfi + IBGE / calculado_estimado | 1176 | 59 | 59 | 0 | 0 | 4 | 4.4% |
| Tesouro/Siconfi + IBGE / calculado_fonte | 11376 | 59 | 59 | 0 | 0 | 4 | 4.4% |
| Tesouro/Siconfi / calculado_fonte | 4896 | 59 | 59 | 0 | 0 | 3 | 4.4% |
| Tesouro/Siconfi / fonte | 47118 | 59 | 59 | 0 | 0 | 16 | 4.4% |

`limite_sup_erro_95` = limite superior (Wilson, 95%) da taxa de divergência no estrato.

## Nível 2 — arquivo guardado × publicado hoje

| arquivo | bytes_manifest | bytes_origem_hoje | tamanho_igual | sha_local_ok |
|---|---|---|---|---|
| datasus/cnes_lt/LTSC1012.DBC | 23106 | 23106 | True | True |
| datasus/cnes_lt/LTSC2412.DBC | 24243 | 24243 | True | True |
| datasus/cnes_lt/LTSC0812.DBC | 22238 | 22238 | True | True |
| datasus/sim/DOSC2014.DBC | 4066716 | 4066716 | True | True |
| datasus/sim/DOSC2009.DBC | 2287096 | 2287096 | True | True |
| datasus/sim/DOSC2021.DBC | 4838791 | 4838791 | True | True |
| datasus/sinasc/DNSC2020.DBC | 4877045 | 4877045 | True | True |
| datasus/sinasc/DNSC2021.DBC | 4789562 | 4789562 | True | True |
| datasus/sinasc/DNSC2018.DBC | 4951406 | 4951406 | True | True |
| inep/ideb/divulgacao_anos_finais_municipios_2025.zip | 24381009 | 24381009 | True | True |
| inep/ideb/divulgacao_ensino_medio_municipios_2025.zip | 8531020 | 8531020 | True | True |
| inep/ideb/divulgacao_anos_iniciais_municipios_2025.zip | 25308289 | 25308289 | True | True |
| mte/rais/estab_2006.zip | 64753714 | 64753714 | True | True |
| mte/rais/estab_2019.7z | 97089255 | 97089255 | True | True |
| mte/rais/estab_2021.7z | 102529877 | 102529877 | True | True |
| rfb/cnpj/2026-12/Estabelecimentos9.zip | 353805780 | 353805780 | True | True |
| rfb/cnpj/2026-12/Empresas0.zip | 588448407 | 588448407 | True | True |
| rfb/cnpj/2026-12/Estabelecimentos4.zip | 339625992 | 339625992 | True | True |
