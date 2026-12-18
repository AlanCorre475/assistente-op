# Regras do Assistente de OP: le a planilha do sistema e procura problemas.
# Este arquivo nao tem tela, so as contas. A tela fica no app.py.

import datetime
import re

import openpyxl

# Final do codigo do produto -> etapa da producao
ETAPAS = {
    "010": "Montagem",
    "020": "Colagem",
    "030": "Cravamento",
    "040": "Costura",
    "050": "Corte"}

ETAPA_FINAL = "Produto final"
ETAPA_OUTRA = "Outra"

# Pai -> filha direta. A filha tem que ser apontada antes do pai.
FILHAS = {
    "Produto final": ["Montagem"],
    "Montagem": ["Colagem", "Costura"],
    "Colagem": ["Cravamento"],
    "Costura": ["Corte"]}

# Nome da coluna na planilha -> nome usado aqui
COLUNAS = {
    "Numero da OP": "ordem",
    "Item": "item",
    "Sequencia": "sequencia",
    "Produto": "produto",
    "Quantidade": "quantidade",
    "Saldo": "saldo",
    "DT Emissao": "emissao",
    "Entrega": "entrega",
    "Qtd.Produzid": "produzido"}


# ---------------- LEITURA DA PLANILHA ----------------

def descobrir_etapa(produto):
    if "/" not in produto:
        return ETAPA_FINAL
    final = produto.rsplit("/", 1)[1]
    return ETAPAS.get(final, ETAPA_OUTRA)


def ler_planilha(arquivo):
    livro = openpyxl.load_workbook(arquivo, data_only=True)
    aba = livro.active

    posicoes = None
    ops = []
    for linha in aba.iter_rows(values_only=True):
        # o cabecalho se repete no meio da planilha (um por pagina)
        if "Numero da OP" in linha:
            faltando = [nome for nome in COLUNAS if nome not in linha]
            if faltando:
                raise ValueError("Faltam colunas na planilha: " + ", ".join(faltando))
            posicoes = {COLUNAS[nome]: linha.index(nome) for nome in COLUNAS}
            continue
        if posicoes is None:
            continue

        op = {campo: linha[posicao] for campo, posicao in posicoes.items()}
        if not op["ordem"] or not isinstance(op["entrega"], datetime.datetime):
            continue

        op["ordem"] = str(op["ordem"]).strip()
        op["item"] = str(op["item"]).strip()
        op["sequencia"] = str(op["sequencia"]).strip()
        op["produto"] = str(op["produto"]).strip()
        op["emissao"] = op["emissao"].date()
        op["entrega"] = op["entrega"].date()
        # numero completo, por exemplo: 100001 + 01 + 003
        op["numero"] = op["ordem"] + op["item"] + op["sequencia"]
        op["etapa"] = descobrir_etapa(op["produto"])
        ops.append(op)

    if posicoes is None:
        raise ValueError("Nao achei a coluna 'Numero da OP' na planilha.")
    return ops


def ler_data_planilha(arquivo):
    # as primeiras linhas trazem "Hora: 11:57:53" e "Emissão: 17/12/2026"
    livro = openpyxl.load_workbook(arquivo, data_only=True)
    data = hora = None
    for linha in livro.active.iter_rows(max_row=10, max_col=1, values_only=True):
        texto = str(linha[0] or "")
        achou_data = re.search(r"Emiss\S*:\s*(\d{2}/\d{2}/\d{4})", texto)
        achou_hora = re.search(r"Hora:\s*(\d{2}:\d{2}:\d{2})", texto)
        if achou_data:
            data = achou_data.group(1)
        if achou_hora:
            hora = achou_hora.group(1)
    if not data or not hora:
        return None
    return datetime.datetime.strptime(f"{data} {hora}", "%d/%m/%Y %H:%M:%S")


# ---------------- FUNCOES DE APOIO ----------------

def somente_abertas(ops):
    return [op for op in ops if op["saldo"] > 0]


def agrupar(ops):
    # junta o pai e as filhas: mesma ordem e mesmo item
    grupos = {}
    for op in ops:
        chave = op["ordem"] + op["item"]
        grupos.setdefault(chave, []).append(op)
    return grupos


# ---------------- AS VERIFICACOES ----------------

SITUACOES = ["Atrasada", "Vence hoje", "Vence logo", "No prazo"]


def situacao_do_prazo(op, hoje, dias_aviso):
    dias = (op["entrega"] - hoje).days
    if dias < 0:
        return "Atrasada"
    if dias == 0:
        return "Vence hoje"
    if dias <= dias_aviso:
        return "Vence logo"
    return "No prazo"


def verificar_prazos(ops, hoje, dias_aviso):
    resultado = []
    for op in somente_abertas(ops):
        linha = dict(op)
        linha["situacao"] = situacao_do_prazo(op, hoje, dias_aviso)
        linha["dias"] = (op["entrega"] - hoje).days
        resultado.append(linha)
    return sorted(resultado, key=lambda op: (op["entrega"], op["numero"]))


def apontamentos_esquecidos(ops):
    # a filha esta aberta, mas o pai ja produziu mais do que ela
    resultado = []
    for grupo in agrupar(ops).values():
        for pai in grupo:
            # procura as filhas, as filhas das filhas, etc.
            etapas = list(FILHAS.get(pai["etapa"], []))
            for etapa in etapas:
                etapas.extend(FILHAS.get(etapa, []))
            for filha in grupo:
                if filha["etapa"] not in etapas or filha["saldo"] <= 0:
                    continue
                if pai["produzido"] > filha["produzido"]:
                    if any(r["numero"] == filha["numero"] for r in resultado):
                        continue
                    linha = dict(filha)
                    linha["motivo"] = (
                        f"{pai['etapa']} ({pai['numero']}) ja tem "
                        f"{pai['produzido']} apontada(s)")
                    resultado.append(linha)
    return sorted(resultado, key=lambda op: op["numero"])


def possiveis_duplicadas(ops):
    # mesmo produto e mesma quantidade em ordens diferentes.
    # So avisa se as duas estao abertas ou se foram emitidas no mesmo dia.
    iguais = {}
    for op in ops:
        iguais.setdefault((op["produto"], op["quantidade"]), []).append(op)

    pares = {}
    for lista in iguais.values():
        for i, primeira in enumerate(lista):
            for segunda in lista[i + 1:]:
                if primeira["ordem"] == segunda["ordem"]:
                    continue
                abertas = primeira["saldo"] > 0 and segunda["saldo"] > 0
                mesmo_dia = primeira["emissao"] == segunda["emissao"]
                if not abertas and not mesmo_dia:
                    continue
                chave = tuple(sorted([primeira["ordem"], segunda["ordem"]]))
                par = pares.setdefault(chave, {
                    "ordem_1": chave[0],
                    "ordem_2": chave[1],
                    "produtos": [],
                    "quantidade": primeira["quantidade"],
                    "aberta": False,
                    "mesmo_dia": mesmo_dia})
                par["produtos"].append(primeira["produto"])
                if primeira["saldo"] > 0 or segunda["saldo"] > 0:
                    par["aberta"] = True
    # as que ainda estao abertas aparecem primeiro
    return sorted(pares.values(), key=lambda p: (not p["aberta"], p["ordem_1"]))


def filhas_faltando(ops):
    # produtos de colagem que em alguma ordem tem cravamento
    com_cravamento = set()
    for grupo in agrupar(ops).values():
        if any(op["etapa"] == "Cravamento" for op in grupo):
            for op in grupo:
                if op["etapa"] == "Colagem":
                    com_cravamento.add(op["produto"])

    resultado = []
    for grupo in agrupar(ops).values():
        etapas = [op["etapa"] for op in grupo]
        for op in grupo:
            falta = ""
            # toda costura tem corte
            if op["etapa"] == "Costura" and "Corte" not in etapas:
                falta = "Corte (/050)"
            # nem toda colagem tem cravamento: so avisa se o produto costuma ter
            if (op["etapa"] == "Colagem" and "Cravamento" not in etapas
                    and op["produto"] in com_cravamento):
                falta = "Cravamento (/030)"
            if falta:
                linha = dict(op)
                linha["falta"] = falta
                resultado.append(linha)
    return sorted(resultado, key=lambda op: (op["saldo"] <= 0, op["numero"]))


# ---------------- MENSAGEM PARA A PRODUCAO ----------------

def montar_mensagem(prazos, hoje):
    partes = [f"OPs em aberto para verificar - {hoje:%d/%m/%Y}"]
    for situacao in ("Atrasada", "Vence hoje", "Vence logo"):
        lista = [op for op in prazos if op["situacao"] == situacao]
        if not lista:
            continue
        partes.append("")
        partes.append(f"{situacao.upper()} ({len(lista)})")
        for op in lista:
            partes.append(
                f"- {op['numero']} | {op['produto']} | {op['etapa']} | "
                f"faltam {op['saldo']} | entrega {op['entrega']:%d/%m}")
    if len(partes) == 1:
        partes.append("")
        partes.append("Nenhuma OP atrasada ou vencendo.")
    else:
        partes.append("")
        partes.append("Pode me dizer o motivo e a nova previsao de cada uma?")
    return "\n".join(partes)
