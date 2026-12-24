# Olha os pedidos em aberto e diz o que merece atencao primeiro.
# Quem decide o que e prioridade e esta conta, nao o LLM: assim nao tem invencao.

import acoes
import perguntas
import regras

URGENTE = "Urgente"
ATENCAO = "Atenção"
# a partir de quantos dias de atraso um pedido sozinho vira prioridade
DIAS_DE_ATRASO = 3


def contar(quantos, um, varios):
    return f"{quantos} {um if quantos == 1 else varios}"


def numeros_dos_pedidos(ops):
    return {op["pedido"] for op in ops}


def listar_pedidos(numeros):
    # "700101, 700102 e mais 3"
    ordenados = sorted(numeros)
    texto = ", ".join(ordenados[:4])
    if len(ordenados) > 4:
        texto += f" e mais {len(ordenados) - 4}"
    return texto


def por_motivo(pedidos, dia):
    # um item para cada motivo anotado: falta de chassi, maquina parada...
    lista = []
    for motivo in acoes.MOTIVOS:
        ops = [op for op in pedidos if op.get("motivo_anotado") == motivo]
        if not ops or motivo == "Outro":
            continue
        numeros = numeros_dos_pedidos(ops)
        atrasados = numeros_dos_pedidos([op for op in ops if op["dias"] < 0])
        vao_atrasar = numeros_dos_pedidos(regras.para_o_caminhao(ops, dia)) - atrasados
        partes = []
        if atrasados:
            partes.append(contar(len(atrasados), "já está atrasado", "já estão atrasados"))
        if vao_atrasar:
            partes.append(
                contar(len(vao_atrasar), "pode perder", "podem perder")
                + f" o caminhão de {regras.nome_do_dia(dia)}")
        if motivo in acoes.FALTAS:
            pergunta = f"quais pedidos estão parados por {motivo.lower()}?"
        else:
            pergunta = f"quais pedidos têm o motivo {motivo.lower()}?"
        lista.append({
            "nivel": URGENTE if partes else ATENCAO,
            "titulo": f"{motivo}: {contar(len(numeros), 'pedido', 'pedidos')}",
            "detalhe": (" e ".join(partes) or "Ainda no prazo") + ". Pedidos: "
                       + listar_pedidos(numeros) + ".",
            "pergunta": pergunta,
            "peso": len(numeros)})
    return sorted(lista, key=lambda item: -item["peso"])


def listar(prazos, hoje):
    pedidos = [op for op in prazos if regras.eh_pedido(op)]
    atrasados = [op for op in pedidos if op["dias"] < 0]
    dia = regras.proximo_caminhao(hoje)
    lista = []

    if atrasados:
        pior = min(atrasados, key=lambda op: op["dias"])
        if -pior["dias"] >= DIAS_DE_ATRASO:
            lista.append({
                "nivel": URGENTE,
                "titulo": f"Pedido {pior['pedido']}: {-pior['dias']} dias de atraso",
                "detalhe": "É o pedido mais atrasado.",
                "pergunta": f"por que o pedido {pior['pedido']} está atrasado?"})

    # o motivo anotado em uma OP vale para o pedido inteiro
    com_motivo = numeros_dos_pedidos([op for op in pedidos if op.get("motivo_anotado")])
    faltam = numeros_dos_pedidos(atrasados) - com_motivo
    if faltam:
        lista.append({
            "nivel": URGENTE,
            "titulo": f"{contar(len(faltam), 'pedido atrasado', 'pedidos atrasados')} sem motivo",
            "detalhe": f"Pergunte à produção o que aconteceu. Pedidos: {listar_pedidos(faltam)}.",
            "pergunta": "quais pedidos atrasados estão sem motivo?"})

    precisam_ir = numeros_dos_pedidos(regras.para_o_caminhao(pedidos, dia))
    if precisam_ir:
        lista.append({
            "nivel": URGENTE if (dia - hoje).days <= 1 else ATENCAO,
            "titulo": f"Caminhão de {regras.nome_do_dia(dia)}: "
                      f"{contar(len(precisam_ir), 'pedido', 'pedidos')} em aberto",
            "detalhe": f"Precisam ficar prontos até lá. Pedidos: {listar_pedidos(precisam_ir)}.",
            "pergunta": "o que precisa ficar pronto para o próximo caminhão?"})

    lista += por_motivo(pedidos, dia)
    # urgente primeiro, sem mudar o resto da ordem
    return sorted(lista, key=lambda item: item["nivel"] != URGENTE)


def responder(item, prazos, hoje):
    # as OPs por tras da prioridade. A pergunta e do programa: nao precisa do LLM
    filtro = perguntas.completar(item["pergunta"], perguntas.filtro_vazio(), hoje)
    return perguntas.aplicar(prazos, filtro)
