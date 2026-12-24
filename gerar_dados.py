# Cria uma planilha com OPs INVENTADAS, no mesmo formato da exportacao do sistema.
# Nenhum produto, quantidade ou ordem daqui existe de verdade.

import datetime
import io
import random

from openpyxl import Workbook

CABECALHO = [
    "Filial", "Numero da OP", "Item", "Sequencia", "Produto", "Quantidade", "Saldo",
    "DT Emissao", "Entrega", "Qtd.Produzid", "Descricao"]
PREFIXOS = ["ZZA", "ZZB", "ZZC", "XPT"]
MODELOS = ["AAA", "BBB", "CCC", "DDD", "EEE"]
# etapas na ordem em que aparecem na ordem de producao
FINAIS = ["/010", "/020", "/030", "/040", "/050"]


# motivo -> (final do codigo da etapa que para, observacao)
EXEMPLOS = {
    "Falta de chassi": ("/010", "Chassi não chegou, previsão para quinta"),
    "Falta de tecido": ("/050", "Acabou o rolo de tecido para cortar"),
    "Falta de espuma": ("/020", "Espuma sem cura, só libera amanhã"),
    "Falta de base": ("/010", "Base veio na cor errada"),
    "Falta de rodízio ou sapata": ("/010", "Rodízio acabou, compra já avisada"),
    "Falta de mecanismo": ("/010", "Mecanismo de regulagem em falta"),
    "Falta de braço": ("/010", "Braço chegou só do lado direito"),
    "Falta de madeira": ("/030", "Assento de madeira não chegou"),
    "Falta de porca-garra ou grampo": ("/030", "Porca-garra acabou"),
    "Falta de linha ou zíper": ("/040", "Linha da cor do tecido acabou"),
    "Falta de capa do encosto": ("/010", "Capa do encosto não chegou"),
    "Falta de outro material": ("/010", "Falta um componente pequeno"),
    "Falta de pessoal": ("/040", "Duas pessoas faltaram na costura"),
    "Máquina parada": ("/050", "Máquina de cortar tecido quebrou"),
    "Etapa anterior atrasada": ("/010", "Esperando a costura"),
    "Perda na produção": ("/050", "Perdeu 5 peças, precisa cortar de novo"),
    "Esqueceu de apontar": ("/020", "Já está pronto, falta apontar"),
    "Erro de cadastro": ("/040", "Código aberto com a cor errada"),
    "Pedido extra ou aumento": ("/050", "Cliente aumentou a quantidade"),
    "Passou outro pedido na frente": ("/040", "Parou para fazer um pedido urgente"),
    "Cliente mudou o pedido": ("/050", "Trocou a cor depois de abrir a OP"),
    "Outro": ("/010", "Comercial colocou o código errado")}
# estes aparecem em mais pedidos, para a aba Prioridades ter o que comparar
REPETIDOS = ["Esqueceu de apontar", "Falta de chassi", "Falta de chassi", "Falta de espuma", "Falta de tecido"]


def escolher_exemplos(ops):
    # devolve [(op, motivo, observacao)], um pedido diferente para cada motivo
    por_pedido = {}
    for op in sorted(ops, key=lambda op: (op["entrega"], op["numero"])):
        if op["saldo"] > 0 and op["pedido"].isdigit():
            por_pedido.setdefault(op["pedido"], []).append(op)
    # embaralha para ter exemplo atrasado e exemplo que ainda vai atrasar
    pedidos = list(por_pedido.items())
    random.Random(3).shuffle(pedidos)
    por_pedido = dict(pedidos)
    lista = []
    for motivo in REPETIDOS + list(EXEMPLOS):
        final, observacao = EXEMPLOS[motivo]
        for pedido, do_pedido in por_pedido.items():
            na_etapa = [op for op in do_pedido if op["produto"].endswith(final)]
            if na_etapa:
                lista.append((na_etapa[0], motivo, observacao))
                del por_pedido[pedido]
                break
    return lista


def gerar(agora, ordens=100, semente=7):
    sorteio = random.Random(semente)
    hoje = datetime.datetime(agora.year, agora.month, agora.day)
    linhas = []
    for i in range(ordens):
        ordem = str(900001 + i)
        produto = f"{sorteio.choice(PREFIXOS)}-{sorteio.choice(MODELOS)}-{sorteio.randint(10, 99)}"
        quantidade = sorteio.choice([2, 5, 10, 20, 50, 100])
        entrega = hoje + datetime.timedelta(days=sorteio.randint(-12, 10))
        emissao = entrega - datetime.timedelta(days=sorteio.randint(3, 12))
        emissao = min(emissao, hoje)
        # ordem antiga quase sempre ja terminou
        pronta = entrega < hoje and sorteio.random() < 0.7
        for sequencia, final in enumerate(FINAIS, start=1):
            produzido = quantidade if pronta else 0
            # corte e cravamento comecam antes, entao costumam estar adiantados
            if not pronta and final in ("/030", "/050") and sorteio.random() < 0.5:
                produzido = quantidade
            linhas.append([ordem, f"{sequencia:03}", produto + final, quantidade,
                           emissao, entrega, produzido])

    # problemas colocados de proposito, para o programa encontrar
    abertas = [linha for linha in linhas if linha[6] == 0]
    # 1. apontamento esquecido: a cadeira ficou pronta, mas a colagem nao foi apontada
    prontas = sorted({linha[0] for linha in linhas if linha[2].endswith("/010") and linha[6]})
    for linha in linhas:
        if linha[0] in prontas[:2] and linha[2].endswith("/020"):
            linha[6] = 0
    # 2. ordem duplicada
    original = abertas[0][0]
    copia = str(900001 + ordens)
    linhas += [[copia] + linha[1:] for linha in linhas if linha[0] == original]
    # 3. costura sem corte
    sem_corte = abertas[-1][0]
    linhas = [l for l in linhas if not (l[0] == sem_corte and l[2].endswith("/050"))]

    # a descricao tem o numero do pedido ou a palavra ESTOQUE
    descricoes = {}
    for i in range(ordens):
        descricoes[str(900001 + i)] = "ESTOQUE" if i % 3 == 0 else str(700101 + i)
    descricoes[copia] = descricoes[original]

    livro = Workbook()
    aba = livro.active
    aba.append([f"Dt.Ref: {agora:%d/%m/%Y}"])
    aba.append([f"Hora: {agora:%H:%M:%S}"])
    aba.append([f"Emissão: {agora:%d/%m/%Y}"])
    aba.append(CABECALHO)
    for ordem, sequencia, produto, quantidade, emissao, entrega, produzido in linhas:
        aba.append(["01-EXEMPLO", ordem, "01", sequencia, produto, quantidade,
                    quantidade - produzido, emissao, entrega, produzido, descricoes[ordem]])
    arquivo = io.BytesIO()
    livro.save(arquivo)
    return arquivo.getvalue()


if __name__ == "__main__":
    with open("ops_inventadas.xlsx", "wb") as saida:
        saida.write(gerar(datetime.datetime.now()))
    print("Criei ops_inventadas.xlsx")
