# Monta o Excel da tabela de prazos pronto para imprimir: igual a tela,
# folha deitada, cabendo na largura e com os titulos em todas as paginas.

import io

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from questionario import CORES

# fundo e letra da linha inteira
CORES_MARCA = {
    "Excluída": ("D5D5D5", "7A7A7A"),
    "Finalizada": ("CDEBD0", "1E6B2B")}

LARGURAS = {
    "Situação": 12, "OP": 14, "Pedido": 10, "O que fiz": 18, "Nova data": 12,
    "Motivo do atraso": 22, "Observação": 30, "Produto": 20, "Etapa": 14,
    "Saldo": 8, "Entrega": 12, "Dias": 7, "Conferência": 26,
    "Quantidade": 12, "Produzido": 11, "Emissão": 12}
DATAS = ["Nova data", "Entrega", "Emissão"]
TEXTO_LONGO = ["Motivo do atraso", "Observação", "Conferência"]

LINHA_TITULOS = 2


def gerar(tabela, marcas, titulo):
    # marcas: uma por linha da tabela ("Excluída", "Finalizada" ou vazio)
    livro = Workbook()
    aba = livro.active
    aba.title = "OPs"
    aba["A1"] = titulo
    aba["A1"].font = Font(bold=True, size=14)

    fina = Side(style="thin", color="BFBFBF")
    borda = Border(left=fina, right=fina, top=fina, bottom=fina)
    for posicao, nome in enumerate(tabela.columns, start=1):
        celula = aba.cell(LINHA_TITULOS, posicao, nome)
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="404040")
        celula.alignment = Alignment(horizontal="center", vertical="center")
        celula.border = borda
        aba.column_dimensions[get_column_letter(posicao)].width = LARGURAS.get(nome, 14)

    linhas = zip(tabela.to_dict("records"), marcas)
    for numero_linha, (linha, marca) in enumerate(linhas, start=LINHA_TITULOS + 1):
        for posicao, (nome, valor) in enumerate(linha.items(), start=1):
            celula = aba.cell(numero_linha, posicao)
            celula.border = borda
            celula.alignment = Alignment(vertical="center", wrap_text=nome in TEXTO_LONGO)
            if not pd.isna(valor):
                celula.value = valor
            if isinstance(valor, str):
                # texto que comeca com "=" nao pode virar formula
                celula.data_type = "s"
            if nome in DATAS:
                celula.number_format = "DD/MM/YYYY"
            if marca in CORES_MARCA:
                fundo, letra = CORES_MARCA[marca]
                celula.fill = PatternFill("solid", fgColor=fundo)
                celula.font = Font(color=letra)
            elif nome in ("Situação", "OP") and linha["Situação"] in CORES:
                celula.fill = PatternFill("solid", fgColor=CORES[linha["Situação"]])

    ultima_coluna = get_column_letter(len(tabela.columns))
    ultima_linha = LINHA_TITULOS + len(tabela)
    aba.freeze_panes = f"C{LINHA_TITULOS + 1}"
    aba.auto_filter.ref = f"A{LINHA_TITULOS}:{ultima_coluna}{ultima_linha}"
    aba.print_area = f"A1:{ultima_coluna}{ultima_linha}"
    aba.print_title_rows = f"{LINHA_TITULOS}:{LINHA_TITULOS}"
    aba.page_setup.orientation = "landscape"
    aba.page_setup.paperSize = aba.PAPERSIZE_A4
    aba.page_setup.fitToWidth = 1
    aba.page_setup.fitToHeight = 0
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.page_margins.left = aba.page_margins.right = 0.3
    aba.page_margins.top = aba.page_margins.bottom = 0.5
    aba.oddFooter.center.text = "Página &P de &N"

    arquivo = io.BytesIO()
    livro.save(arquivo)
    return arquivo.getvalue()
