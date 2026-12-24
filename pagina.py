# Pagina para uma pessoa ver as ordens. Os programas usam o /ordens, do api.py.
# Para ligar a API com esta pagina: uvicorn pagina:app

import html
import urllib.parse

from fastapi.responses import HTMLResponse

import api
import regras

app = api.app

ETAPAS = [regras.ETAPA_FINAL] + list(regras.ETAPAS.values())

CORES = {
    "Atrasada": "#c62828",
    "Vence hoje": "#b45309",
    "Vence logo": "#8a6d00",
    "No prazo": "#2e7d32"}

MODELO = """<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ordens de produção</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; margin: 24px; color: #222; }}
h1 {{ font-size: 24px; margin: 0 0 4px; }}
h2 {{ font-size: 14px; margin: 10px 0 6px; }}
p {{ color: #555; margin: 0 0 16px; }}
.botao {{ display: inline-block; padding: 8px 14px; margin: 0 6px 8px 0; color: #222;
          border: 1px solid #bbb; border-radius: 6px; text-decoration: none; }}
.escolhido {{ background: #222; border-color: #222; color: white; }}
.tabela {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; max-width: 900px; margin-top: 10px; }}
th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid #ddd; white-space: nowrap; }}
th {{ background: #f2f2f2; }}
.numero {{ text-align: right; }}
</style>
</head>
<body>
<h1>Ordens de produção</h1>
<p>Dados inventados. Clique para filtrar.</p>
<h2>Prazo</h2>
{situacoes}
<h2>Etapa</h2>
{etapas}
<div class="tabela">
<table>
<tr><th>OP</th><th>Produto</th><th>Etapa</th><th class="numero">Faltam</th><th>Entrega</th><th>Prazo</th></tr>
{linhas}
</table>
</div>
</body>
</html>"""


def escrever_prazo(dias):
    if dias == 0:
        return "Vence hoje"
    palavra = "dia" if abs(dias) == 1 else "dias"
    if dias < 0:
        return f"{-dias} {palavra} de atraso"
    return f"Vence em {dias} {palavra}"


def montar_botoes(campo, valores, filtro):
    # campo = "situacao" ou "etapa". O numero do botao respeita o outro filtro
    ordens = api.listar_ordens(**{**filtro, campo: ""})
    botoes = []
    for valor in [""] + valores:
        quantas = len([op for op in ordens if valor in ("", op[campo])])
        classe = "botao escolhido" if valor == filtro[campo] else "botao"
        endereco = urllib.parse.urlencode({**filtro, campo: valor})
        botoes.append(f'<a class="{classe}" href="/ver?{html.escape(endereco)}">'
                      f'{valor or "Todas"} ({quantas})</a>')
    return "\n".join(botoes)


def montar_linha(op):
    return (f"<tr><td>{html.escape(op['numero'])}</td>"
            f"<td>{html.escape(op['produto'])}</td>"
            f"<td>{op['etapa']}</td>"
            f"<td class='numero'>{op['saldo']}</td>"
            f"<td>{op['entrega']:%d/%m/%Y}</td>"
            f"<td style='color: {CORES[op['situacao']]}'><b>{escrever_prazo(op['dias'])}</b></td></tr>")


@app.get("/ver", response_class=HTMLResponse)
def ver_ordens(situacao: str = "", etapa: str = ""):
    filtro = {
        "situacao": situacao if situacao in regras.SITUACOES else "",
        "etapa": etapa if etapa in ETAPAS else ""}
    linhas = [montar_linha(op) for op in api.listar_ordens(**filtro)]
    return MODELO.format(
        situacoes=montar_botoes("situacao", regras.SITUACOES, filtro),
        etapas=montar_botoes("etapa", ETAPAS, filtro),
        linhas="\n".join(linhas) or '<tr><td colspan="6">Nenhuma ordem com esse filtro.</td></tr>')
