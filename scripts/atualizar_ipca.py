"""Baixa o IPCA (número-índice) do IBGE e grava saida/painel/ensino_ipca.csv.

Fonte: IBGE, Sistema Nacional de Índices de Preços ao Consumidor (SNIPC), IPCA,
tabela 1737, variável 2266 (número-índice, base dezembro de 1993 = 100).
API: https://servicodados.ibge.gov.br/api/v3/agregados/1737
Usado só para mostrar valores em reais corrigidos ao lado do valor nominal.
Rode de novo quando o painel ganhar um ano novo (python -I -X utf8 scripts/atualizar_ipca.py).
"""
import csv
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://servicodados.ibge.gov.br/api/v3/agregados/1737/periodos/{ini}-{fim}/variaveis/2266?localidades=N1%5Ball%5D"


def main():
    hoje = date.today()
    # o IBGE publica o IPCA do mês anterior; pedimos até o mês corrente e usamos o que existir
    url = URL.format(ini="201501", fim=f"{hoje.year}{hoje.month:02d}")
    with urllib.request.urlopen(url, timeout=60) as r:
        dados = json.load(r)
    serie = dados[0]["resultados"][0]["series"][0]["serie"]
    meses = sorted(serie)
    if len(meses) < 120:
        raise SystemExit("série do IPCA curta demais: " + str(len(meses)))
    destino = RAIZ / "saida" / "painel" / "ensino_ipca.csv"
    with destino.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["mes", "indice_ipca_dez1993_100", "fonte"])
        for m in meses:
            w.writerow([f"{m[:4]}-{m[4:]}", serie[m].rstrip("0").rstrip(".") if "." in serie[m] else serie[m],
                        "IBGE, SNIPC, tabela 1737, variável 2266 (número-índice do IPCA), consultado em " + hoje.isoformat()])
    print(f"OK: {destino.name} {meses[0]} a {meses[-1]} ({len(meses)} meses); último índice {serie[meses[-1]]}")


if __name__ == "__main__":
    sys.exit(main())
