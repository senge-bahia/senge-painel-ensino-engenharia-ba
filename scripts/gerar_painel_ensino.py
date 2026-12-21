"""Gera o painel HTML (arquivo único) "Ensino de engenharia na Bahia" com os dados embutidos.

Uso: python scripts/gerar_painel_ensino.py   (rode antes scripts/montar_painel_ensino.py)
Lê: saida/painel/ensino_*.csv, saida/painel/malha_ba_municipios.geojson, territorios_identidade_ba.csv e scripts/dashboard_template_ensino.html
Grava: saida/painel_ensino_engenharia_ba.html
"""
import base64
import csv
import json
import math
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parent.parent
P = RAIZ / "saida" / "painel"


def ler(nome):
    with open(P / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def num(v):
    v = (v or "").strip()
    if v == "":
        return None
    try:
        x = float(v)
    except ValueError:
        return v
    if math.isnan(x):
        return None
    return int(x) if x == int(x) and abs(x) < 1e15 else round(x, 4)


def mapa():
    """Converte a malha municipal do IBGE em caminhos SVG compactos, em unidades de 0,004 grau."""
    g = json.loads((P / "malha_ba_municipios.geojson").read_text(encoding="utf-8"))
    U, K, lon0, lat0 = 0.004, math.cos(math.radians(13.5)), -46.7, -8.4
    paths, xs, ys = {}, [], []
    for f in g["features"]:
        geo = f["geometry"]
        polis = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]
        d = ""
        for poli in polis:
            for anel in poli:
                pts = []
                for lon, lat in anel:
                    q = (round((lon - lon0) * K / U), round((lat0 - lat) / U))
                    if not pts or q != pts[-1]:
                        pts.append(q)
                if len(pts) < 3:
                    continue
                xs += [q[0] for q in pts]
                ys += [q[1] for q in pts]
                d += "M%d %d" % pts[0] + "".join("l%d %d" % (b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])) + "z"
        paths[int(f["properties"]["codarea"])] = d
    pad = 6
    return {"vb": [min(xs) - pad, min(ys) - pad, max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad], "paths": paths}


def main():
    base = ler("ensino_base.csv")
    inst = ler("ensino_instituicoes.csv")
    terr = ler("territorios_identidade_ba.csv")
    mun = [[int(t["cod_ibge"]), t["municipio"], t["territorio_identidade"]] for t in terr]
    mun_ix = {m[0]: i for i, m in enumerate(mun)}

    ies_ids = sorted({b["id_ies"] for b in base})
    ies_ix = {i: n for n, i in enumerate(ies_ids)}
    ult = {}
    for r in inst:
        ult[r["id_ies"]] = r  # ordenado por ano: a última é a mais recente
    ies = []
    for i in ies_ids:
        r = ult[i]
        ies.append([i, r["instituicao"], r["sigla"], r["uf_sede"], r["municipio_sede"], r["territorio_sede"], r["categoria"], r["organizacao_academica"]])

    cur, cur_ix, rows = [], {}, []
    ordem = sorted(base, key=lambda b: int(b["ano"]))
    for b in ordem:
        k = (b["id_ies"], b["id_curso"])
        if k not in cur_ix:
            cur_ix[k] = len(cur)
            cur.append(None)
        cur[cur_ix[k]] = [ies_ix[b["id_ies"]], b["id_curso"], b["curso"], b["formacao"], b["grupo"], b["modalidade_sistema"],
                          b["codigo_titulo"], b["titulo_catalogo"], b["obs_titulo"], b["grau"], b["rede"], b["categoria"]]
    for b in base:
        rows.append([int(b["ano"]), cur_ix[(b["id_ies"], b["id_curso"])], mun_ix.get(int(b["cod_ibge"]), -1), {"Presencial": 0, "EaD": 1, "Semipresencial": 2}[b["modalidade"]],
                     num(b["vagas"]), num(b["inscritos"]), num(b["ingressantes"]), num(b["matriculas"]), num(b["concluintes"]),
                     num(b["ingressantes_fem"]), num(b["matriculas_fem"]), num(b["concluintes_fem"]), num(b["concluintes_preta"]), num(b["concluintes_parda"]),
                     num(b["ingressantes_reserva_vaga"]), num(b["ingressantes_fies"]), num(b["ingressantes_prouni"])])
    doc = [[int(r["ano"]), ies_ix[r["id_ies"]], num(r["docentes_em_exercicio_instituicao"]), num(r["docentes_mestrado"]), num(r["docentes_doutorado"]),
            num(r["docentes_tempo_integral"]), num(r["docentes_horistas"]), num(r["cursos_ativos_no_recorte"])] for r in inst if r["id_ies"] in ies_ix]
    faixa = lambda v: int(v) if str(v).isdigit() else None
    qual = [[r["id_ies"], r["id_curso"], num(r["ano_avaliacao"]), r["area_avaliacao"], r["municipio"], num(r["concluintes_inscritos"]), num(r["concluintes_participantes"]),
             num(r["conceito_enade_continuo"]), num(r["idd_nota_padronizada"]), num(r["prop_mestres_ou_mais"]), num(r["prop_doutores"]),
             num(r["prop_regime_integral_parcial"]), num(r["cpc_continuo"]), faixa(r["cpc_faixa"])] for r in ler("ensino_qualidade.csv")]
    igc = [[r["id_ies"], num(r["ano_avaliacao"]), num(r["cursos_com_cpc_no_trienio"]), num(r["igc_continuo"]), faixa(r["igc_faixa"])] for r in ler("ensino_igc.csv")]
    nome_ok = lambda t: t.title().replace(" De ", " de ").replace(" E ", " e ").replace(" Em ", " em ")
    ac = ler("ensino_a_confirmar.csv")
    aconf = [nome_ok(r["curso no Censo"]) for r in ac if r["situação"].startswith("sem título")]
    semtit = [nome_ok(r["curso no Censo"]) for r in ac if r["situação"].startswith("incluído")]
    anos = sorted({int(b["ano"]) for b in base})
    pf = ler("ensino_perfil.csv")
    pf_cols = [k for k in pf[0] if k not in ("ano", "formacao", "modalidade_sistema", "rede", "modalidade")]
    perfil = {"cols": pf_cols, "rows": [[int(r["ano"]), r["formacao"], r["modalidade_sistema"], r["rede"], r["modalidade"]] + [num(r[k]) or 0 for k in pf_cols] for r in pf]}
    rais = [[int(r["ano"]), r["grupo"], r["sexo"], r["faixa_idade"], r["raca_cor"], r["setor"], num(r["vinculos"]), num(r["soma_remuneracao_media_reais"]), num(r["soma_remuneracao_salarios_minimos"])] for r in ler("ensino_mercado_rais.csv")]
    caged = [[int(r["ano"]), r["grupo"], r["sexo"], num(r["admissoes"]), num(r["desligamentos"]), num(r["saldo"]), num(r["mediana_salario_admissao"]), num(r["ultimo_mes_com_dados"])] for r in ler("ensino_mercado_caged.csv")]

    ipca = None
    if (P / "ensino_ipca.csv").exists():
        serie = {r["mes"]: float(r["indice_ipca_dez1993_100"]) for r in ler("ensino_ipca.csv")}
        ult = max(serie)
        media = {}
        for a in sorted({m[:4] for m in serie}):
            v = [x for m, x in serie.items() if m[:4] == a]
            if len(v) == 12:
                media[int(a)] = round(sum(v) / 12, 4)
        ipca = {"mes_base": ult, "indice_base": serie[ult], "media": media}

    dados = {"mun": mun, "ies": ies, "cur": cur, "rows": rows, "doc": doc, "qual": qual, "igc": igc, "aconf": aconf, "semtit": semtit, "perfil": perfil, "rais": rais, "caged": caged, "ipca": ipca, "mapa": mapa(),
             "meta": {"gerado_em": date.today().isoformat(), "anos": anos}}
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    modelo = (RAIZ / "scripts" / "dashboard_template_ensino.html").read_text(encoding="utf-8")
    if "/*DADOS*/null" not in modelo:
        raise SystemExit("placeholder /*DADOS*/ nao encontrado no modelo")
    html = modelo.replace("/*DADOS*/null", texto)

    def b64(nome, mime):
        return "data:" + mime + ";base64," + base64.b64encode((Path(__file__).parent / "assets" / nome).read_bytes()).decode()

    html = html.replace("/*LOGO_BRANCA*/", b64("logo_branca_420.png", "image/png")).replace("/*LOGO_AZUL*/", b64("logo_azul_420.png", "image/png")).replace("/*FAVICON*/", b64("favicon_senge.webp", "image/webp"))
    saida = RAIZ / "saida" / "painel_ensino_engenharia_ba.html"
    saida.write_text(html, encoding="utf-8")
    print(f"OK: {saida.name} {len(html)/1024:.0f} KB (dados {len(texto)/1024:.0f} KB; {len(rows)} linhas, {len(cur)} cursos, {len(ies)} instituições)")


if __name__ == "__main__":
    main()
