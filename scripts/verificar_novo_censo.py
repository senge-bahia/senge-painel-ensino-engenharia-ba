"""Procura no site do INEP o Censo da Educação Superior do ano seguinte ao último já incorporado.

Uso:  python -I scripts/verificar_novo_censo.py [ano]
  sem argumento: testa o ano seguinte ao maior ano que já existe em dados_publicos_brutos/
  com ano:       testa esse ano (serve para refazer um Censo já incorporado, em teste)
Imprime ano= e url= (e grava em GITHUB_OUTPUT quando roda no GitHub Actions). Se o arquivo ainda não existe, imprime achou=nao.
Só faz pedido HEAD: não baixa nada. Usa só a biblioteca padrão.
"""
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BRUTOS = Path(__file__).resolve().parent.parent / "dados_publicos_brutos"
MODELOS = [  # o nome do arquivo mudou entre 2024 ("da educacao") e 2025
    "https://download.inep.gov.br/microdados/microdados_censo_educacao_superior_{ano}.zip",
    "https://download.inep.gov.br/microdados/microdados_censo_da_educacao_superior_{ano}.zip",
]


def ultimo_ano():
    anos = [int(m.group(1)) for f in BRUTOS.glob("censo_cursos_recorte_ba_*.csv") for m in [re.search(r"_(\d{4})\.csv$", f.name)] if m]
    return max(anos)


def existe(url, tentativas=6):
    """O servidor do INEP derruba conexões de vez em quando ("connection reset"): tenta de novo antes de desistir."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "painel-ensino-engenharia-ba (verificacao anual)"})
    for i in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status == 200, int(r.headers.get("Content-Length") or 0)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return False, 0
            erro = e
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            erro = e
        print(f"tentativa {i} de {tentativas} falhou: {erro}", file=sys.stderr)
        if i < tentativas:
            time.sleep(10)
    raise SystemExit(f"Não consegui falar com o servidor do INEP: {erro}")


def main():
    ano = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].strip() else ultimo_ano() + 1
    achou, url, tam = False, "", 0
    for m in MODELOS:
        ok, tam = existe(m.format(ano=ano))
        if ok:
            achou, url = True, m.format(ano=ano)
            break
    saida = {"ano": ano, "achou": "sim" if achou else "nao", "url": url, "tamanho": tam}
    for k, v in saida.items():
        print(f"{k}={v}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            for k, v in saida.items():
                f.write(f"{k}={v}\n")


if __name__ == "__main__":
    main()
