"""Resumo em Markdown dos totais do último Censo contra o ano anterior, com alertas de variação grande.
Uso: python -I -X utf8 scripts/resumo_censo.py   (lê saida/painel/ensino_base.csv)
Serve de corpo do aviso aberto pela verificação anual: quem revisa vê de uma vez o que mudou."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent / "saida" / "painel" / "ensino_base.csv"
LIMITE = 0.25  # variação anual acima disto vira alerta


def n(v):
    return int(float(v)) if v not in ("", None) else 0


def main():
    tot = defaultdict(lambda: defaultdict(int))
    inst, cur = defaultdict(set), defaultdict(set)
    for r in csv.DictReader(open(BASE, encoding="utf-8-sig"), delimiter=";"):
        a = int(r["ano"])
        for k in ("ingressantes", "matriculas", "concluintes"):
            tot[a][k] += n(r[k])
            tot[a][f"{k}_{r['modalidade']}"] += n(r[k])
        inst[a].add(r["id_ies"])
        cur[a].add(r["id_curso"])
    a1 = max(tot)
    a0 = a1 - 1
    print(f"| | {a0} | {a1} | variação |\n|---|---:|---:|---:|")
    alertas = []
    for k, nome in (("ingressantes", "Ingressantes"), ("matriculas", "Matrículas"), ("concluintes", "Formados"),
                    ("ingressantes_EaD", "Ingressantes EaD"), ("ingressantes_Presencial", "Ingressantes presenciais"), ("concluintes_Presencial", "Formados presenciais")):
        x0, x1 = tot[a0][k], tot[a1][k]
        v = (x1 - x0) / x0 if x0 else None
        print(f"| {nome} | {x0:,} | {x1:,} | {'' if v is None else f'{v:+.0%}'} |".replace(",", "."))
        if v is not None and abs(v) > LIMITE:
            alertas.append(f"{nome}: {v:+.0%} ({x0:,} para {x1:,})".replace(",", "."))
    for nome, d in (("Instituições", inst), ("Cursos (códigos)", cur)):
        x0, x1 = len(d[a0]), len(d[a1])
        print(f"| {nome} | {x0:,} | {x1:,} | {(x1 - x0) / x0:+.0%} |".replace(",", "."))
    print()
    if alertas:
        print("**Variações acima de 25%, para conferir antes de aceitar:**\n")
        for a in alertas:
            print(f"- {a}")
    else:
        print("Nenhuma variação acima de 25% nos totais.")


if __name__ == "__main__":
    main()
