# Auditoria da planilha `PMEs_SC_cortes_setoriais_v5(1).xlsx`

Data da auditoria: 19/12/2026. Arquivo: 29 abas, ~2,5 milhões de células preenchidas (≈2,1 mi fórmulas).

## 1. Classificação dos dados (4 categorias)

Legenda: **[1] Direto da fonte** · **[2] Calculado a partir da fonte** · **[3] Estimado** · **[4] Calculado a partir de estimados** · *(meta)* = metadado/classificação do autor.

| Aba | Colunas / conteúdo | Categoria | Rastreável dentro do arquivo? |
|---|---|---|---|
| Raw_estado | Estab., PO, assalariados, salários por grupo CNAE (SIDRA 6450/9528), "X" = sigilo, "-" = zero | [1] | **Sim**: URL da API por ano. Conferi 2006 na API ao vivo: valores batem. |
| Raw_empresas | Empresas e PO por grupo × faixa de tamanho (SIDRA 992/7528) | [1] | Sim (URL por ano) |
| MUN_PIB_VAB | PIB e VAB por setor, municípios (SIDRA 5938) | [1] | Parcial: sem URL, só valores colados |
| MUN_Agro_Censo2017 | Estab., valor da produção, PO (SIDRA 6898/6889) | [1] | Parcial: sem URL |
| Valor_ContasRegionais | `valor_corrente_milhoes`, `indice_volume` | [1] | Parcial: link do FTP, sem arquivo bruto |
| | `valor_R$2023_milhoes`, `deflator_implicito` | [2] | Valores colados, sem fórmula |
| Deflatores | Deflator VAB SC, IPCA média anual | [2] | **Não**: valores colados (IPCA anual = média de 12 meses da tabela 1737, cálculo externo) |
| Faturamento_RFB_grupo, MUN_Faturamento_RFB | Contagem de empresas por porte ME/EPP/Demais | [2] | **Não**: agregados de ~milhões de linhas do CNPJ feitos fora do arquivo; bruto ausente |
| Calc_municipios E–M, N–V, W–AE ("azul") | Estab. por corte, PO publicado Σ grupos, estab. em grupos sigilosos — por município | [2] (o LEIA-ME chama de "copiado do IBGE", mas são **somas** feitas fora) | **Não**: o dado município × grupo CNAE não está no arquivo |
| Calc_municipios AF | PO total publicado do município | [1] | Não (sem URL) |
| Calc_estado, linhas tipo `publicado` (7.027) e `deduzido` (24) | PO, assalariados, salários por grupo | [2] | Sim, por fórmula até Raw_estado |
| Calc_estado, linhas tipo `estimado` (435 de PO + análogas em assalariados/salários) | Rateio proporcional da sobra por nº de estabelecimentos | [3] | Sim, por fórmula |
| Calc_empresas "Otimizador (só X)" (cinza) | Mínima entropia (cvxpy), script `solveB.py` | [3] | **Não**: valores colados; o script não está no arquivo nem no diretório |
| Intervalos_porte I–J (cinza) | Mínimo/máximo por programação linear | [3] | **Não**: idem |
| Calc_municipios (sementes, voltas 1–4 do IPF) e MUN_cortes `pessoal_ocupado`, `assalariados`, `salarios` | Repartição município × corte | [3] quando `pct_PO_estimado` > 0, [2] quando = 0 | Sim, por fórmula (a partir das entradas não rastreáveis acima) |
| Abas de corte (Comércio… Turismo), bloco A: Estabelecimentos | Soma de grupos | [2] (100% publicado) | Sim |
| Abas de corte, bloco A: PO, assalariados, salários, PO/estab, salário médio | Soma de publicados + estimados | [4] (com % estimado ao lado) | Sim |
| Abas de corte, bloco B; Intervalos_porte D–H | Empresas por porte [2]; PO por porte [4] | misto | Parcial (depende do otimizador) |
| Resumo, Parcela_estimada, Somas_municipios, Verificacoes | Agregações e testes | [4] (Resumo PO), [2] (Resumo empresas) | Sim |
| MUN_cortes `salario_medio_mensal_R$` | salários ÷ 13 ÷ assalariados | [4] | Sim (convenção ÷13 é do autor) |
| Mapa_CNAE, Dic_CNAE | Corte de cada grupo CNAE | *(meta)* | Regra documentada, escolha do autor |

## 2. O que encontrei que importa para o seu objetivo (municípios)

1. **O nível municipal é o mais estimado e o menos rastreável.** Mediana da parcela estimada do PO por município × corte (todas as linhas 2006–2024):

   | Corte | Linhas com alguma estimativa | Mediana do % estimado |
   |---|---|---|
   | Comércio | 91% | 10% |
   | Serviços básicos | 99% | 24% |
   | Hotelaria e Turismo | 95% | 40% |
   | Indústria | 100% | 47% |
   | Tecnologia | 71% | 57% |
   | Serviços especializados | 99% | 72% |
   | Serviços técnicos | 93% | 85% |
   | Agropecuária | 83% | **100%** |

   O LEIA-ME fala em "Indústria ≈ 21%, Agro ≈ 33%" porque pondera pelo PO (dominado pelas cidades grandes). Para um município típico, o PO por corte é majoritariamente estimado.
2. **As entradas municipais não têm base bruta.** As somas por corte foram feitas fora da planilha a partir da tabela município × grupo CNAE, que não foi guardada. Não dá para auditar sem baixar de novo.
3. **Partes cinza não são reproduzíveis**: `solveB.py` (otimizador) e o script de programação linear não estão disponíveis.
4. A aba `Verificar_IBGE`, citada no LEIA-ME e no Metodo_v5, **não existe** no arquivo.
5. `MUN_Faturamento_RFB` liga por **nome** do município (296 nomes distintos para 295 municípios), não por código IBGE: risco de junção errada.
6. "Porte por faturamento" da Receita é o **enquadramento declarado** (ME/EPP/Demais) no CNPJ, não o faturamento real.
7. Pontos fortes: método documentado com referências, rótulo publicado/deduzido/estimado por linha, intervalos mín–máx, e Raw_estado confere com a API do IBGE.

## 2b. Resultado da reconciliação (depois de baixar tudo da fonte)

- **Entradas da v5 conferem 100% com a fonte**: Raw_estado (29.944 células), as entradas municipais de Calc_municipios (estabelecimentos, PO publicado e estabelecimentos sigilosos por corte, PO total; 5.592 linhas em cada bloco) e MUN_PIB_VAB. A v5 não inventou dados de entrada; faltava só o bruto para auditar.
- **As estimativas municipais da v5 têm um problema de método**: ignoram as seções e divisões CNAE publicadas no próprio município. Com elas, 13.790 linhas tratadas como estimadas são exatas, e cerca de 25 mil estimativas da v5 ficam fora do intervalo possível. Caso verificado: Florianópolis 2014, Serviços técnicos = 33.546 (exato pela divisão 78 publicada) contra 19.530 na v5. Ver `docs/reconciliacao_v5.md`.

## 3. Decisão: recomeçar da fonte, usando a v5 como especificação

Motivo: a camada que você mais vai usar (municípios) é justamente a que não pode ser auditada a partir do arquivo. Testei a API do SIDRA: ela devolve a tabela 6450 por município × grupo CNAE, então é viável baixar tudo e guardar o bruto.

Arquitetura proposta (Python, reprodutível com um comando):

```
data/raw/        bruto imutável: arquivo como a fonte devolve + manifesto (URL, data, SHA-256)
data/clean/      formato longo padronizado: cod_ibge, ano, variavel, valor, fonte_id
data/mart/       tabelas do dashboard, cada valor com coluna `origem`:
                 fonte | calculado_fonte | estimado | calculado_estimado (+ min/max quando estimado)
tests/           reconciliação: meu bruto × Raw_* da v5; somas filhos = pai; totais = IBGE
dashboard/       site estático (index.html + assets/ + data/), leve, com filtro de municípios/variáveis e exportação .xlsx
```
