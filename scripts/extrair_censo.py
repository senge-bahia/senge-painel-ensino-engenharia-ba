"""Extrai o recorte da Bahia do Censo da Educação Superior (de 2025 em diante) direto dos microdados do INEP (sem BigQuery, sem chave).

Uso:  python -I -X utf8 scripts/extrair_censo.py <ano> <microdados_censo_educacao_superior_<ano>.zip>
Fonte: https://download.inep.gov.br/microdados/microdados_censo_educacao_superior_<ano>.zip  (dados abertos do INEP; em 2024 o nome tinha "da")

Grava em dados_publicos_brutos/, no mesmo formato dos arquivos 2015-2024 que vieram da Base dos Dados:
  censo_cursos_recorte_ba_<ano>.csv        curso × município (local de oferta)
  censo_perfil_alunos_recorte_ba_<ano>.csv perfil dos alunos (sexo, idade, cor, reserva de vaga, financiamento)
  censo_ies_recorte_<ano>.csv              instituições e docentes em exercício

Se o INEP mudar o leiaute (coluna ou tabela que não existe mais), o script para com uma mensagem, em vez de gravar dados errados.

Por que a tabela de ALUNO, nível de agregação 3 (local de oferta), e não a de curso:
  a partir de 2025 a tabela de curso traz o ensino a distância só no local de registro do curso (na Bahia, 14 locais
  em 8 municípios). Os polos de apoio presencial, que o painel conta desde 2015, só aparecem na tabela de aluno, nível 3.
Limitação do INEP: no nível 3 os valores pequenos (3 ou menos) são suprimidos nos campos de perfil. Por isso o perfil
  (sexo, idade, cor, cotas) de 2025 vem do nível 2 (curso), que é completo, e só vale para o presencial, em que cada
  curso tem um único local. Para EaD e semipresencial o perfil de 2025 fica em branco; os totais (ingressantes,
  matrículas e concluintes) são completos nos dois casos.
"""
import csv
import io
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados_publicos_brutos"
ANO = None  # definido em main

# Colunas que o script usa em cada tabela dos microdados: se alguma sumir, o leiaute mudou e o script para.
COLUNAS = {
    "tabela_curso.csv": ["SG_UF_LO", "TP_NIVEL_ACADEMICO", "NO_CURSO", "TP_GRAU_ACADEMICO", "TP_MODALIDADE_ENSINO", "CO_CURSO", "CO_LOCAL_OFERTA", "QT_VAGA_TOTAL", "QT_INSCRITO_TOTAL"],
    "tabela_aluno.csv": ["SG_UF_LO", "TP_NIVEL_ACADEMICO", "NO_CURSO", "TP_GRAU_ACADEMICO", "TP_MODALIDADE_ENSINO", "TP_NIVEL_AGREGACAO", "CO_CURSO", "CO_LOCAL_OFERTA", "CO_IES",
                         "CO_MUNICIPIO_LO", "TP_REDE", "TP_CATEGORIA_ADMINISTRATIVA", "CO_CINE_ROTULO", "QT_ING", "QT_MAT", "QT_CONC", "QT_ING_FEM", "QT_MAT_FEM", "QT_CONC_FEM",
                         "QT_CONC_PRETA", "QT_CONC_PARDA", "QT_ING_RESERVA_VAGA", "QT_ING_FIES", "QT_ING_PROUNII", "QT_ING_PROUNIP", "QT_CONC_RVPPI", "QT_ING_RVPPI"],
    "tabela_ies.csv": ["CO_IES", "NO_IES", "SG_IES", "SG_UF_IES", "CO_MUNICIPIO_IES", "TP_CATEGORIA_ADMINISTRATIVA", "TP_ORGANIZACAO_ACADEMICA"],
    "tabela_docente.csv": ["CO_IES", "TP_NIVEL_AGREGACAO", "QT_DOC_EX_FEMI", "QT_DOC_EX_MASC", "QT_DOC_EX_MEST", "QT_DOC_EX_DOUT", "QT_DOC_EX_INT", "QT_DOC_EX_HOR"],
}

# Mesmo recorte do filtro usado na Base dos Dados (nomes de curso em minúsculas).
BACH_EXTRA = {"agronomia", "design de interiores", "geofisica", "geografia", "geologia", "urbanismo"}
TEC = {"administração rural", "agricultura", "agrimensura", "agroecologia", "agroindústria", "agronegócio", "agronomia", "agropecuária", "alimentos",
       "aqüicultura", "automação industrial", "biocombustíveis", "construção de edifícios", "construção naval", "controle de obras", "design de interiores",
       "eletrônica industrial", "energias renováveis", "fabricação mecânica", "geoprocessamento", "gestão ambiental", "gestão da produção",
       "gestão da produção industrial", "gestão da qualidade", "gestão de agronegócios", "gestão de cooperativas", "gestão de produção industrial",
       "gestão do agronegócio", "manutenção de aeronaves", "manutenção industrial", "mecatrônica automotiva", "mecatrônica industrial", "paisagismo",
       "paisagismo e jardinagem", "pecuária", "petróleo e gás", "polímeros", "processos ambientais", "processos cervejeiros", "processos metalúrgicos",
       "processos químicos", "produção cervejeira", "produção de cerveja", "produção de grãos", "redes de computadores", "refrigeração e climatização",
       "saneamento ambiental", "segurança do trabalho", "segurança no trabalho", "sistemas automotivos", "sistemas biomédicos", "sistemas elétricos",
       "soldagem", "tecnólogo em metalurgia", "transporte terrestre", "apicultura e meliponicultura", "produção de cacau e chocolate", "agrotecnologia",
       "agrocomputação", "inspeção de equipamentos e de soldagem", "automação residencial e predial", "gerenciamento de redes de computadores",
       "gestão de cidades inteligentes e sustentáveis", "sistemas construtivos sustentáveis", "segurança alimentar", "tecnologia em agrotecnologia"}


def no_recorte(r, ix):
    if r[ix["TP_NIVEL_ACADEMICO"]] != "1":
        return False
    nome = r[ix["NO_CURSO"]].lower()
    g = r[ix["TP_GRAU_ACADEMICO"]]
    return (g in ("1", "4") and (nome.startswith("engenharia") or nome in BACH_EXTRA)) or (g == "3" and nome in TEC)


MIL = re.compile(r"\d{1,3}(\.\d{3})+")
ponto_de_milhar = 0


def inteiro(v):
    """Contagens do Censo são inteiras. Em 2025 o INEP gravou alguns valores a partir de mil com ponto de milhar
    (ex.: "1.273" = 1273, nas tabelas de aluno e de docente); sem este tratamento viraria 1,273."""
    global ponto_de_milhar
    v = (v or "").strip()
    if MIL.fullmatch(v):
        ponto_de_milhar += 1
        v = v.replace(".", "")
    try:
        return int(float(v))
    except ValueError:
        return None  # "-" = suprimido pelo INEP, "." = não se aplica


def soma(*vs):
    return None if any(v is None for v in vs) else sum(vs)


def abrir(z, sufixo):
    ent = [i for i in z.infolist() if i.filename.endswith(sufixo)]
    if len(ent) != 1:
        raise SystemExit(f"arquivo {sufixo} não encontrado no ZIP")
    return io.TextIOWrapper(z.open(ent[0]), encoding="utf-8-sig", newline="")


def ler_tabela(z, sufixo):
    r = csv.reader(abrir(z, sufixo), delimiter=";")
    h = next(r)
    falta = [c for c in COLUNAS.get(sufixo, []) if c not in h]
    if falta:
        raise SystemExit(f"O leiaute de {sufixo} mudou: faltam as colunas {falta}. Ajuste scripts/extrair_censo.py antes de usar este Censo.")
    return h, {k: i for i, k in enumerate(h)}, r


def gravar(nome, cols, linhas):
    with open(BRUTOS / nome, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        w.writerows(linhas)
    print(f"  {nome}: {len(linhas)} linhas")


def main(ano, caminho):
    global ANO
    ANO = str(ano)
    z = zipfile.ZipFile(caminho)

    # 1) curso: vagas e inscritos do presencial, por (curso, local)
    print("Tabela de curso...")
    h, ix, r = ler_tabela(z, "tabela_curso.csv")
    vagas = {}
    for x in r:
        if x[ix["SG_UF_LO"]] == "BA" and no_recorte(x, ix) and x[ix["TP_MODALIDADE_ENSINO"]] == "1":
            vagas[(x[ix["CO_CURSO"]], x[ix["CO_LOCAL_OFERTA"]])] = (inteiro(x[ix["QT_VAGA_TOTAL"]]), inteiro(x[ix["QT_INSCRITO_TOTAL"]]))

    # 2) aluno: nível 3 (local de oferta) para os totais; nível 2 (curso) para o perfil do presencial
    print("Tabela de aluno (lê ~830 MB, leva cerca de um minuto)...")
    h, ix, r = ler_tabela(z, "tabela_aluno.csv")
    n3, n2 = [], {}
    for x in r:
        if x[ix["SG_UF_LO"]] != "BA" or not no_recorte(x, ix):
            continue
        if x[ix["TP_NIVEL_AGREGACAO"]] == "3":
            n3.append(x)
        elif x[ix["TP_NIVEL_AGREGACAO"]] == "2" and x[ix["TP_MODALIDADE_ENSINO"]] == "1":
            n2[x[ix["CO_CURSO"]]] = x
    print(f"  nível 3: {len(n3)} linhas; nível 2 presencial: {len(n2)} linhas")

    # perfil do presencial só vale se o nível 2 casar com o nível 3 do mesmo curso (um único local)
    demo = {}
    for x in n3:
        if x[ix["TP_MODALIDADE_ENSINO"]] != "1":
            continue
        y = n2.get(x[ix["CO_CURSO"]])
        if y is not None and all(inteiro(y[ix[k]]) == inteiro(x[ix[k]]) for k in ("QT_ING", "QT_MAT", "QT_CONC")):
            demo[(x[ix["CO_CURSO"]], x[ix["CO_LOCAL_OFERTA"]])] = y
    sem_perfil = [x for x in n3 if x[ix["TP_MODALIDADE_ENSINO"]] == "1" and (x[ix["CO_CURSO"]], x[ix["CO_LOCAL_OFERTA"]]) not in demo]
    print(f"  presencial com perfil completo: {len(demo)}; sem casamento nível 2 × 3: {len(sem_perfil)}")

    cursos = []
    for x in n3:
        k = (x[ix["CO_CURSO"]], x[ix["CO_LOCAL_OFERTA"]])
        mod = x[ix["TP_MODALIDADE_ENSINO"]]
        y = demo.get(k)  # perfil completo, só presencial
        v = (lambda c: inteiro(y[ix[c]])) if y is not None else (lambda c: None)
        vg, insc = vagas.get(k, (None, None)) if mod == "1" else (None, None)
        cursos.append([ANO, x[ix["CO_IES"]], x[ix["CO_CURSO"]], x[ix["CO_MUNICIPIO_LO"]], mod, x[ix["TP_REDE"]], x[ix["TP_CATEGORIA_ADMINISTRATIVA"]],
                       x[ix["TP_GRAU_ACADEMICO"]], x[ix["NO_CURSO"]], x[ix["CO_CINE_ROTULO"]], vg, insc,
                       inteiro(x[ix["QT_ING"]]), inteiro(x[ix["QT_MAT"]]), inteiro(x[ix["QT_CONC"]]),
                       v("QT_ING_FEM"), v("QT_MAT_FEM"), v("QT_CONC_FEM"), v("QT_CONC_PRETA"), v("QT_CONC_PARDA"),
                       v("QT_ING_RESERVA_VAGA"), v("QT_ING_FIES"), v("QT_ING_PROUNII"), v("QT_ING_PROUNIP")])
    cursos.sort(key=lambda c: (c[1], c[2], c[3]))
    gravar(f"censo_cursos_recorte_ba_{ANO}.csv",
           ["ano", "id_ies", "id_curso", "id_municipio", "tipo_modalidade_ensino", "rede", "tipo_organizacao_administrativa", "tipo_grau_academico", "nome_curso",
            "id_curso_cine", "vagas", "inscritos", "ingressantes", "matriculas", "concluintes", "ingressantes_fem", "matriculas_fem", "concluintes_fem",
            "concluintes_preta", "concluintes_parda", "ingressantes_reserva_vaga", "ingressantes_fies", "ingressantes_prouni_integral", "ingressantes_prouni_parcial"],
           [["" if v is None else v for v in c] for c in cursos])

    # 3) perfil agregado por (curso, rede, modalidade, grau)
    campos = [("total", "{p}"), ("fem", "{p}_FEM"), ("masc", "{p}_MASC"), ("0_17", "{p}_0_17"), ("18_24", "{p}_18_24"), ("25_29", "{p}_25_29"),
              ("30_34", "{p}_30_34"), ("35_39", "{p}_35_39"), ("40_49", "{p}_40_49"), ("50_59", "{p}_50_59"), ("60_mais", "{p}_60_MAIS"),
              ("branca", "{p}_BRANCA"), ("preta", "{p}_PRETA"), ("parda", "{p}_PARDA"), ("amarela", "{p}_AMARELA"), ("indigena", "{p}_INDIGENA"),
              ("cor_nd", "{p}_CORND"), ("deficiencia", "{p}_PCD"), ("cotas", "{p}_RESERVA_VAGA"),
              # a partir de 2024 o INEP trocou "reserva étnica" por "pretos, pardos ou indígenas" (PPI): mesma ideia, outro nome
              ("cota_etnica", "{p}_RVPPI"), ("cota_renda", "{p}_RVSOCIAL_RF"), ("cota_rede_publica", "{p}_RVREDEPUBLICA"),
              ("fies", "{p}_FIES"), ("prouni_integral", "{p}_PROUNII"), ("prouni_parcial", "{p}_PROUNIP"), ("apoio_social", "{p}_APOIO_SOCIAL")]
    pref = {"c": "QT_CONC", "i": "QT_ING"}
    falta = sorted({m.format(p=b) for _, m in campos for b in pref.values()} - set(ix))
    if falta:
        raise SystemExit(f"O leiaute de tabela_aluno.csv mudou: faltam as colunas {falta}. Ajuste scripts/extrair_censo.py antes de usar este Censo.")
    perfil = defaultdict(lambda: {"cursos": 0, **{f"{p}_{k}": 0 for p in pref for k, _ in campos}, "c_total_demo": 0, "i_total_demo": 0})
    for x in n3:
        mod = x[ix["TP_MODALIDADE_ENSINO"]]
        k = (x[ix["NO_CURSO"]], x[ix["TP_REDE"]], mod, x[ix["TP_GRAU_ACADEMICO"]])
        a = perfil[k]
        a["cursos"] += 1
        a["c_total"] += inteiro(x[ix["QT_CONC"]]) or 0
        a["i_total"] += inteiro(x[ix["QT_ING"]]) or 0
        y = demo.get((x[ix["CO_CURSO"]], x[ix["CO_LOCAL_OFERTA"]]))
        if y is None:
            continue
        a["c_total_demo"] += inteiro(x[ix["QT_CONC"]]) or 0
        a["i_total_demo"] += inteiro(x[ix["QT_ING"]]) or 0
        for p, base in pref.items():
            for nome, molde in campos[1:]:
                a[f"{p}_{nome}"] += inteiro(y[ix[molde.format(p=base)]]) or 0
    cols = ["ano", "nome_curso", "rede", "modalidade", "grau", "cursos"] + [f"c_{k}" for k, _ in campos] + [f"i_{k}" for k, _ in campos] + ["c_total_demo", "i_total_demo"]
    linhas = [[ANO, k[0], k[1], k[2], k[3], a["cursos"]] + [a[f"c_{n}"] for n, _ in campos] + [a[f"i_{n}"] for n, _ in campos] + [a["c_total_demo"], a["i_total_demo"]]
              for k, a in sorted(perfil.items())]
    gravar(f"censo_perfil_alunos_recorte_ba_{ANO}.csv", cols, linhas)

    # 4) instituições e docentes em exercício (tabela de docente, nível IES)
    print("Instituições e docentes...")
    ids = {c[1] for c in cursos}
    h, jx, r = ler_tabela(z, "tabela_ies.csv")
    ies = {x[jx["CO_IES"]]: x for x in r if x[jx["CO_IES"]] in ids}
    h, dx, r = ler_tabela(z, "tabela_docente.csv")
    doc = {x[dx["CO_IES"]]: x for x in r if x[dx["TP_NIVEL_AGREGACAO"]] == "1" and x[dx["CO_IES"]] in ids}
    saida = []
    for i in sorted(ids, key=int):
        x = ies[i]
        d = doc.get(i)
        g = (lambda c: inteiro(d[dx[c]])) if d else (lambda c: None)
        saida.append([ANO, i, x[jx["NO_IES"]], x[jx["SG_IES"]], x[jx["SG_UF_IES"]], x[jx["CO_MUNICIPIO_IES"]], x[jx["TP_CATEGORIA_ADMINISTRATIVA"]],
                      x[jx["TP_ORGANIZACAO_ACADEMICA"]], soma(g("QT_DOC_EX_FEMI"), g("QT_DOC_EX_MASC")), g("QT_DOC_EX_MEST"), g("QT_DOC_EX_DOUT"), g("QT_DOC_EX_INT"), g("QT_DOC_EX_HOR")])
    gravar(f"censo_ies_recorte_{ANO}.csv",
           ["ano", "id_ies", "nome", "sigla", "sigla_uf", "id_municipio_sede", "categoria_administrativa", "organizacao_academica", "docentes",
            "docentes_mestrado", "docentes_doutorado", "docentes_integral", "docentes_horista"], [["" if v is None else v for v in s] for s in saida])
    print(f"Valores com ponto de milhar corrigidos nas colunas usadas: {ponto_de_milhar}")
    print(f"Controle {ANO}:", {m: tuple(sum(c[i] or 0 for c in cursos if c[4] == m) for i in (12, 13, 14)) for m in sorted({c[4] for c in cursos})}, "(ingressantes, matrículas, concluintes)")


if __name__ == "__main__":
    if len(sys.argv) != 3 or not sys.argv[1].isdigit():
        raise SystemExit(__doc__)
    main(int(sys.argv[1]), sys.argv[2])
