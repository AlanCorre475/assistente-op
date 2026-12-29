# Guarda o que foi feito em cada OP (excluida, data alterada...) e confere,
# na proxima planilha, se a mudanca aconteceu mesmo no sistema.

import datetime
import os
import sqlite3

import regras
import visitante

PASTA = os.path.dirname(os.path.abspath(__file__))
BANCO = os.path.join(PASTA, "acoes.db")
PLANILHA = os.path.join(PASTA, "ultima_planilha.xlsx")

EXCLUIDA = "Excluída"
DATA_ALTERADA = "Data alterada"
FINALIZADA = "Finalizada"
COBRADA = "Cobrei a produção"
OUTRA = "Outra"
TIPOS = [EXCLUIDA, FINALIZADA, DATA_ALTERADA, COBRADA, OUTRA]

# o que pode faltar para montar a cadeira
FALTAS = [
    "Falta de chassi",
    "Falta de tecido",
    "Falta de espuma",
    "Falta de base",
    "Falta de rodízio ou sapata",
    "Falta de mecanismo",
    "Falta de braço",
    "Falta de madeira",
    "Falta de porca-garra ou grampo",
    "Falta de linha ou zíper",
    "Falta de capa do encosto",
    "Falta de outro material"]

MOTIVOS = FALTAS + [
    "Falta de pessoal",
    "Máquina parada",
    "Etapa anterior atrasada",
    "Perda na produção",
    "Esqueceu de apontar",
    "Erro de cadastro",
    "Pedido extra ou aumento",
    "Passou outro pedido na frente",
    "Cliente mudou o pedido",
    "Outro"]

# Resultados da conferencia
AGUARDANDO = "Aguardando nova planilha"
CONFIRMADA = "Confirmada"
NAO_FEITA = "Não mudou no sistema"
SEM_CONFERIR = "Não deu para conferir"
ACOMPANHANDO = "Acompanhando"
FALTA_DATA = "Falta informar a nova data"


# ---------------- BANCO ----------------

def conectar():
    conexao = sqlite3.connect(visitante.caminho(BANCO))
    conexao.row_factory = sqlite3.Row
    conexao.execute("""
        CREATE TABLE IF NOT EXISTS acoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL,
            produto TEXT NOT NULL,
            etapa TEXT NOT NULL,
            tipo TEXT NOT NULL,
            emissao TEXT NOT NULL,
            data_original TEXT NOT NULL,
            data_nova TEXT,
            observacao TEXT NOT NULL,
            registrada_em TEXT NOT NULL,
            confirmada_em TEXT)""")
    conexao.execute("""
        CREATE TABLE IF NOT EXISTS situacoes (
            numero TEXT PRIMARY KEY,
            situacao TEXT NOT NULL,
            calculada TEXT NOT NULL,
            alterada_em TEXT NOT NULL)""")
    conexao.execute("""
        CREATE TABLE IF NOT EXISTS perguntas_feitas (
            texto TEXT PRIMARY KEY,
            vezes INTEGER NOT NULL)""")
    colunas = [linha["name"] for linha in conexao.execute("PRAGMA table_info(acoes)")]
    if "motivo" not in colunas:
        # banco criado antes da coluna motivo: acrescenta sem perder nada
        with conexao:
            conexao.execute("ALTER TABLE acoes ADD COLUMN motivo TEXT NOT NULL DEFAULT ''")
            conexao.execute("UPDATE acoes SET tipo = ? WHERE tipo = 'Apontada'", (FINALIZADA,))
    return conexao


def registrar(op, tipo, data_nova, observacao, agora, motivo=""):
    conexao = conectar()
    with conexao:
        conexao.execute("""
            INSERT INTO acoes (numero, produto, etapa, tipo, emissao,
                data_original, data_nova, observacao, registrada_em, motivo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
            op["numero"], op["produto"], op["etapa"], tipo,
            op["emissao"].isoformat(), op["entrega"].isoformat(),
            data_nova.isoformat() if data_nova else None,
            observacao.strip(), agora.isoformat(timespec="seconds"), motivo))
    conexao.close()


def apagar(id_acao):
    conexao = conectar()
    with conexao:
        conexao.execute("DELETE FROM acoes WHERE id = ?", (id_acao,))
    conexao.close()


def marcar_confirmada(id_acao, data_planilha):
    conexao = conectar()
    with conexao:
        conexao.execute(
            "UPDATE acoes SET confirmada_em = ? WHERE id = ?",
            (data_planilha.isoformat(timespec="seconds"), id_acao))
    conexao.close()


def listar():
    conexao = conectar()
    linhas = conexao.execute("SELECT * FROM acoes ORDER BY id DESC").fetchall()
    conexao.close()
    lista = []
    for linha in linhas:
        acao = dict(linha)
        acao["emissao"] = datetime.date.fromisoformat(acao["emissao"])
        acao["data_original"] = datetime.date.fromisoformat(acao["data_original"])
        if acao["data_nova"]:
            acao["data_nova"] = datetime.date.fromisoformat(acao["data_nova"])
        acao["registrada_em"] = datetime.datetime.fromisoformat(acao["registrada_em"])
        lista.append(acao)
    return lista


def todas_em_aberto():
    # numero -> ultima anotacao da OP, se ela ainda nao foi confirmada
    ultimas = {}
    for acao in listar():
        ultimas.setdefault(acao["numero"], acao)
    return {numero: acao for numero, acao in ultimas.items() if not acao["confirmada_em"]}


def em_aberto(numero):
    return todas_em_aberto().get(numero)


def salvar_da_tabela(op, tipo, data_nova, observacao, data_planilha, agora, motivo=""):
    # grava a linha do jeito que ela esta na tela, sem repetir anotacao
    observacao = observacao.strip()
    if not tipo and data_nova:
        tipo = DATA_ALTERADA
    if not tipo and (observacao or motivo):
        tipo = OUTRA
    if tipo != DATA_ALTERADA:
        data_nova = None

    atual = em_aberto(op["numero"])
    if not tipo:
        if atual:
            apagar(atual["id"])
        return
    if atual is None:
        registrar(op, tipo, data_nova, observacao, agora, motivo)
        return

    mudou = tipo != atual["tipo"] or data_nova != atual["data_nova"]
    incompleta = atual["tipo"] == DATA_ALTERADA and not atual["data_nova"]
    conferida = data_planilha is not None and data_planilha > atual["registrada_em"]
    if mudou and conferida and not incompleta:
        # a anterior ja foi conferida: fica no historico e esta entra como nova
        registrar(op, tipo, data_nova, observacao, agora, motivo)
        return

    registrada = agora if mudou else atual["registrada_em"]
    conexao = conectar()
    with conexao:
        conexao.execute("""
            UPDATE acoes SET tipo = ?, data_nova = ?, observacao = ?, registrada_em = ?,
                motivo = ?
            WHERE id = ?""", (
            tipo, data_nova.isoformat() if data_nova else None, observacao,
            registrada.isoformat(timespec="seconds"), motivo, atual["id"]))
    conexao.close()


# ---------------- SITUACAO ----------------

def salvar_situacao(numero, situacao, calculada, agora):
    # calculada: a situacao que o programa mostraria sozinho
    conexao = conectar()
    with conexao:
        conexao.execute("DELETE FROM situacoes WHERE numero = ?", (numero,))
        if situacao != calculada:
            conexao.execute(
                "INSERT INTO situacoes VALUES (?, ?, ?, ?)",
                (numero, situacao, calculada, agora.isoformat(timespec="seconds")))
    conexao.close()


def apagar_situacao(numero):
    conexao = conectar()
    with conexao:
        conexao.execute("DELETE FROM situacoes WHERE numero = ?", (numero,))
    conexao.close()


def ajustar_situacoes(prazos, ultimas, data_planilha, hoje, dias_aviso):
    # troca a situacao pela nova data ou pela escolha feita na tela,
    # enquanto uma planilha mais nova nao chega
    conexao = conectar()
    escolhas = {linha["numero"]: linha for linha in conexao.execute("SELECT * FROM situacoes")}
    conexao.close()
    for op in prazos:
        acao = ultimas.get(op["numero"])
        if (acao and acao["tipo"] == DATA_ALTERADA and acao["data_nova"]
                and acao["resultado"] in (AGUARDANDO, SEM_CONFERIR)):
            com_nova_data = {"entrega": acao["data_nova"]}
            op["situacao"] = regras.situacao_do_prazo(com_nova_data, hoje, dias_aviso)
            op["dias"] = (acao["data_nova"] - hoje).days
            op["prazo"] = acao["data_nova"]
        op["calculada"] = op["situacao"]
        escolha = escolhas.get(op["numero"])
        if not escolha:
            continue
        alterada_em = datetime.datetime.fromisoformat(escolha["alterada_em"])
        planilha_nova = data_planilha is not None and data_planilha > alterada_em
        # se o prazo andou (passou o dia, por exemplo), a escolha perde o valor:
        # assim uma OP nunca fica escondida como "No prazo" depois de atrasar
        if not planilha_nova and escolha["calculada"] == op["calculada"]:
            op["situacao"] = escolha["situacao"]


# ---------------- EXEMPLOS PARA OS DADOS INVENTADOS ----------------

MARCA_EXEMPLO = " (exemplo)"


def anotar_exemplos(exemplos, agora):
    # exemplos: [(op, motivo, observacao)]. Troca so os exemplos antigos
    conexao = conectar()
    with conexao:
        conexao.execute("DELETE FROM acoes WHERE observacao LIKE ?", ("%" + MARCA_EXEMPLO,))
    conexao.close()
    # um exemplo de cada acao; o resto fica como cobrado
    tipos = {"Outro": EXCLUIDA, "Passou outro pedido na frente": DATA_ALTERADA,
             "Pedido extra ou aumento": OUTRA}
    for posicao, (op, motivo, observacao) in enumerate(exemplos):
        if em_aberto(op["numero"]):
            continue
        tipo = FINALIZADA if posicao == 0 else tipos.get(motivo, COBRADA)
        data_nova = None
        if tipo == DATA_ALTERADA:
            data_nova = max(op["entrega"], agora.date()) + datetime.timedelta(days=7)
        registrar(op, tipo, data_nova, observacao + MARCA_EXEMPLO, agora, motivo)


# ---------------- PERGUNTAS MAIS USADAS ----------------

def contar_pergunta(pergunta):
    # "Quais atrasadas?" e "quais atrasadas" contam como a mesma
    texto = " ".join(pergunta.lower().split()).rstrip("?! .")
    conexao = conectar()
    with conexao:
        conexao.execute("""
            INSERT INTO perguntas_feitas VALUES (?, 1)
            ON CONFLICT (texto) DO UPDATE SET vezes = vezes + 1""", (texto,))
    conexao.close()


def mais_usadas(quantas):
    # devolve [(pergunta, vezes)], da mais usada para a menos usada
    conexao = conectar()
    linhas = conexao.execute(
        "SELECT texto, vezes FROM perguntas_feitas ORDER BY vezes DESC, texto LIMIT ?",
        (quantas,)).fetchall()
    conexao.close()
    return [(linha["texto"] + "?", linha["vezes"]) for linha in linhas]


# ---------------- ULTIMA PLANILHA ----------------

def guardar_planilha(conteudo):
    # grava ao lado e troca no fim, para nunca ficar uma planilha pela metade
    if ler_planilha_guardada() == conteudo:
        return
    destino = visitante.caminho(PLANILHA)
    with open(destino + ".tmp", "wb") as arquivo:
        arquivo.write(conteudo)
    os.replace(destino + ".tmp", destino)


def ler_planilha_guardada():
    guardada = visitante.caminho(PLANILHA)
    if not os.path.exists(guardada):
        return None
    with open(guardada, "rb") as arquivo:
        return arquivo.read()


# ---------------- CONFERENCIA ----------------

def conferir(acao, ops, data_planilha):
    # devolve (resultado, explicacao)
    if acao["confirmada_em"]:
        return CONFIRMADA, ""
    if acao["tipo"] == DATA_ALTERADA and not acao["data_nova"]:
        return FALTA_DATA, "Preencha a coluna Nova data."
    if data_planilha is None:
        return SEM_CONFERIR, "A planilha não mostra a data e a hora em que foi gerada."

    acompanhar = acao["tipo"] in (COBRADA, OUTRA)
    if data_planilha <= acao["registrada_em"]:
        if acompanhar:
            return ACOMPANHANDO, ""
        return AGUARDANDO, "Esta planilha foi gerada antes da sua anotação."

    encontrada = None
    for op in ops:
        if op["numero"] == acao["numero"]:
            encontrada = op

    if encontrada is None:
        # so da para dizer que saiu se a planilha cobre a data em que ela foi emitida
        inicio = min(op["emissao"] for op in ops)
        fim = max(op["emissao"] for op in ops)
        if not inicio <= acao["emissao"] <= fim:
            return SEM_CONFERIR, (
                f"A OP é de {acao['emissao']:%d/%m/%Y}, fora do período desta planilha.")
        if acao["tipo"] == DATA_ALTERADA:
            return SEM_CONFERIR, "A OP não está mais na planilha."
        return CONFIRMADA, "A OP saiu da planilha."

    if acao["tipo"] == EXCLUIDA:
        return NAO_FEITA, f"Ainda está no sistema, com saldo {encontrada['saldo']}."

    if encontrada["saldo"] <= 0:
        return CONFIRMADA, "A OP foi apontada."

    if acao["tipo"] == FINALIZADA:
        return NAO_FEITA, f"Continua aberta, com saldo {encontrada['saldo']}."

    if acao["tipo"] == DATA_ALTERADA:
        if encontrada["entrega"] == acao["data_nova"]:
            return CONFIRMADA, "A nova data já está no sistema."
        return NAO_FEITA, (
            f"No sistema está {encontrada['entrega']:%d/%m/%Y}, "
            f"e você anotou {acao['data_nova']:%d/%m/%Y}.")

    return ACOMPANHANDO, f"Continua aberta, com saldo {encontrada['saldo']}."


def conferir_todas(ops, data_planilha):
    resultado = []
    for acao in listar():
        acao["resultado"], acao["explicacao"] = conferir(acao, ops, data_planilha)
        if acao["resultado"] == CONFIRMADA and not acao["confirmada_em"]:
            marcar_confirmada(acao["id"], data_planilha)
            acao["confirmada_em"] = data_planilha.isoformat(timespec="seconds")
        resultado.append(acao)
    return resultado


def marca(acao):
    # excluida ou finalizada fica demarcada ate uma planilha nova conferir
    if (acao and acao["tipo"] in (EXCLUIDA, FINALIZADA)
            and acao["resultado"] in (AGUARDANDO, SEM_CONFERIR)):
        return acao["tipo"]
    return ""


def ultima_de_cada_op(lista):
    # a lista vem da mais nova para a mais antiga: vale a primeira de cada OP
    ultimas = {}
    for acao in lista:
        ultimas.setdefault(acao["numero"], acao)
    return ultimas
