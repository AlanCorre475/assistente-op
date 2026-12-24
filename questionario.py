# Monta o Excel para questionar a producao: uma aba por etapa, com as colunas
# Motivo e Nova previsao em branco para a producao preencher.

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

CORES = {
    "Atrasada": "F8D0D0",
    "Vence hoje": "FFD9B0",
    "Vence logo": "FFF3BF"}

# titulo, campo da OP, largura
COLUNAS = [
    ("Situação", "situacao", 12),
    ("OP", "numero", 14),
    ("Pedido", "pedido", 10),
    ("Produto", "produto", 20),
    ("Etapa", "etapa", 14),
    ("Saldo", "saldo", 8),
    ("Entrega", "prazo", 12),
    ("Dias", "dias", 7),
    ("Quantidade", "quantidade", 12),
    ("Produzido", "produzido", 11),
    ("Emissão", "emissao", 12)]
ANOTACOES = [
    ("O que fiz", "tipo", 18),
    ("Motivo anotado", "motivo_anotado", 22),
    ("Observação", "observacao", 32)]
PREENCHER = [
    ("Motivo do atraso", None, 26),
    ("Nova previsão", None, 14)]

LINHA_TITULOS = 3


def gerar(ops, hoje, motivos, com_anotacoes=False):
    livro = Workbook()
    livro.remove(livro.active)
    colunas = COLUNAS + (ANOTACOES if com_anotacoes else []) + PREENCHER
    for etapa in sorted({op["etapa"] for op in ops}):
        lista = [op for op in ops if op["etapa"] == etapa]
        montar_aba(livro.create_sheet(etapa[:31]), etapa, lista, colunas, hoje, motivos)
    # a lista fica em uma aba escondida: dentro da celula o Excel so aceita 255 letras
    aba_motivos = livro.create_sheet("Motivos")
    for motivo in motivos:
        aba_motivos.append([motivo])
    aba_motivos.sheet_state = "hidden"
    arquivo = io.BytesIO()
    livro.save(arquivo)
    return arquivo.getvalue()


def montar_aba(aba, etapa, lista, colunas, hoje, motivos):
    linha_fina = Side(style="thin", color="BFBFBF")
    borda = Border(left=linha_fina, right=linha_fina, top=linha_fina, bottom=linha_fina)
    aba["A1"] = f"{etapa}: OPs para verificar em {hoje:%d/%m/%Y}"
    aba["A1"].font = Font(bold=True, size=14)
    aba["A2"] = f"{len(lista)} OP(s). Preencha as colunas amarelas: motivo e nova previsão."

    for posicao, (titulo, campo, largura) in enumerate(colunas, start=1):
        celula = aba.cell(LINHA_TITULOS, posicao, titulo)
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="404040")
        celula.alignment = Alignment(horizontal="center", vertical="center")
        celula.border = borda
        aba.column_dimensions[get_column_letter(posicao)].width = largura

    ultima = LINHA_TITULOS + len(lista)
    for numero_linha, op in enumerate(lista, start=LINHA_TITULOS + 1):
        for posicao, (titulo, campo, largura) in enumerate(colunas, start=1):
            celula = aba.cell(numero_linha, posicao)
            celula.border = borda
            if campo is None:
                celula.fill = PatternFill("solid", fgColor="FFFFE5")
                if titulo == "Nova previsão":
                    celula.number_format = "DD/MM/YYYY"
                continue
            valor = op.get(campo)
            if campo == "prazo":
                valor = op.get("prazo") or op["entrega"]
            celula.value = valor
            if isinstance(valor, str):
                # texto que comeca com "=" nao pode virar formula
                celula.data_type = "s"
                celula.alignment = Alignment(wrap_text=campo == "observacao", vertical="top")
            if campo in ("prazo", "emissao"):
                celula.number_format = "DD/MM/YYYY"
            if campo in ("situacao", "numero") and op["situacao"] in CORES:
                celula.fill = PatternFill("solid", fgColor=CORES[op["situacao"]])

    coluna_motivo = get_column_letter(len(colunas) - 1)
    escolha = DataValidation(type="list", formula1=f"Motivos!$A$1:$A${len(motivos)}", allow_blank=True)
    # aceita tambem um motivo que nao esta na lista
    escolha.showErrorMessage = False
    escolha.add(f"{coluna_motivo}{LINHA_TITULOS + 1}:{coluna_motivo}{ultima}")
    aba.add_data_validation(escolha)

    aba.freeze_panes = f"C{LINHA_TITULOS + 1}"
    aba.auto_filter.ref = f"A{LINHA_TITULOS}:{get_column_letter(len(colunas))}{ultima}"
    # para imprimir: deitado, cabendo na largura, repetindo os titulos
    aba.page_setup.orientation = "landscape"
    aba.page_setup.paperSize = aba.PAPERSIZE_A4
    aba.page_setup.fitToWidth = 1
    aba.page_setup.fitToHeight = 0
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.print_title_rows = f"{LINHA_TITULOS}:{LINHA_TITULOS}"
