# Municípios de Santa Catarina — dados rastreáveis

**Painel:** https://kauemicheletti.github.io/painel-municipios-sc/

![Painel com mapa de Santa Catarina e gráfico ao lado](docs/design/capturas/rodada3/4-desktop-mapa-e-grafico.png)

Base de dados dos **295 municípios catarinenses**, com **200 indicadores** de 2002 a 2026, montada direto das fontes oficiais. Cada número carrega sua origem e aponta para o arquivo de onde saiu.

## Objetivo

Comparar municípios de Santa Catarina em economia, emprego, empresas, população, finanças públicas, saúde, educação e assistência social, usando só números que possam ser conferidos.

Três princípios guiam o projeto:

- **Rastreabilidade.** Todo valor leva à tabela de origem, à seleção exata (município, ano, variável, filtro) e ao arquivo bruto baixado, que tem data e hash SHA-256.
- **Transparência sobre o que é estimado.** Quando a fonte não publica um número (por exemplo, por sigilo estatístico), a estimativa vem marcada e, sempre que possível, acompanhada do intervalo mínimo–máximo possível.
- **Reprodutibilidade.** Os números do painel são gerados por código, a partir dos arquivos brutos guardados sem alteração.

## O painel

- **Tabela:** municípios × indicadores × anos. Um clique em qualquer número mostra de onde ele veio e a posição do município no estado.
- **Gráficos:** séries no tempo, variação percentual acumulada ou anual, e participação de cada município na seleção, com escala linear ou logarítmica.
- **Mapa:** os 295 municípios coloridos por um indicador, com zoom e gráfico ao lado.
- **Filtros:** municípios por região (IBGE), por porte (população, PIB ou VAB) e perguntas prontas. Opção "por mil habitantes" para comparar municípios de tamanhos diferentes.
- **Exportação:** CSV e Excel. O Excel traz, para cada valor, a origem, a tabela na fonte, o link de consulta e o hash do arquivo bruto.

A seleção fica gravada no endereço da página, então copiar o link reproduz a mesma visão.

## Fontes

| Tema | Fonte | Anos |
|---|---|---|
| Estabelecimentos, pessoal ocupado e salários por setor (CNAE) | IBGE — CEMPRE (SIDRA 6450 e 9528) | 2006–2024 |
| Emprego formal e estabelecimentos por setor e porte | MTE/PDET — microdados da RAIS | 2006–2025 |
| Empresas (CNPJ): ativas, aberturas, baixas, MEI, porte | Receita Federal — Dados Abertos do CNPJ | 2006–2025 + posição atual |
| População | IBGE — estimativas, Contagem 2007, Censos 2010 e 2022 | 2002–2026 |
| Censo 2022: idade, renda, alfabetização, saneamento, urbanização | IBGE — SIDRA | 2022 |
| PIB e valor adicionado (VAB) | IBGE — PIB dos Municípios (SIDRA 5938) | 2002–2023 |
| Agropecuária | IBGE — Censo Agro 2017 | 2017 |
| Educação (Ideb) | INEP | 2005–2025 |
| Saúde: óbitos, nascidos vivos, leitos | DATASUS — SIM, SINASC, CNES | 2006–2025 |
| Assistência social | MDS/SAGI — MI Social | 2012–2025 |
| Receitas e despesas municipais | Tesouro Nacional — Siconfi (DCA) | 2014–2025 |

Indicadores por tema: Empresas — CNPJ (57), Empresas e emprego — RAIS (46), Empresas e emprego — CEMPRE (31), Finanças municipais (21), Renda e economia (16), População e território (11), Saúde e saneamento (8), Assistência social (6), Educação (4).

## Origem de cada número

A classificação vale **valor por valor**, não só por indicador.

| Origem | Significado |
|---|---|
| **Direto da fonte** | Número exatamente como a fonte publica |
| **Calculado da fonte** | Conta exata sobre números publicados: soma de microdados, razão, per capita ou % |
| **Estimado** | A fonte não publica o número (sigilo ou ano sem dado oficial); o valor é estimado e, quando possível, vem com mínimo e máximo |
| **Calculado de estimado** | Conta que usa ao menos um valor estimado |

Exemplo: o PIB per capita é "calculado da fonte" de 2002 a 2022, mas "calculado de estimado" em 2023, porque o IBGE não publicou a população de 2023 e ela foi interpolada.

## Metodologia

### Estimativas

- **CEMPRE (pessoal ocupado por município × setor).** O IBGE oculta células com poucas empresas. A estimativa usa toda a hierarquia publicada no município (total → seção → divisão → grupo): o que sobra de cada nível é repartido entre os itens ocultos, com peso pelo número de estabelecimentos. Quando só um item está oculto, o valor é deduzido exatamente. Para cada setor calcula-se também o **intervalo possível**; se mínimo e máximo coincidem, o valor é exato.
- **MEI em anos passados (CNPJ).** A Receita publica só o período mais recente de opção pelo MEI. Quem entrou e saiu mais de uma vez perde os períodos anteriores, então anos antigos tendem a ficar subestimados.
- **População de 2023.** Sem estimativa nem censo, ela é interpolada entre 2022 e 2024.

### Definições

- **Cortes setoriais:** Tecnologia (TIC, OCDE/IBGE), Hotelaria e Turismo (ACT, IPEA/MTur) e serviços básicos, técnicos e especializados (Eurostat LKIS/KIS), sobre 285 grupos da CNAE 2.0.
- **Porte na RAIS:** régua do Sebrae aplicada aos vínculos do *estabelecimento*. Indústria e construção: micro até 19, pequena 20–99, média 100–499, grande 500+. Demais setores: micro até 9, pequena 10–49, média 50–99, grande 100+.
- **Porte no CNPJ:** enquadramento declarado à Receita (MEI, ME, EPP, demais), não o faturamento real.
- **CEMPRE, RAIS e CNPJ medem coisas diferentes** e não devem bater: o CEMPRE conta pessoal ocupado (inclui sócios), a RAIS conta vínculos formais em 31/12 e o CNPJ conta cadastros.

### Cuidados de interpretação

- **CEMPRE 2021→2022** e **RAIS 2023:** quebras de série pela adoção do eSocial.
- **População 2021→2022:** as estimativas anteriores ao Censo 2022 não foram revistas, e alguns municípios mostram saltos de nível.
- **VAB 2022–2023:** o IBGE ainda não publicou o VAB municipal por atividade.
- **Mortalidade infantil:** em municípios pequenos, um óbito muda muito a taxa. Prefira somar vários anos.
- **Siconfi:** valores declarados pelo próprio município. Quem não declarou no ano fica vazio.

### Verificação

- **Testes de sanidade e de consistência:** por exemplo, a soma dos setores bate com o total do município, e nenhuma estimativa fica fora do intervalo possível.
- **Reconciliação com a planilha anterior (v5):** o novo método mostrou que 13.790 combinações município × setor tratadas antes como estimadas são exatas.
- **Auditoria amostral:** valores sorteados por fonte e origem são conferidos na API oficial ou recalculados a partir dos arquivos brutos com código independente.

Detalhes completos: [metodologia](docs/02_metodologia.md) · [auditoria da planilha v5](docs/01_auditoria_planilha_v5.md) · [reconciliação](docs/reconciliacao_v5.md) · [auditoria amostral](docs/03_auditoria_amostral.md)

## Dados completos

Os arquivos brutos exatamente como as fontes entregaram (cerca de 9 GB), as tabelas padronizadas e o manifesto com URL, data e SHA-256 de cada download estão nas [Releases](https://github.com/kauemicheletti/painel-municipios-sc/releases/latest):

| Arquivo | Conteúdo |
|---|---|
| `dados-processados.tar` | tabelas padronizadas, indicadores finais e manifesto dos downloads |
| `brutos-ibge-datasus-inep-mds-tesouro.tar` | arquivos brutos dessas fontes |
| `brutos-mte-rais.tar` | microdados da RAIS |
| `brutos-rfb-cnpj.tar.part001…004` | Dados Abertos do CNPJ, em partes |
| `SHA256SUMS.txt` | hash de cada pacote |

Para remontar a pasta `data/` a partir dos pacotes baixados: `python -I pipeline/tools/empacotar_dados.py --restaurar <pasta>`.

## Organização do repositório

```
dashboard/   painel (HTML, CSS, JavaScript e os dados já processados)
pipeline/    código Python: extração → limpeza → indicadores → testes
docs/        metodologia, auditorias e reconciliação
```
