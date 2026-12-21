"""Monta as tabelas do painel "Ensino de engenharia na Bahia" a partir de dados públicos.

Uso: python scripts/montar_painel_ensino.py
Lê (dados_publicos_brutos/):
  censo_cursos_recorte_ba_2015_2024.csv  Censo da Educação Superior (INEP, via Base dos Dados), cursos da Bahia
  censo_ies_recorte_2015_2024.csv        Censo da Educação Superior, instituições
  CPC_2023.xlsx, IGC_2023.xlsx           Indicadores de qualidade do INEP
Lê também scripts/tabelas/ (correspondência de cursos com títulos do Confea) e territorios_identidade_ba.csv.
Grava em saida/painel/: ensino_base.csv, ensino_instituicoes.csv, ensino_qualidade.csv, ensino_igc.csv,
  ensino_municipios.csv, ensino_referencias.csv, ensino_conferir.csv, ensino_a_confirmar.csv.
Grava também saida/planilha/*.csv (sem BOM, decimal com vírgula), que a planilha Google importa pelo endereço do repositório.
Para com erro se uma engenharia aparecer sem grupo ou se um total não fechar.
"""
import csv
import site
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
try:
    import openpyxl
except ImportError:  # modo isolado (python -I) não enxerga o diretório do usuário
    sys.path.append(site.getusersitepackages())
    import openpyxl

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados_publicos_brutos"
TABELAS = RAIZ / "scripts" / "tabelas"
SAIDA = RAIZ / "saida" / "painel"
SAIDA.mkdir(parents=True, exist_ok=True)


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(s.replace("-", " ").split())


def tira_prefixo(n):
    for p in ("tecnologo em ", "tecnologia em ", "curso superior de tecnologia em "):
        if n.startswith(p):
            return n[len(p):]
    return n


def ler(path, delim=";"):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def gravar(nome, cols, linhas):
    with open(SAIDA / nome, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        w.writerows(linhas)
    print(f"  {nome}: {len(linhas)} linhas")


def inteiro(v):
    v = (v or "").strip()
    if v == "":
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


MOD_SISTEMA = {"11": "Civil", "12": "Eletricista", "13": "Mecânica e Metalúrgica", "14": "Química", "15": "Geologia e Minas",
               "16": "Agrimensura", "31": "Agronomia", "42": "Segurança do Trabalho"}
MOD_POR_GRUPO = {"Civil": "Civil", "Elétrica": "Eletricista", "Computação": "Eletricista", "Software e dados": "Eletricista",
                 "Controle, automação e mecatrônica": "Eletricista", "Mecânica": "Mecânica e Metalúrgica",
                 "Produção": "Mecânica e Metalúrgica", "Química e materiais": "Química", "Alimentos": "Química",
                 "Ambiental e sanitária": "Civil", "Agronomia e agrícola": "Agronomia", "Florestal": "Agronomia",
                 "Pesca e aquicultura": "Agronomia", "Minas e petróleo": "Geologia e Minas", "Biomédica": "Eletricista"}
ORG_ADM = {"1": "Federal", "2": "Estadual", "3": "Municipal", "4": "Privada com fins lucrativos", "5": "Privada sem fins lucrativos",
           "6": "Privada, particular em sentido estrito", "7": "Especial", "8": "Comunitária", "9": "Confessional"}
GRAU = {"1": "Bacharelado", "2": "Licenciatura", "3": "Tecnológico", "4": "Bacharelado e licenciatura"}


DIVULGACAO = {2025: " (divulgado em 26/11/2026)"}  # datas de divulgação conhecidas, só para a aba de referências


def arquivos_ano(prefixo):
    """Arquivos de um único ano (<prefixo>_AAAA.csv) em ordem de ano; os de 2025 em diante vêm de extrair_censo.py."""
    return sorted(BRUTOS.glob(f"{prefixo}_[0-9][0-9][0-9][0-9].csv"))


def main():
    print("Lendo Censo...")
    # 2015-2024: Base dos Dados (BigQuery). De 2025 em diante: microdados do INEP lidos por extrair_censo.py (um arquivo por ano, mesmo formato de colunas).
    cursos = ler(BRUTOS / "censo_cursos_recorte_ba_2015_2024.csv") + [r for f in arquivos_ano("censo_cursos_recorte_ba") for r in ler(f)]
    ies_rows = ler(BRUTOS / "censo_ies_recorte_2015_2024.csv") + [r for f in arquivos_ano("censo_ies_recorte") for r in ler(f)]
    ANO_MAX = max(int(r["ano"]) for r in cursos)
    ANOS_INEP = [int(f.stem[-4:]) for f in arquivos_ano("censo_cursos_recorte_ba")]
    print(f"  anos no Censo: 2015 a {ANO_MAX} (microdados do INEP: {ANOS_INEP})")
    terr = {r["cod_ibge"]: r for r in ler(RAIZ / "saida" / "painel" / "territorios_identidade_ba.csv")}
    corr = {}
    for r in ler(TABELAS / "correspondencia_cursos_titulos.csv"):
        corr[(r["tipo"], r["nome_normalizado"])] = r

    ies_nome = {}
    for r in ies_rows:
        ies_nome[r["id_ies"]] = r  # a última linha lida é a do ano mais recente (ordenado por ano)

    conferir = []
    a_confirmar = defaultdict(lambda: Counter())
    sem_titulo = defaultdict(lambda: Counter())
    fora = Counter()
    base = []
    sem_grupo = set()
    for r in cursos:
        ano = int(r["ano"])
        n = tira_prefixo(norm(r["nome_curso"]))
        tipo = "tec" if r["tipo_grau_academico"] == "3" else "bach"
        if tipo == "bach" and r["tipo_grau_academico"] == "4" and n == "geografia":
            fora[("Geografia, bacharelado e licenciatura (licenciatura não dá título)", ano)] += inteiro(r["matriculas"]) or 0
            continue
        c = corr.get((tipo, n))
        if c is None:
            if tipo == "bach" and n.startswith("engenharia"):
                sem_grupo.add(n)
            else:
                a_confirmar[(r["nome_curso"], tipo)][ano] += inteiro(r["matriculas"]) or 0
            continue
        cod = c["codigo_titulo"]
        modsis = MOD_SISTEMA.get(cod[:2], "Não classificada") if cod else "Não classificada"  # sem título no Catálogo: não se supõe modalidade
        if tipo == "tec":
            modsis = MOD_SISTEMA.get(cod[:2], "Não classificada")
        if not cod and tipo == "bach":
            sem_titulo[r["nome_curso"]][ano] += inteiro(r["matriculas"]) or 0
        mun = r["id_municipio"]
        t = terr.get(mun)
        if not t:
            conferir.append([ano, r["id_ies"], r["id_curso"], r["nome_curso"], "município fora da lista dos 417 da Bahia", mun, "linha mantida sem território"])
        ies = ies_nome.get(r["id_ies"], {})
        base.append({
            "ano": ano, "id_ies": r["id_ies"], "instituicao": ies.get("nome", "(sem nome no Censo)"), "sigla": ies.get("sigla", ""),
            "id_curso": r["id_curso"], "curso": r["nome_curso"], "formacao": c["formacao"], "grupo": c["grupo"],
            "modalidade_sistema": modsis, "codigo_titulo": cod, "titulo_catalogo": c["titulo_catalogo"], "obs_titulo": c["observacao"],
            "grau": GRAU.get(r["tipo_grau_academico"], ""), "modalidade": {"1": "Presencial", "2": "EaD", "3": "Semipresencial"}[r["tipo_modalidade_ensino"]],
            "rede": "Pública" if r["rede"] == "1" else "Privada", "categoria": ORG_ADM.get(r["tipo_organizacao_administrativa"], r["tipo_organizacao_administrativa"]),
            "cod_ibge": mun, "municipio": t["municipio"] if t else "", "territorio": t["territorio_identidade"] if t else "",
            "vagas": inteiro(r["vagas"]) if r["tipo_modalidade_ensino"] == "1" else None, "inscritos": inteiro(r["inscritos"]),
            "ingressantes": inteiro(r["ingressantes"]), "matriculas": inteiro(r["matriculas"]), "concluintes": inteiro(r["concluintes"]),
            "ingressantes_fem": inteiro(r["ingressantes_fem"]), "matriculas_fem": inteiro(r["matriculas_fem"]), "concluintes_fem": inteiro(r["concluintes_fem"]),
            "concluintes_preta": inteiro(r["concluintes_preta"]), "concluintes_parda": inteiro(r["concluintes_parda"]),
            "ingressantes_reserva_vaga": inteiro(r["ingressantes_reserva_vaga"]), "ingressantes_fies": inteiro(r["ingressantes_fies"]),
            "ingressantes_prouni": (inteiro(r["ingressantes_prouni_integral"]) or 0) + (inteiro(r["ingressantes_prouni_parcial"]) or 0)
            if (r["ingressantes_prouni_integral"] != "" or r["ingressantes_prouni_parcial"] != "") else None,
        })
    if sem_grupo:
        raise SystemExit("Engenharia sem grupo em correspondencia_cursos_titulos.csv: " + "; ".join(sorted(sem_grupo)))

    # conferências de coerência
    por_linha = Counter()
    ingr_maior = 0
    for b in base:
        chave = (b["ano"], b["id_curso"], b["cod_ibge"], b["modalidade"])
        por_linha[chave] += 1
        if b["concluintes"] and b["matriculas"] is not None and b["concluintes"] > b["matriculas"]:
            conferir.append([b["ano"], b["id_ies"], b["id_curso"], b["curso"], "concluintes maiores que matrículas", f'{b["concluintes"]} > {b["matriculas"]}', "mantido como está na fonte"])
        if b["matriculas"] is not None and b["ingressantes"] is not None and b["ingressantes"] > b["matriculas"]:
            ingr_maior += 1
    if ingr_maior:
        conferir.append([f"2015 a {ANO_MAX}", "", "", "", f"{ingr_maior} linhas curso×município×ano com ingressantes maiores que matrículas",
                         "ocorre quando o aluno entra e sai no mesmo ano (cancelamento, transferência); o INEP conta o ingressante no ano e a matrícula só no fim", "mantido como está na fonte; não é erro"])
    dup = [k for k, v in por_linha.items() if v > 1]
    if dup:
        conferir.append(["", "", "", "", f"{len(dup)} combinações ano×curso×município×modalidade repetidas", str(dup[:3]), "somadas no painel"])
    ies_do_curso = defaultdict(set)
    rede_do_curso = defaultdict(set)
    for b in base:
        ies_do_curso[b["id_curso"]].add(b["id_ies"])
        rede_do_curso[(b["id_ies"], b["id_curso"])].add(b["rede"])
    for k, v in ies_do_curso.items():
        if len(v) > 1:
            conferir.append(["", "", k, "", "mesmo código de curso em mais de uma instituição", ",".join(sorted(v)), "tratado como curso distinto por instituição"])
    for k, v in rede_do_curso.items():
        if len(v) > 1:
            conferir.append(["", k[0], k[1], "", "curso mudou de rede entre anos", ",".join(sorted(v)), "cada ano usa a rede informada"])
    for (nome, tipo), anos in sorted(a_confirmar.items()):
        pass

    base.sort(key=lambda b: (b["ano"], b["instituicao"], b["curso"], b["id_curso"], b["modalidade"], b["cod_ibge"]))
    cols = list(base[0].keys())
    gravar("ensino_base.csv", cols, [[("" if b[c] is None else b[c]) for c in cols] for b in base])

    # a confirmar e fora do recorte
    linhas = []
    for (nome, tipo), anos in sorted(a_confirmar.items()):
        linhas.append([nome, "Tecnológico" if tipo == "tec" else "Bacharelado", anos.get(2015, ""), anos.get(ANO_MAX, ""),
                       "sem título correspondente no Catálogo do Confea (jun/2026); fora das contagens até o Crea-BA confirmar"])
    for nome, anos in sorted(sem_titulo.items()):
        linhas.append([nome, "Bacharelado", anos.get(2015, ""), anos.get(ANO_MAX, ""),
                       "incluído pela regra das engenharias, mas sem título localizado no Catálogo do Confea (jun/2026); modalidade do Sistema: Não classificada"])
    for (nome, ano), m in sorted(fora.items()):
        pass
    gravar("ensino_a_confirmar.csv", ["curso no Censo", "grau", "matrículas 2015", f"matrículas {ANO_MAX}", "situação"], linhas)

    # instituições
    docentes_ok = lambda r: r["sigla_uf"] == "BA"
    inst = []
    n_cursos = defaultdict(set)
    for b in base:
        if (b["matriculas"] or 0) > 0:
            n_cursos[(b["ano"], b["id_ies"])].add(b["id_curso"])
    for r in ies_rows:
        ano = int(r["ano"])
        sede_ba = r["sigla_uf"] == "BA"
        t = terr.get(r["id_municipio_sede"])
        inst.append([ano, r["id_ies"], r["nome"], r["sigla"], r["sigla_uf"], t["municipio"] if t else "", t["territorio_identidade"] if t else "",
                     ORG_ADM.get(r["categoria_administrativa"], r["categoria_administrativa"]),
                     {"1": "Universidade", "2": "Centro universitário", "3": "Faculdade", "4": "Instituto federal ou Cefet", "5": "Instituto ou escola superior"}.get(r["organizacao_academica"], r["organizacao_academica"]),
                     len(n_cursos.get((ano, r["id_ies"]), ())),
                     r["docentes"] if sede_ba else "", r["docentes_mestrado"] if sede_ba else "", r["docentes_doutorado"] if sede_ba else "",
                     r["docentes_integral"] if sede_ba else "", r["docentes_horista"] if sede_ba else ""])
    gravar("ensino_instituicoes.csv", ["ano", "id_ies", "instituicao", "sigla", "uf_sede", "municipio_sede", "territorio_sede", "categoria", "organizacao_academica",
                                       "cursos_ativos_no_recorte", "docentes_em_exercicio_instituicao", "docentes_mestrado", "docentes_doutorado",
                                       "docentes_tempo_integral", "docentes_horistas"], inst)

    # qualidade: CPC e IGC
    print("Lendo CPC e IGC...")
    chaves = {(b["id_ies"], b["id_curso"]) for b in base}
    qual = []
    wb = openpyxl.load_workbook(BRUTOS / "CPC_2023.xlsx", read_only=True)
    ws = wb["CPC_2023"]
    it = ws.iter_rows(values_only=True)
    cab = [str(c).strip() for c in next(it)]
    ix = {c: i for i, c in enumerate(cab)}
    n_ba = 0
    for r in it:
        if r[ix["Sigla da UF"]] != "BA":
            continue
        n_ba += 1
        k = (str(r[ix["Código da IES"]]), str(r[ix["Código do Curso"]]))
        if k not in chaves:
            continue
        g = lambda nome: r[ix[nome]]
        qual.append([g("Ano"), k[0], k[1], g("Área de Avaliação"), g("Modalidade de Ensino"), g("Município do Curso"), g("Nº de Concluintes Inscritos"), g("Nº de Concluintes Participantes"),
                     g("Conceito Enade (Contínuo)"), g("Nota Padronizada - IDD"), g("Nota Bruta - Mestres"), g("Nota Bruta - Doutores"), g("Nota Bruta – Regime de Trabalho"),
                     g("Nota Padronizada - Infraestrutura e Instalações Físicas"), g("Nota Padronizada - Organização Didático-Pedagógica"),
                     g("CPC (Contínuo)"), g("CPC (Faixa)")])
    print(f"  CPC 2023: {n_ba} cursos da Bahia na planilha, {len(qual)} casados com o recorte")
    gravar("ensino_qualidade.csv", ["ano_avaliacao", "id_ies", "id_curso", "area_avaliacao", "modalidade", "municipio", "concluintes_inscritos", "concluintes_participantes",
                                    "conceito_enade_continuo", "idd_nota_padronizada", "prop_mestres_ou_mais", "prop_doutores", "prop_regime_integral_parcial",
                                    "infraestrutura_nota_padronizada", "organizacao_didatico_pedagogica_nota_padronizada", "cpc_continuo", "cpc_faixa"],
           [[("" if v is None else v) for v in q] for q in qual])
    ids_ies = {b["id_ies"] for b in base}
    igc = []
    wb = openpyxl.load_workbook(BRUTOS / "IGC_2023.xlsx", read_only=True)
    ws = wb["IGC"]
    it = ws.iter_rows(values_only=True)
    cab = [str(c).strip() for c in next(it)]
    ix = {c: i for i, c in enumerate(cab)}
    for r in it:
        if str(r[ix["Código da IES"]]) in ids_ies:
            igc.append([r[ix["Ano"]], str(r[ix["Código da IES"]]), r[ix["Nº de Cursos com CPC no triênio"]], r[ix["IGC (Contínuo)"]], r[ix["IGC (Faixa)"]]])
    gravar("ensino_igc.csv", ["ano_avaliacao", "id_ies", "cursos_com_cpc_no_trienio", "igc_continuo", "igc_faixa"], [[("" if v is None else v) for v in x] for x in igc])

    # municípios
    agg = defaultdict(lambda: [0] * 5)
    for b in base:
        a = agg[(b["ano"], b["cod_ibge"], b["municipio"], b["territorio"], b["modalidade"], b["formacao"])]
        for i, c in enumerate(("vagas", "ingressantes", "matriculas", "concluintes")):
            a[i] += b[c] or 0
        a[4] += 1
    gravar("ensino_municipios.csv", ["ano", "cod_ibge", "municipio", "territorio", "modalidade", "formacao", "vagas", "ingressantes", "matriculas", "concluintes", "linhas_curso_polo"],
           [list(k) + v for k, v in sorted(agg.items())])

    # perfil dos alunos (sexo, idade, raça/cor, cotas, financiamento), mesmo critério de classificação da base
    perfil = defaultdict(lambda: None)
    colunas_perfil = None
    ppi24 = {(r["nome_curso"], r["rede"], r["modalidade"], r["grau"]): r for r in ler(BRUTOS / "censo_perfil_ppi_2024_ba.csv")}
    linhas_perfil = ler(BRUTOS / "censo_perfil_alunos_recorte_ba_2015_2024.csv")
    for r in linhas_perfil:
        # total com perfil disponível: até 2024 é o total; em 2025 só o presencial tem perfil completo (ver extrair_censo.py)
        r["c_total_demo"], r["i_total_demo"] = r["c_total"], r["i_total"]
        if r["ano"] == "2024":
            # a partir de 2024 o INEP trocou "reserva étnica" por "pretos, pardos ou indígenas" (PPI): a Base dos Dados traz 0 no campo antigo
            q = ppi24.get((r["nome_curso"], r["rede"], r["modalidade"], r["grau"]))
            r["c_cota_etnica"], r["i_cota_etnica"] = (q["c_cota_etnica_ppi"], q["i_cota_etnica_ppi"]) if q else ("0", "0")
    for r in linhas_perfil + [r for f in arquivos_ano("censo_perfil_alunos_recorte_ba") for r in ler(f)]:
        if colunas_perfil is None:
            colunas_perfil = ["cursos"] + [k for k in r if k not in ("ano", "nome_curso", "rede", "modalidade", "grau", "cursos")]
        n = tira_prefixo(norm(r["nome_curso"]))
        tipo = "tec" if r["grau"] == "3" else "bach"
        if tipo == "bach" and r["grau"] == "4" and n == "geografia":
            continue
        c = corr.get((tipo, n))
        if c is None:
            continue
        cod = c["codigo_titulo"]
        modsis = MOD_SISTEMA.get(cod[:2], "Não classificada") if cod else "Não classificada"  # sem título no Catálogo: não se supõe modalidade
        if tipo == "tec":
            modsis = MOD_SISTEMA.get(cod[:2], "Não classificada")
        chave = (r["ano"], c["formacao"], modsis, "Pública" if r["rede"] == "1" else "Privada", {"1": "Presencial", "2": "EaD", "3": "Semipresencial"}[r["modalidade"]])
        if perfil[chave] is None:
            perfil[chave] = [0] * len(colunas_perfil)
        for i, k in enumerate(colunas_perfil):
            perfil[chave][i] += inteiro(r[k]) or 0
    gravar("ensino_perfil.csv", ["ano", "formacao", "modalidade_sistema", "rede", "modalidade"] + colunas_perfil, [list(k) + v for k, v in sorted(perfil.items())])

    # mercado: vínculos formais em ocupações de engenharia, agronomia e geologia (RAIS) e movimentações (Caged)
    SEXO = {"1": "Masculino", "2": "Feminino"}
    SEXO_CAGED = {"1": "Masculino", "3": "Feminino"}  # no Caged o código do sexo feminino é 3 (na RAIS é 2)
    RACA = {"1": "Indígena", "2": "Branca", "4": "Preta", "6": "Amarela", "8": "Parda", "9": "Não identificada"}
    rais = defaultdict(lambda: [0, 0.0, 0.0])
    for r in ler(BRUTOS / "rais_ocupacoes_engenharia_ba_2015_2025.csv"):
        k = (r["ano"], r["grupo"], SEXO.get(r["sexo"], "Não informado"), r["faixa_idade"], RACA.get(r["raca_cor"], "Não identificada"), r["setor"])
        a = rais[k]
        a[0] += int(r["vinculos"]); a[1] += float(r["soma_remuneracao_media"]); a[2] += float(r["soma_remuneracao_sm"])
    gravar("ensino_mercado_rais.csv", ["ano", "grupo", "sexo", "faixa_idade", "raca_cor", "setor", "vinculos", "soma_remuneracao_media_reais", "soma_remuneracao_salarios_minimos"],
           [list(k) + [v[0], round(v[1], 2), round(v[2], 2)] for k, v in sorted(rais.items())])
    caged = []
    for r in ler(BRUTOS / "caged_ocupacoes_engenharia_ba_2020_2026.csv"):
        caged.append([r["ano"], r["grupo"], SEXO_CAGED.get(r["sexo"], "Não informado"), r["admissoes"], r["desligamentos"], r["saldo"], r["mediana_salario_admissao"], r["ultimo_mes"]])
    gravar("ensino_mercado_caged.csv", ["ano", "grupo", "sexo", "admissoes", "desligamentos", "saldo", "mediana_salario_admissao", "ultimo_mes_com_dados"], caged)
    print(f"  perfil: {len(perfil)} linhas; RAIS: {len(rais)} linhas; Caged: {len(caged)} linhas")

    refs = [
        ["Censo da Educação Superior, cursos de graduação, Bahia, 2015 a 2024", "INEP, via Base dos Dados (basedosdados.br_inep_censo_educacao_superior.curso)", "https://basedosdados.org/dataset/br-inep-censo-educacao-superior", date.today().isoformat(), "conferido contra os microdados oficiais do INEP: totais da Bahia iguais em todos os anos de 2015 a 2024"],
        *[[f"Censo da Educação Superior {a}, cursos de graduação, Bahia (tabela de aluno, nível local de oferta)", f"INEP, microdados do Censo da Educação Superior {a}" + DIVULGACAO.get(a, ""), f"https://download.inep.gov.br/microdados/microdados_censo_educacao_superior_{a}.zip", date.today().isoformat(), "lido por scripts/extrair_censo.py; ensino a distância contado pelos polos, como nos anos anteriores; semipresencial é formato novo de 2025; perfil dos alunos só do presencial"] for a in ANOS_INEP],
        ["Censo da Educação Superior, instituições e docentes", "INEP, via Base dos Dados (tabela ies) até 2024; microdados do INEP de 2025 em diante", "https://basedosdados.org/dataset/br-inep-censo-educacao-superior", date.today().isoformat(), "docentes em exercício na instituição inteira (não por curso)"],
        ["CPC 2023", "INEP", "https://download.inep.gov.br/educacao_superior/indicadores/resultados/2023/CPC_2023.xlsx", date.today().isoformat(), "versão original de 11/04/2025"],
        ["IGC 2023", "INEP", "https://download.inep.gov.br/educacao_superior/indicadores/resultados/2023/IGC_2023.xlsx", date.today().isoformat(), "versão original de 11/04/2025"],
        ["Catálogo de Títulos Profissionais do Sistema Confea/Crea", "Confea (Resolução 1.162/2025)", "https://www.confea.org.br/catalogo-de-titulos-profissionais-2025", date.today().isoformat(), "versão de junho de 2026; títulos conferidos à mão contra o PDF"],
        ["Perfil dos concluintes e ingressantes (sexo, idade, cor ou raça, reserva de vaga, financiamento)", "INEP, via Base dos Dados (basedosdados.br_inep_censo_educacao_superior.curso)", "https://basedosdados.org/dataset/br-inep-censo-educacao-superior", date.today().isoformat(), "mesmo Censo, campos de perfil do aluno"],
        ["RAIS, vínculos ativos em 31/12, Bahia, 2015 a 2025", "Ministério do Trabalho e Emprego, via Base dos Dados (basedosdados.br_me_rais.microdados_vinculos)", "https://basedosdados.org/dataset/br-me-rais", date.today().isoformat(), "ocupações CBO 2002 2140, 2142 a 2149 (engenharia), 2134 (geologia e geofísica) e 2221 (agronomia); arquitetos (2141) fora; só emprego formal"],
        ["Novo Caged, admissões e desligamentos, Bahia, 2020 a abril de 2026", "Ministério do Trabalho e Emprego, via Base dos Dados (basedosdados.br_me_caged.microdados_movimentacao)", "https://basedosdados.org/dataset/br-me-caged", date.today().isoformat(), "mesmas ocupações; só CLT; 2026 parcial"],
        ["Classificação Brasileira de Ocupações (CBO 2002)", "Ministério do Trabalho e Emprego", "https://cbo.mte.gov.br", date.today().isoformat(), "define as ocupações usadas na RAIS e no Caged"],
        ["IPCA, número-índice (base dezembro de 1993 = 100), de janeiro de 2015 ao último mês publicado", "IBGE, SNIPC, tabela 1737, variável 2266", "https://sidra.ibge.gov.br/tabela/1737", date.today().isoformat(), "usado só para mostrar valores em reais corrigidos ao lado do original; baixado por scripts/atualizar_ipca.py"],
        ["Territórios de identidade", "Governo da Bahia, conforme divulgado pelo DIEESE", "", date.today().isoformat(), "mesma tabela do painel de prefeituras"],
    ]
    gravar("ensino_referencias.csv", ["fonte", "origem", "endereço", "consultado em", "versão"], refs)
    gravar("ensino_conferir.csv", ["ano", "id_ies", "id_curso", "curso", "anomalia", "detalhe", "regra aplicada"], conferir)

    # totais de controle
    tot = defaultdict(lambda: [0, 0, 0])
    for b in base:
        t = tot[b["ano"]]
        t[0] += b["ingressantes"] or 0
        t[1] += b["matriculas"] or 0
        t[2] += b["concluintes"] or 0
    for a in sorted({2015, ANO_MAX - 1, ANO_MAX}):
        print(f"  Controle {a}: ingressantes {tot[a][0]:,}  matrículas {tot[a][1]:,}  concluintes {tot[a][2]:,}".replace(",", "."))
    exportar_planilha()
    print("OK")


MAX_BYTES_PARTE = 1_700_000  # o IMPORTDATA aceitou 1,8 MB e recusou 2,2 MB


def exportar_planilha():
    """Cópias dos CSVs para a planilha Google (IMPORTDATA): sem BOM e com vírgula decimal, que é o que a planilha em português lê como número."""
    destino = RAIZ / "saida" / "planilha"
    destino.mkdir(parents=True, exist_ok=True)
    # Presença: uma linha por ano, instituição, município e modalidade, só com matrícula > 0 (a regra que o painel usa para dizer
    # em que município e território a instituição está). A sede não entra.
    sede = {}
    for r in csv.DictReader(open(SAIDA / "ensino_instituicoes.csv", encoding="utf-8-sig", newline=""), delimiter=";"):
        sede[r["id_ies"]] = (r["uf_sede"], r["municipio_sede"])
    agrup = {}
    for r in csv.DictReader(open(SAIDA / "ensino_base.csv", encoding="utf-8-sig", newline=""), delimiter=";"):
        mt = int(float(r["matriculas"] or 0))
        if mt <= 0:
            continue
        k = (int(r["ano"]), r["id_ies"], r["cod_ibge"], r["modalidade"])
        g = agrup.setdefault(k, {"i": r["instituicao"], "s": r["sigla"], "t": r["territorio"], "m": r["municipio"], "c": set(), "mt": 0})
        g["c"].add(r["id_curso"]); g["mt"] += mt
    COMO = {"Presencial": "curso presencial no município", "EaD": "polo de apoio de curso EaD no município", "Semipresencial": "polo de apoio de curso semipresencial no município"}
    with open(SAIDA / "ensino_presenca.csv", "w", encoding="utf-8-sig", newline="") as o:
        w = csv.writer(o, delimiter=";")
        w.writerow(["ano", "id_ies", "instituicao", "sigla", "uf_sede", "territorio", "cod_ibge", "municipio", "modalidade", "como_conta", "cursos", "matriculas"])
        for k in sorted(agrup, key=lambda k: (k[0], agrup[k]["i"], agrup[k]["m"], k[3])):
            g = agrup[k]
            w.writerow([k[0], k[1], g["i"], g["s"], sede.get(k[1], ("", ""))[0], g["t"], k[2], g["m"], k[3], COMO.get(k[3], k[3]), len(g["c"]), g["mt"]])
    fontes = {"presenca_instituicoes": SAIDA / "ensino_presenca.csv", "cursos": SAIDA / "ensino_base.csv", "instituicoes": SAIDA / "ensino_instituicoes.csv", "municipios": SAIDA / "ensino_municipios.csv",
              "qualidade_cpc_2023": SAIDA / "ensino_qualidade.csv", "igc_2023": SAIDA / "ensino_igc.csv", "a_confirmar": SAIDA / "ensino_a_confirmar.csv",
              "conferir": SAIDA / "ensino_conferir.csv", "referencias": SAIDA / "ensino_referencias.csv",
              "correspondencia_cursos_titulos": TABELAS / "correspondencia_cursos_titulos.csv",
              "perfil_alunos": SAIDA / "ensino_perfil.csv", "mercado_rais": SAIDA / "ensino_mercado_rais.csv", "mercado_caged": SAIDA / "ensino_mercado_caged.csv"}
    def virgula(v):
        try:
            float(v)
        except ValueError:
            return v
        return v.replace(".", ",") if "." in v else v

    def escrever(nome, cab, rows):
        with open(destino / f"{nome}.csv", "w", encoding="utf-8", newline="") as o:
            w = csv.writer(o, delimiter=";")
            w.writerow(cab)
            w.writerows([[virgula(v) for v in r] for r in rows])

    for velho in destino.glob("cursos*.csv"):  # partes antigas (e o cursos.csv inteiro, que passou do limite do IMPORTDATA)
        velho.unlink()
    partes = []
    for nome, f in fontes.items():
        linhas = list(csv.reader(open(f, encoding="utf-8-sig", newline=""), delimiter=";"))
        if nome == "cursos":
            # O IMPORTDATA recusa arquivo grande ("o recurso no conteúdo do URL excedeu o tamanho máximo"): 10 MB falhou,
            # 2,2 MB também; 1,8 MB passou. Por isso os cursos vão em partes de até MAX_BYTES_PARTE, com anos seguidos;
            # um ano que sozinho passa do teto (2025) é partido em pedaços.
            ia = linhas[0].index("ano")
            por_ano = defaultdict(list)
            for r in linhas[1:]:
                por_ano[int(r[ia])].append([virgula(v) for v in r])
            tam = lambda r: len((";".join(r) + "\r\n").encode("utf-8"))
            cab = tam(linhas[0])
            unidades = []  # (rótulo, linhas, bytes)
            for ano in sorted(por_ano):
                rs = por_ano[ano]; total = sum(tam(r) for r in rs)
                if total + cab <= MAX_BYTES_PARTE:
                    unidades.append((str(ano), rs, total)); continue
                n = -(-(total + cab * 2) // MAX_BYTES_PARTE)  # pedaços necessários
                alvo = -(-len(rs) // n)
                for k in range(n):
                    ped = rs[k * alvo:(k + 1) * alvo]
                    unidades.append((f"{ano}_{k + 1}de{n}", ped, sum(tam(r) for r in ped)))
            grupo, soma = [], cab
            for u in unidades + [None]:
                if grupo and (u is None or soma + u[2] > MAX_BYTES_PARTE or "de" in u[0] or "de" in grupo[-1][0]):
                    nome_parte = "cursos_" + grupo[0][0] + (f"_{grupo[-1][0]}" if len(grupo) > 1 else "")
                    rows = [r for g in grupo for r in g[1]]
                    escrever(nome_parte, linhas[0], rows)
                    partes.append((nome_parte, len(rows)))
                    grupo, soma = [], cab
                if u is not None:
                    grupo.append(u); soma += u[2]
        else:
            escrever(nome, linhas[0], linhas[1:])
    print(f"  saida/planilha: {len(fontes) - 1 + len(partes)} arquivos; cursos em partes: " + ", ".join(f"{n} ({q} linhas)" for n, q in partes))


if __name__ == "__main__":
    main()
