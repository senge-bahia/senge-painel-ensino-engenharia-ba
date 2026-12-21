# Ensino de engenharia na Bahia (Senge Bahia)

Painel com instituições, cursos, ingressantes, matriculados, formados e docentes dos cursos de graduação da Bahia cujos egressos recebem título profissional do Sistema Confea/Crea, de 2015 a 2025, o perfil de quem se forma (sexo, idade, cor ou raça, cotas e financiamento) e o emprego formal na área (RAIS e Caged). Uma página única (`index.html`), publicada pelo GitHub Pages e incorporada no Google Sites.

Autoria: Adinailson Guimarães de Oliveira, diretor de comunicação do Senge Bahia.

## O que entra

Cursos de graduação (bacharelado e tecnológico) cujo título consta no Catálogo de Títulos Profissionais do Confea, versão de junho de 2026 (Resolução Confea 1.162/2025): engenharias, agronomia, geologia, geofísica, geografia (bacharelado), urbanismo, design de interiores e tecnólogos com título no Catálogo. Ficam fora licenciaturas, tecnólogos de informática sem título no Catálogo, Arquitetura e Urbanismo (CAU) e cursos técnicos de nível médio.

A ligação entre o nome do curso no Censo e o título do Catálogo está em `scripts/tabelas/correspondencia_cursos_titulos.csv`, feita à mão. Cursos tecnológicos sem título correspondente ficam fora das contagens e aparecem em `saida/painel/ensino_a_confirmar.csv`, para confirmação com o Crea-BA. O arquivo `titulos_confea_catalogo_jun2026_rascunho.csv` foi extraído do PDF e tem títulos truncados: serve de consulta, não de fonte.

O mesmo arquivo lista também 9 bacharelados de engenharia que entram pela regra das engenharias, mas não têm título localizado no Catálogo (por exemplo "Engenharia" genérica e Engenharia de Dados); eles ficam como "Não classificada" em Modalidade do Sistema, sem suposição de modalidade.

## Fontes (todas públicas)

| Dado | Fonte | Arquivo |
| --- | --- | --- |
| Cursos, vagas, ingressantes, matrículas, concluintes | Censo da Educação Superior (INEP). 2015 a 2024 via Base dos Dados (BigQuery), conferido contra os microdados oficiais; 2025 direto dos microdados do INEP | `dados_publicos_brutos/censo_cursos_recorte_ba_2015_2024.csv` e `censo_cursos_recorte_ba_2025.csv` |
| Instituições e docentes (instituição inteira) | Censo da Educação Superior, tabela `ies` | `dados_publicos_brutos/censo_ies_recorte_2015_2024.csv` e `censo_ies_recorte_2025.csv` |
| CPC e IGC | INEP, edição 2023 | `dados_publicos_brutos/CPC_2023.xlsx`, `IGC_2023.xlsx` |
| Perfil de concluintes e ingressantes (sexo, idade, cor ou raça, reserva de vaga, FIES e Prouni) | Censo da Educação Superior, tabela `curso` | `dados_publicos_brutos/censo_perfil_alunos_recorte_ba_2015_2024.csv`, `censo_perfil_alunos_recorte_ba_2025.csv` e `censo_perfil_ppi_2024_ba.csv` (reserva de vaga por PPI em 2024, que a Base dos Dados traz zerada) |
| Vínculos formais em ocupações de engenharia, agronomia e geologia na Bahia, 2015 a 2025 | RAIS (Ministério do Trabalho e Emprego), via Base dos Dados | `dados_publicos_brutos/rais_ocupacoes_engenharia_ba_2015_2025.csv` |
| Admissões e desligamentos nas mesmas ocupações, 2020 a abril de 2026 | Novo Caged (Ministério do Trabalho e Emprego), via Base dos Dados | `dados_publicos_brutos/caged_ocupacoes_engenharia_ba_2020_2026.csv` |
| Territórios de identidade | Governo da Bahia, via DIEESE | `saida/painel/territorios_identidade_ba.csv` |

O INEP não publica docentes por curso.

### Censo 2025: o que muda

O Censo de 2025 foi divulgado em 26/11/2026 e vem direto dos microdados do INEP (`https://download.inep.gov.br/microdados/microdados_censo_educacao_superior_2025.zip`, 272 MB), lidos por `scripts/extrair_censo.py`, sem BigQuery nem chave. Três diferenças em relação aos anos anteriores:

- **EaD por polo.** Na tabela de cursos de 2025 o ensino a distância só aparece no local de registro do curso (na Bahia, 14 locais em 8 municípios). Os polos estão na tabela de alunos, no nível "local de oferta" (237 municípios). O painel usa esse nível, que dá os mesmos totais dos anos anteriores.
- **Perfil só do presencial.** Nesse nível o INEP suprime valores pequenos de sexo, idade, cor, cotas e financiamento, então o perfil do EaD vem quase todo vazio. Em 2025 o perfil cobre o presencial (55% dos formados); a coluna "% dos formados com perfil publicado" mostra isso.
- **Semipresencial.** Modalidade nova em 2025 (Decreto 12.456/2025), tratada à parte no painel.

O INEP gravou alguns valores a partir de mil com ponto de milhar (por exemplo `1.273` para 1273); o extrator corrige isso e informa quantos casos tratou. Os formados caem de 6.913 (2024) para 4.854 (2025) no recorte: no presencial a queda acompanha a turma menor que entrou em 2020; no EaD o INEP não publicou explicação. Brasil todo ficou estável (1,334 mi para 1,342 mi).

A RAIS e o Caged contam só emprego formal e informam a ocupação (CBO 2002), não o curso: não incluem autônomos, pessoas jurídicas nem quem trabalha fora da Bahia. Ocupações usadas: famílias 2140 e 2142 a 2149 (engenharia), 2134 (geologia e geofísica) e 2221 (agronomia); arquitetos (2141) ficam de fora.

A aba "Relatório" do painel reúne os principais achados com a fonte de cada número e tem botão para salvar em PDF. Uma cópia do PDF está em `saida/relatorio/`.

## Como refazer

```
python scripts/extrair_censo.py <ano> <zip do Censo>   # só quando sair um Censo novo: gera os CSVs desse ano
python scripts/montar_painel_ensino.py   # monta saida/painel/ensino_*.csv e confere os totais
python scripts/gerar_painel_ensino.py    # gera saida/painel_ensino_engenharia_ba.html
```

Copie o HTML gerado para `index.html` para atualizar a página.

Os CSVs da planilha ficam em `saida/planilha/`. O arquivo `presenca_instituicoes.csv` diz em que município cada instituição é contada em cada ano (curso presencial ou polo de EaD, com os cursos e as matrículas); a sede não entra. A aba de cursos é dividida em partes de até 1,7 MB (`cursos_2015_2019.csv`, `cursos_2020.csv`, ..., `cursos_2025_1de2.csv`, `cursos_2025_2de2.csv`), porque o IMPORTDATA do Google Sheets recusou arquivos grandes (10 MB e 2,2 MB falharam com "o recurso no conteúdo do URL excedeu o tamanho máximo"; 1,8 MB passou). Sempre que o montar gerar uma parte com nome novo, crie na planilha uma aba com esse nome e a fórmula `=IMPORTDATA("https://raw.githubusercontent.com/senge-bahia/senge-painel-ensino-engenharia-ba/main/saida/planilha/<parte>.csv";";")` na célula A1; apague as abas de partes que deixaram de existir. Precisa de `openpyxl`.

## Atualização anual do Censo

O arquivo `.github/workflows/novo-censo.yml` procura, toda segunda-feira, o Censo do ano seguinte ao último incorporado no site do INEP (só um pedido HEAD, sem baixar). Quando ele existe:

1. baixa os microdados e extrai o recorte da Bahia (`scripts/extrair_censo.py`);
2. atualiza a série do IPCA do IBGE (`scripts/atualizar_ipca.py`, usada só para mostrar valores em reais corrigidos ao lado do original), refaz o painel, os CSVs da planilha e o PDF do relatório;
3. grava tudo no ramo `censo-AAAA` e abre um aviso (issue) com os totais contra o ano anterior, alertas de variação acima de 25% e o link para criar o pull request.

**Nada é publicado sozinho:** o painel só muda quando uma pessoa revisa e aceita o ramo. Não usa chave nem segredo. Para testar sem criar nada, rode o fluxo à mão (Actions, "Verificar novo Censo da Educação Superior", Run workflow) com `ano` = 2025 e `simular` = true: ele refaz 2025 do zero e o resultado tem de ser igual ao que está no repositório.

O extrator para com mensagem se o INEP mudar o leiaute das tabelas (coluna que sumiu). O que mudar de método de um ano para outro não dá para prever: foi o caso do ensino a distância em 2025, por isso a revisão humana. O GitHub desliga fluxos agendados de repositórios sem nenhuma atividade por 60 dias; se o aviso anual não chegar em outubro a dezembro, confira a aba Actions.

## O que continua manual

- **RAIS e Caged:** extraídos do BigQuery da Base dos Dados com consulta de leitura (ver `scripts/montar_painel_ensino.py`); precisam de credencial e ficam de fora da automação.
- **CPC e IGC** (`dados_publicos_brutos/*.xlsx`): baixar a nova edição do INEP quando sair.
- **Catálogo de Títulos do Confea** e a tabela `scripts/tabelas/correspondencia_cursos_titulos.csv`, feita à mão: curso novo de engenharia sem linha na tabela faz o montar parar com aviso.
- **Cursos a confirmar com o Crea-BA** (tecnólogos sem título no Catálogo).
- **Textos do painel** que falam só de 2025 (aba Fontes, aviso de perfil por polo): conferir se ainda valem.
