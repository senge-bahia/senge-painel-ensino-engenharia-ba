# Ensino de engenharia na Bahia (Senge Bahia)

Painel com instituições, cursos, ingressantes, matriculados, formados e docentes dos cursos de graduação da Bahia cujos egressos recebem título profissional do Sistema Confea/Crea, de 2015 a 2024. Uma página única (`index.html`), publicada pelo GitHub Pages e incorporada no Google Sites.

Autoria: Adinailson Guimarães de Oliveira, diretor de comunicação do Senge Bahia (adinailson88@gmail.com).

## O que entra

Cursos de graduação (bacharelado e tecnológico) cujo título consta no Catálogo de Títulos Profissionais do Confea, versão de junho de 2026 (Resolução Confea 1.162/2025): engenharias, agronomia, geologia, geofísica, geografia (bacharelado), urbanismo, design de interiores e tecnólogos com título no Catálogo. Ficam fora licenciaturas, tecnólogos de informática sem título no Catálogo, Arquitetura e Urbanismo (CAU) e cursos técnicos de nível médio.

A ligação entre o nome do curso no Censo e o título do Catálogo está em `scripts/tabelas/correspondencia_cursos_titulos.csv`, feita à mão. Cursos tecnológicos sem título correspondente ficam fora das contagens e aparecem em `saida/painel/ensino_a_confirmar.csv`, para confirmação com o Crea-BA. O arquivo `titulos_confea_catalogo_jun2026_rascunho.csv` foi extraído do PDF e tem títulos truncados: serve de consulta, não de fonte.

## Fontes (todas públicas)

| Dado | Fonte | Arquivo |
| --- | --- | --- |
| Cursos, vagas, ingressantes, matrículas, concluintes | Censo da Educação Superior (INEP), 2015 a 2024, via Base dos Dados (BigQuery) | `dados_publicos_brutos/censo_cursos_recorte_ba_2015_2024.csv` |
| Instituições e docentes (instituição inteira) | Censo da Educação Superior, tabela `ies` | `dados_publicos_brutos/censo_ies_recorte_2015_2024.csv` |
| CPC e IGC | INEP, edição 2023 | `dados_publicos_brutos/CPC_2023.xlsx`, `IGC_2023.xlsx` |
| Territórios de identidade | Governo da Bahia, via DIEESE | `saida/painel/territorios_identidade_ba.csv` |

O INEP não publica docentes por curso. O Censo de 2025 ainda não foi divulgado.

## Como refazer

```
python scripts/montar_painel_ensino.py   # monta saida/painel/ensino_*.csv e confere os totais
python scripts/gerar_painel_ensino.py    # gera saida/painel_ensino_engenharia_ba.html
```

Copie o HTML gerado para `index.html` para atualizar a página. Precisa de `openpyxl`.

## O que não se atualiza sozinho

Não há atualização automática. Os arquivos de `dados_publicos_brutos/` foram extraídos do BigQuery da Base dos Dados com uma consulta de leitura (ver `scripts/montar_painel_ensino.py`) e precisam ser refeitos quando sair um novo Censo (em geral entre setembro e dezembro) e um novo CPC. Automatizar isso exige ler os microdados direto do INEP, sem chave de acesso: está previsto, ainda não feito.
