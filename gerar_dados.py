# Cria uma planilha com OPs INVENTADAS, no mesmo formato da exportacao do sistema.
# Nenhum produto, quantidade ou ordem daqui existe de verdade.

import datetime
import io
import random

from openpyxl import Workbook

CABECALHO = [
    "Filial", "Numero da OP", "Item", "Sequencia", "Produto", "Quantidade", "Saldo",
    "DT Emissao", "Entrega", "Qtd.Produzid"]
PREFIXOS = ["ZZA", "ZZB", "ZZC", "XPT"]
MODELOS = ["AAA", "BBB", "CCC", "DDD", "EEE"]
# etapas na ordem em que aparecem na ordem de producao
FINAIS = ["", "/010", "/020", "/030", "/040", "/050"]


def gerar(agora, ordens=60, semente=7):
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

    livro = Workbook()
    aba = livro.active
    aba.append([f"Dt.Ref: {agora:%d/%m/%Y}"])
    aba.append([f"Hora: {agora:%H:%M:%S}"])
    aba.append([f"Emissão: {agora:%d/%m/%Y}"])
    aba.append(CABECALHO)
    for ordem, sequencia, produto, quantidade, emissao, entrega, produzido in linhas:
        aba.append(["01-EXEMPLO", ordem, "01", sequencia, produto, quantidade,
                    quantidade - produzido, emissao, entrega, produzido])
    arquivo = io.BytesIO()
    livro.save(arquivo)
    return arquivo.getvalue()


if __name__ == "__main__":
    with open("ops_inventadas.xlsx", "wb") as saida:
        saida.write(gerar(datetime.datetime.now()))
    print("Criei ops_inventadas.xlsx")
