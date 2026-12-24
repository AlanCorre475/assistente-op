# Cores e visual da tela. Laranja e grafite, com fundo claro.

import html

LARANJA = "#EC7006"
GRAFITE = "#434343"
VERMELHO = "#C62828"
AMARELO = "#B7791F"
VERDE = "#2E7D32"

CSS = f"""
<style>
.block-container {{ padding-top: 4.6rem; max-width: 1400px; }}
.faixa {{ background: {GRAFITE}; border-left: 10px solid {LARANJA}; border-radius: 10px;
          padding: 18px 24px; margin-bottom: 6px; }}
.faixa h1 {{ color: white; font-size: 1.7rem; margin: 0; padding: 0; }}
.faixa p {{ color: #E6E6E6; margin: 4px 0 0; }}
.cartoes {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
            gap: 12px; margin: 6px 0 14px; }}
.cartao {{ background: white; border: 1px solid #E2E2E2; border-top: 4px solid; border-radius: 10px;
           padding: 12px 16px; }}
.cartao b {{ display: block; font-size: 1.9rem; line-height: 1.2; color: {GRAFITE}; }}
.cartao span {{ color: #595959; font-size: .85rem; white-space: nowrap; }}
.nivel {{ display: inline-block; color: white; border-radius: 999px; padding: 1px 10px;
          font-size: .8rem; font-weight: 600; margin-right: 8px; }}
.prioridade b {{ color: {GRAFITE}; font-size: 1.05rem; }}
.prioridade p {{ color: #595959; margin: 4px 0 0; }}
button[data-baseweb="tab"] p {{ font-size: 1rem; font-weight: 600; }}
</style>
"""


def faixa(titulo, texto):
    return f'<div class="faixa"><h1>{html.escape(titulo)}</h1><p>{html.escape(texto)}</p></div>'


def cartoes(lista):
    # lista de (titulo, numero, cor)
    partes = [
        f'<div class="cartao" style="border-top-color: {cor}">'
        f'<span>{html.escape(titulo)}</span><b>{numero}</b></div>'
        for titulo, numero, cor in lista]
    return f'<div class="cartoes">{"".join(partes)}</div>'


def prioridade(item):
    cor = VERMELHO if item["nivel"] == "Urgente" else AMARELO
    return (f'<div class="prioridade"><span class="nivel" style="background: {cor}">'
            f'{html.escape(item["nivel"])}</span><b>{html.escape(item["titulo"])}</b>'
            f'<p>{html.escape(item["detalhe"])}</p></div>')
