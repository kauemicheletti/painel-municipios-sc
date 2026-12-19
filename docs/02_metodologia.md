# Metodologia

## 1. Fontes extraídas (camada raw)

| Tema | Fonte | O que foi baixado | Anos |
|---|---|---|---|
| Estabelecimentos, PO, assalariados, salários por CNAE | IBGE CEMPRE, SIDRA 6450 e 9528 | município × (total, seção, divisão, grupo); estadual para reconciliação | 2006–2024 |
| Emprego formal e estabelecimentos por CNAE e porte | MTE/PDET, microdados RAIS Estabelecimentos | arquivo nacional por ano (filtrado para SC no staging, sem alterar valores) | 2006–2025 |
| População | IBGE: estimativas (6579), Contagem 2007 (793), Censos 2010 (202) e 2022 (4714) | município | 2002–2026 |
| Censo 2022 | IBGE: área e densidade (4714), crescimento (4709), idade (9514), urbana/rural (10211), envelhecimento (10097), alfabetização (10091), renda per capita (10295), renda do trabalho (10289), esgoto (6805), água (6803) | município | 2022 |
| PIB e VAB | IBGE PIB dos Municípios (5938) | município | 2002–2023 (VAB até 2021) |
| Agropecuária | IBGE Censo Agro 2017 (6889, 6898) | município | 2017 |
| Educação | INEP, planilhas de divulgação do Ideb (edição 2025) | município, rede pública | 2005–2025 |
| Saúde | DATASUS: SIM (óbitos), SINASC (nascidos vivos), CNES-LT (leitos, dezembro) | microdados SC | 2006–2025 |
| Assistência social | MDS/SAGI, MI Social (dezembro de cada ano) | município | 2012–2025 |
| Finanças | Tesouro/Siconfi, DCA Anexos I-C (receitas) e I-E (despesas por função) | município | 2014–2025 |
| Empresas (CNPJ) | Receita Federal, Dados Abertos do CNPJ: snapshot mensal (link oficial no dados.gov.br → compartilhamento público arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9). Estabelecimentos, Empresas, Simples e tabelas de domínio; Sócios não | microdados nacionais, filtrados para SC no staging | snapshot 2026-12; séries 2006–2025 reconstituídas |

Cada arquivo bruto tem um `.meta.json` com URL, data/hora UTC e SHA-256 do conteúdo original. `data/raw/manifest.csv` consolida tudo.

## 2. Classificação de origem

A regra vale para cada **valor**, não só para cada indicador. Exemplo: o PIB per capita é "calculado da fonte" em 2002–2022, mas "calculado de estimado" em 2023, porque o IBGE não publicou população de 2023 e ela foi interpolada.

## 3. Estimativas

### 3.1 CEMPRE: pessoal ocupado por município × setor (corte)

O IBGE esconde ("X") células com poucas empresas. O total do município, as seções e divisões costumam ser publicados. O método usa **toda a hierarquia publicada no município**:

1. **Piso**: valor publicado, ou soma dos descendentes publicados.
2. **De cima para baixo** (Total → seção → divisão → grupo): a sobra do nó pai (pai − filhos publicados − pisos dos filhos ocultos) é repartida entre os filhos ocultos. O peso de cada um é estabelecimentos × média de PO por estabelecimento do mesmo grupo em SC.
3. **Dedução exata**: se só um filho está oculto e o pai é conhecido, o valor é exato.
4. **Intervalo exato dentro da hierarquia**: cada grupo oculto pertence ao nó conhecido mais próximo acima (A), cuja massa oculta H(A) é conhecida.
   - Máximo do setor = conhecido + Σ H(A).
   - Mínimo do setor = conhecido + Σ dos H(A) cujos grupos ocultos são todos do setor.
   - Se mínimo = máximo, o setor é **exato** (origem "calculado da fonte").
5. Se o próprio total do município é sigiloso, o setor que depende de rateio fica vazio.

**Testes** (`pipeline/tests/t02_cempre_cortes.py`): a soma dos setores bate com o total do município; nenhum valor fica fora do intervalo; as linhas exatas têm intervalo zero.

**Diferença em relação à v5.** A v5 só ancorava no total do município e no total estadual do setor (IPF), sem usar as seções e divisões publicadas no município. Com elas:

- 13.790 linhas município × setor que a v5 tratava como estimadas são, na verdade, **exatas**. Exemplo: Agropecuária = seção A, publicada na maioria dos municípios.
- Em cerca de 25 mil linhas, a estimativa da v5 fica **fora do intervalo possível** dado o que o IBGE publica. Exemplo verificado: em Florianópolis (2014), a divisão 78 publicada (15.556) obriga Serviços técnicos a somar exatamente 33.546 pessoas; a v5 estimou 19.530.

Detalhes em `docs/reconciliacao_v5.md`.

### 3.2 CNPJ: MEI existentes em anos passados

A Receita publica só a situação atual de cada CNPJ e o **último** período de opção pelo MEI (data de opção e de exclusão). A série cnpj_mei_existentes conta, em 31/12 de cada ano, estabelecimentos não baixados cuja opção MEI vigente cobria a data. Quem entrou e saiu do MEI mais de uma vez perde os períodos anteriores, então anos antigos tendem a ser **subestimados**. Por isso a série é marcada como **estimado** (sem intervalo, pois o tamanho do viés não é observável).

### 3.3 População em anos sem número oficial

2023 não tem estimativa nem censo. Usa-se interpolação linear entre os anos vizinhos com dado oficial (2022 e 2024), com origem "estimado". Tudo que a usa (per capita de 2023) vira "calculado de estimado".

## 4. Definições

- **Cortes setoriais**: os mesmos da v5 (`pipeline/ref/mapa_cnae_cortes_v5.csv`, 285 grupos CNAE 2.0). Tecnologia = TIC OCDE/IBGE; Hotelaria e Turismo = ACT IPEA/MTur; serviços básicos, técnicos e especializados = Eurostat LKIS/KIS. Tecnologia e Turismo têm prioridade sobre os demais.
- **Porte (RAIS)**: régua Sebrae de empregados aplicada aos vínculos ativos **do estabelecimento**. O arquivo público não identifica a empresa, então este não é o porte da empresa. Indústria e construção: micro ≤19, pequena 20–99, média 100–499, grande 500+. Demais setores: micro ≤9, pequena 10–49, média 50–99, grande 100+.
- **CNPJ (Receita Federal)**: unidade = estabelecimento (matriz ou filial) no município, pelo CNAE principal. "Empresarial" = natureza jurídica do grupo 2 (exclui órgãos públicos e entidades sem fins lucrativos; o indicador cnpj_ativos_todos inclui todos). Porte = enquadramento **declarado** à Receita (LC 123/2006: ME até R$ 360 mil de receita bruta anual, EPP até R$ 4,8 milhões, "demais" acima ou não enquadrado); MEI pela opção no Simples. O porte é da empresa e vale para todas as filiais. Município: o CNPJ usa o código TOM/Siafi; a correspondência com o código IBGE está em pipeline/ref/mapa_municipio_rfb_ibge.csv (nome normalizado + exceções manuais, conferido 295/295).
- **CEMPRE × RAIS**: o CEMPRE conta pessoal ocupado (inclui sócios e proprietários) por unidade local. A RAIS conta vínculos formais ativos em 31/12. Os dois medem coisas diferentes e não devem bater.

## 5. Cuidados de interpretação (quebras e limites)

- **CEMPRE 2021→2022**: o cadastro passou a usar o eSocial (nota técnica IBGE 01/2024). São tabelas diferentes (6450 e 9528).
- **RAIS 2023**: o número de estabelecimentos declarados salta (eSocial). Os indicadores usam só estabelecimentos com ≥1 vínculo, o que suaviza o salto, mas a quebra existe.
- **População 2021→2022**: as estimativas anteriores ao Censo 2022 não foram revistas pelo IBGE. Alguns municípios (ex.: Palhoça) mostram saltos reais de nível.
- **VAB municipal 2022–2023**: o IBGE ainda não abriu o VAB por atividade (só o PIB).
- **Mortalidade infantil**: em municípios pequenos, um óbito muda muito a taxa. Para comparar, prefira somar vários anos (óbitos e nascidos estão disponíveis separados).
- **Ideb**: rede pública (ensino médio desde 2017 por município).
- **MI Social**: Bolsa Família ausente em 2 anos de transição (Auxílio Brasil).
- **CNPJ**: os números "ativos" são a posição no snapshot (ano = ano do snapshot). As séries anuais (aberturas, baixas, existentes) são reconstituídas do snapshot: "existentes" inclui inaptos e suspensos, porque o histórico dessas situações não é publicado. CNPJ ativo não significa empresa operando (há muitos MEI inativos de fato). CNPJ, CEMPRE e RAIS medem coisas diferentes: CNPJ conta cadastros, RAIS conta quem tem empregado, CEMPRE conta unidades com atividade.
- **Siconfi**: valores declarados pelo município. Município sem declaração no ano fica vazio. O plano de contas da receita mudou em 2018; as contas são localizadas pelo nome, dentro do ramo correto (`pipeline/clean/c05_financas.py`).

## 6. O que a v5 tinha e ficou de fora (e por quê)

| Item da v5 | Situação | Motivo |
|---|---|---|
| Bloco A estadual (CEMPRE por corte, SC) | Fora do painel; o bruto está em `cempre_uf` | O escopo combinado é municipal |
| Bloco B (PO por porte, otimizador de entropia) | Substituído pela RAIS por porte | A RAIS dá o porte sem estimativa; o otimizador da v5 não era reproduzível (script ausente) |
| Porte por faturamento (Receita Federal, CNPJ) | Incluído (tema "Empresas — CNPJ") | Porte **declarado** (MEI/ME/EPP/demais), não o faturamento real, que é sigiloso |
| Contas Regionais e deflatores | Fora | São estaduais |
| IDHM | Fora | O último é de 2010; o Censo 2022 traz renda, alfabetização e saneamento mais atuais |
