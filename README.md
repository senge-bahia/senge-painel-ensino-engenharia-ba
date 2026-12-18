# Ensino de engenharia na Bahia (Senge Bahia)

Painel com instituições, cursos, ingressantes, matriculados, formados e docentes dos cursos de graduação da Bahia cujos egressos recebem título profissional do Sistema Confea/Crea, de 2015 a 2024, o perfil de quem se forma (sexo, idade, cor ou raça, cotas e financiamento) e o emprego formal na área (RAIS e Caged). Uma página única (`index.html`), publicada pelo GitHub Pages e incorporada no Google Sites.

Autoria: Adinailson Guimarães de Oliveira, diretor de comunicação do Senge Bahia.

## O que entra

Cursos de graduação (bacharelado e tecnológico) cujo título consta no Catálogo de Títulos Profissionais do Confea, versão de junho de 2026 (Resolução Confea 1.162/2025): engenharias, agronomia, geologia, geofísica, geografia (bacharelado), urbanismo, design de interiores e tecnólogos com título no Catálogo. Ficam fora licenciaturas, tecnólogos de informática sem título no Catálogo, Arquitetura e Urbanismo (CAU) e cursos técnicos de nível médio.

A ligação entre o nome do curso no Censo e o título do Catálogo está em `scripts/tabelas/correspondencia_cursos_titulos.csv`, feita à mão. Cursos tecnológicos sem título correspondente ficam fora das contagens e aparecem em `saida/painel/ensino_a_confirmar.csv`, para confirmação com o Crea-BA. O arquivo `titulos_confea_catalogo_jun2026_rascunho.csv` foi extraído do PDF e tem títulos truncados: serve de consulta, não de fonte.

O mesmo arquivo lista também 9 bacharelados de engenharia que entram pela regra das engenharias, mas não têm título localizado no Catálogo (por exemplo "Engenharia" genérica e Engenharia de Dados); eles ficam como "Não classificada" em Modalidade do Sistema, sem suposição de modalidade.

## Fontes (todas públicas)

| Dado | Fonte | Arquivo |
| --- | --- | --- |
| Cursos, vagas, ingressantes, matrículas, concluintes | Censo da Educação Superior (INEP), 2015 a 2024, via Base dos Dados (BigQuery) | `dados_publicos_brutos/censo_cursos_recorte_ba_2015_2024.csv` |
| Instituições e docentes (instituição inteira) | Censo da Educação Superior, tabela `ies` | `dados_publicos_brutos/censo_ies_recorte_2015_2024.csv` |
| CPC e IGC | INEP, edição 2023 | `dados_publicos_brutos/CPC_2023.xlsx`, `IGC_2023.xlsx` |
| Perfil de concluintes e ingressantes (sexo, idade, cor ou raça, reserva de vaga, FIES e Prouni) | Censo da Educação Superior, tabela `curso` | `dados_publicos_brutos/censo_perfil_alunos_recorte_ba_2015_2024.csv` |
| Vínculos formais em ocupações de engenharia, agronomia e geologia na Bahia, 2015 a 2025 | RAIS (Ministério do Trabalho e Emprego), via Base dos Dados | `dados_publicos_brutos/rais_ocupacoes_engenharia_ba_2015_2025.csv` |
| Admissões e desligamentos nas mesmas ocupações, 2020 a abril de 2026 | Novo Caged (Ministério do Trabalho e Emprego), via Base dos Dados | `dados_publicos_brutos/caged_ocupacoes_engenharia_ba_2020_2026.csv` |
| Territórios de identidade | Governo da Bahia, via DIEESE | `saida/painel/territorios_identidade_ba.csv` |

O INEP não publica docentes por curso. O Censo de 2025 foi divulgado em novembro de 2026 e ainda não foi incorporado: o BigQuery da Base dos Dados só tem dados até 2024, e a incorporação exige baixar os microdados do INEP.

A RAIS e o Caged contam só emprego formal e informam a ocupação (CBO 2002), não o curso: não incluem autônomos, pessoas jurídicas nem quem trabalha fora da Bahia. Ocupações usadas: famílias 2140 e 2142 a 2149 (engenharia), 2134 (geologia e geofísica) e 2221 (agronomia); arquitetos (2141) ficam de fora.

A aba "Relatório" do painel reúne os principais achados com a fonte de cada número e tem botão para salvar em PDF. Uma cópia do PDF está em `saida/relatorio/`.

## Como refazer

```
python scripts/montar_painel_ensino.py   # monta saida/painel/ensino_*.csv e confere os totais
python scripts/gerar_painel_ensino.py    # gera saida/painel_ensino_engenharia_ba.html
```

Copie o HTML gerado para `index.html` para atualizar a página. Precisa de `openpyxl`.

## O que não se atualiza sozinho

Não há atualização automática. Os arquivos de `dados_publicos_brutos/` foram extraídos do BigQuery da Base dos Dados com uma consulta de leitura (ver `scripts/montar_painel_ensino.py`) e precisam ser refeitos quando sair um novo Censo (em geral entre setembro e dezembro) e um novo CPC. Automatizar isso exige ler os microdados direto do INEP, sem chave de acesso: está previsto, ainda não feito.
