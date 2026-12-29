# Agente para perguntas compostas: "por que o pedido 700123 atrasou e o que faço primeiro?"
#
# O LLM escolhe quais consultas fazer e quais detalhes mostrar. As consultas sao funcoes
# do regras.py e do prioridades.py, e so leem. Quem escreve cada frase da resposta e este
# codigo: o texto do LLM nunca e mostrado, entao ele nao tem como inventar numero ou motivo.

import json
import re
from collections import namedtuple

import perguntas
import prioridades
import regras

# quantas vezes o modelo pode pedir consultas antes de o codigo encerrar
MAX_RODADAS = 4
QUANTAS_PRIORIDADES = 3

# ops: a planilha inteira. prazos: so as abertas, com situacao e dias
Base = namedtuple("Base", "ops prazos hoje")

INSTRUCOES = """Voce ajuda o PCP de uma fabrica a entender atrasos e prioridades.
Use as ferramentas para buscar o que a pergunta pede. Se ela pede duas coisas, use duas ferramentas.
Use so numeros que estao na pergunta ou no resultado de uma ferramenta.
Quando ja tiver o que precisa, responda apenas: pronto."""

INSTRUCOES_ESCOLHA = """Escolha os detalhes que ajudam a responder a pergunta.
Devolva os codigos deles em "fatos". Se nenhum ajuda, devolva a lista vazia."""


# ---------------- CONSULTAS ----------------
# Cada uma devolve as frases principais (sempre aparecem), os detalhes
# (o modelo escolhe) e as OPs por tras delas.

def achado(principais, detalhes=(), ordens=()):
    return {"principais": list(principais), "detalhes": list(detalhes), "ordens": list(ordens)}


def tem_anotacoes(ops):
    # sem a coluna, o motivo e desconhecido. Isso e diferente de "sem motivo"
    return any("motivo_anotado" in op for op in ops)


def resumir_ops(ops, quantas=3):
    texto = ", ".join(
        f"{op['etapa']} (OP {op['numero']}, faltam {op['saldo']})" for op in ops[:quantas])
    return texto + (f" e mais {len(ops) - quantas}" if len(ops) > quantas else "")


def quem_segura(abertas):
    # as que ja podem ser feitas: nenhuma etapa anterior da mesma ordem esta aberta
    resultado = []
    for grupo in regras.agrupar(abertas).values():
        etapas = {op["etapa"] for op in grupo}
        resultado += [op for op in grupo
                      if not etapas & set(regras.FILHAS.get(op["etapa"], []))]
    return resultado


def escrever_prazo(nome, feminino, op):
    dia = f"{op.get('prazo') or op['entrega']:%d/%m}"
    atrasado = "atrasada" if feminino else "atrasado"
    quantos = prioridades.contar(abs(op["dias"]), "dia", "dias")
    if op["dias"] < 0:
        return f"{nome} está {quantos} {atrasado} (entrega em {dia})."
    if op["dias"] == 0:
        return f"{nome} vence hoje ({dia}): ainda não está {atrasado}."
    return f"{nome} vence em {quantos} ({dia}): não está {atrasado}."


def consultar_numero(base, numero):
    # numero de pedido (6), de ordem (6) ou de OP (11)
    campo, valor, nome = "pedido", numero, f"O pedido {numero}"
    todas = [op for op in base.ops if op["pedido"] == numero]
    if not todas:
        campo, valor = "ordem", numero[:6]
        nome = f"A ordem {valor}"
        todas = [op for op in base.ops if op["ordem"] == valor]
    if not todas:
        return achado([f"Não achei o número {numero} na planilha."])
    abertas = [op for op in base.prazos if op[campo] == valor]
    if not abertas:
        return achado([f"{nome} não tem OP em aberto: tudo já foi apontado. "
                       "A planilha não mostra se houve atraso."])

    pior = min(abertas, key=lambda op: op["dias"])
    principais = [escrever_prazo(nome, campo == "ordem", pior),
                  f"O que segura agora: {resumir_ops(quem_segura(abertas))}."]
    numeros = {op["numero"] for op in abertas}
    for op in regras.apontamentos_esquecidos(base.ops):
        if op["numero"] in numeros:
            principais.append(f"A OP {op['numero']} de {op['etapa']} pode ser só falta de apontar: "
                              "uma etapa seguinte já foi apontada.")
    motivos = sorted({op["motivo_anotado"] for op in abertas if op.get("motivo_anotado")})
    if motivos:
        principais.append(f"Motivo anotado: {', '.join(motivos)}.")
    elif pior["dias"] < 0 and tem_anotacoes(base.prazos):
        principais.append("Nenhum motivo foi anotado: pergunte à produção.")
    elif pior["dias"] < 0:
        principais.append(
            "Os motivos anotados não estão nesta consulta: confirme a causa com a produção.")

    detalhes = [f"Etapas em aberto: {', '.join(sorted({op['etapa'] for op in abertas}))}."]
    dia = regras.proximo_caminhao(base.hoje)
    if regras.para_o_caminhao(abertas, dia):
        detalhes.append(
            f"{nome} precisa ficar pronto até o caminhão de {regras.nome_do_dia(dia)}."
            if campo == "pedido" else
            f"{nome} é de um pedido que vai no caminhão de {regras.nome_do_dia(dia)}.")
    for op in regras.filhas_faltando(base.ops):
        if op["numero"] in numeros:
            detalhes.append(
                f"A OP {op['numero']} de {op['etapa']} não tem {op['falta']} na planilha.")
    return achado(principais, detalhes, abertas)


def ver_prioridades(base):
    lista = prioridades.listar(base.prazos, base.hoje)
    if not tem_anotacoes(base.prazos):
        lista = [item for item in lista if "sem motivo" not in item["titulo"]]
    if not lista:
        return achado(["Nenhum pedido precisa de atenção agora."])
    frases = [f"Prioridade {posicao} ({item['nivel'].lower()}): {item['titulo']}. {item['detalhe']}"
              for posicao, item in enumerate(lista[:QUANTAS_PRIORIDADES], start=1)]
    return achado(frases[:1], frases[1:])


def ver_caminhao(base):
    dia = regras.proximo_caminhao(base.hoje)
    ops = regras.para_o_caminhao(base.prazos, dia)
    nome = f"o caminhão de {regras.nome_do_dia(dia)}"
    if not ops:
        return achado([f"Nenhum pedido em aberto para {nome}."])
    pedidos = prioridades.numeros_dos_pedidos(ops)
    atrasados = prioridades.numeros_dos_pedidos([op for op in ops if op["dias"] < 0])
    detalhes = []
    if atrasados:
        quantos = prioridades.contar(len(atrasados), "já está atrasado", "já estão atrasados")
        detalhes.append(f"Deles, {quantos}: {prioridades.listar_pedidos(atrasados)}.")
    return achado(
        [f"Para {nome}: {prioridades.contar(len(pedidos), 'pedido', 'pedidos')} em aberto "
         f"({prioridades.listar_pedidos(pedidos)})."], detalhes, ops)


def buscar_ordens(base, etapas=(), situacoes=()):
    filtro = {**perguntas.filtro_vazio(), "etapas": list(etapas), "situacoes": list(situacoes)}
    ops = perguntas.aplicar(base.prazos, filtro)
    nome = perguntas.descrever(filtro)
    if not ops:
        return achado([f"Nenhuma OP em aberto com {nome}."])
    pior = min(ops, key=lambda op: op["dias"])
    pedido = f", do pedido {pior['pedido']}" if regras.eh_pedido(pior) else ""
    return achado(
        [f"Com {nome}: {prioridades.contar(len(ops), 'OP', 'OPs')} em aberto."],
        [escrever_prazo(f"A mais urgente é a OP {pior['numero']}{pedido}. Ela", True, pior)], ops)


def ver_apontamentos_esquecidos(base):
    esquecidas = regras.apontamentos_esquecidos(base.ops)
    if not esquecidas:
        return achado(["Não achei apontamento esquecido."])
    numeros = {op["numero"] for op in esquecidas}
    return achado(
        [f"Pode faltar só apontar {prioridades.contar(len(esquecidas), 'OP', 'OPs')}: "
         f"{resumir_ops(esquecidas)}. Uma etapa seguinte já foi apontada."],
        ordens=[op for op in base.prazos if op["numero"] in numeros])


def lista_de(valores):
    return {"type": "array", "items": {"type": "string", "enum": valores}}


FERRAMENTAS = {
    "consultar_numero": {
        "funcao": consultar_numero,
        "descricao": "Explica um pedido, ordem ou OP: se atrasou, que etapa segura e o motivo.",
        "campos": {"numero": {"type": "string", "description": "6 ou 11 digitos"}},
        "obrigatorios": ["numero"]},
    "ver_prioridades": {
        "funcao": ver_prioridades,
        "descricao": "Diz o que fazer primeiro: os pedidos mais urgentes da fabrica.",
        "campos": {}, "obrigatorios": []},
    "ver_caminhao": {
        "funcao": ver_caminhao,
        "descricao": "Diz quais pedidos precisam ficar prontos para o proximo caminhao.",
        "campos": {}, "obrigatorios": []},
    "buscar_ordens": {
        "funcao": buscar_ordens,
        "descricao": "Conta as OPs abertas de uma etapa ou situacao, sem precisar de numero.",
        "campos": {"etapas": lista_de(perguntas.ETAPAS), "situacoes": lista_de(regras.SITUACOES)},
        "obrigatorios": []},
    "ver_apontamentos_esquecidos": {
        "funcao": ver_apontamentos_esquecidos,
        "descricao": "Acha OPs que continuam abertas no sistema mas ja devem estar prontas.",
        "campos": {}, "obrigatorios": []}}


def descrever_ferramentas():
    # o formato que o Ollama espera em "tools"
    return [{"type": "function", "function": {
        "name": nome, "description": f["descricao"],
        "parameters": {"type": "object", "properties": f["campos"],
                       "required": f["obrigatorios"]}}} for nome, f in FERRAMENTAS.items()]


# ---------------- VALIDACAO ----------------

def validar_chamada(chamada, pergunta, vistos):
    # nunca confia no modelo. Devolve (nome, argumentos, "") ou (None, None, problema)
    # vistos: numeros que estao na pergunta ou em alguma consulta
    funcao = chamada.get("function") if isinstance(chamada, dict) else None
    nome = funcao.get("name") if isinstance(funcao, dict) else None
    if not isinstance(nome, str) or nome not in FERRAMENTAS:
        return None, None, "essa ferramenta não existe"
    recebidos = funcao.get("arguments")
    recebidos = recebidos if isinstance(recebidos, dict) else {}

    if nome == "consultar_numero":
        numero = str(recebidos.get("numero", "")).strip()
        if numero not in vistos:
            return None, None, "esse número não está na pergunta nem nas consultas"
        return nome, {"numero": numero}, ""
    if nome == "buscar_ordens":
        # a mesma validacao e o mesmo filtro contra invencoes das perguntas simples
        filtro = perguntas.validar(json.dumps(recebidos))
        perguntas.tirar_inventados(pergunta, perguntas.corrigir(pergunta), filtro)
        argumentos = {c: filtro[c] for c in ("etapas", "situacoes") if filtro[c]}
        if not argumentos:
            return None, None, "use uma etapa ou situação que esteja na pergunta"
        return nome, argumentos, ""
    return nome, {}, ""


def consultas_certas(pergunta):
    # o que a pergunta pede com palavra certa: e feito mesmo que o modelo esqueca
    texto = perguntas.corrigir(pergunta)
    numeros = perguntas.achar_numeros(texto)
    certas = [("consultar_numero", {"numero": numero}) for numero in numeros]
    # "entre o 700110 e o 700122, qual primeiro?" compara os dois, nao a fabrica toda
    if re.search(perguntas.PEDE_PRIORIDADE, texto) and len(numeros) < 2:
        certas.append(("ver_prioridades", {}))
    if "caminhao" in texto:
        certas.append(("ver_caminhao", {}))
    return certas


# ---------------- CONVERSA COM O MODELO ----------------

def consultar(consultas, nome, argumentos, quem, base):
    resultado = FERRAMENTAS[nome]["funcao"](base, **argumentos)
    consultas.append(
        {"ferramenta": nome, "argumentos": argumentos, "quem": quem, "achado": resultado})
    return " ".join(resultado["principais"] + resultado["detalhes"])


def ja_feita(consultas, nome, argumentos):
    return any((c["ferramenta"], c["argumentos"]) == (nome, argumentos) for c in consultas)


def investigar(pergunta, base):
    # o modelo pede consultas ate parar ou ate o limite de rodadas
    conversa = [{"role": "system", "content": INSTRUCOES}, {"role": "user", "content": pergunta}]
    vistos = set(perguntas.achar_numeros(pergunta))
    consultas = []
    for _ in range(MAX_RODADAS):
        mensagem = perguntas.conversar(conversa, tools=descrever_ferramentas())
        chamadas = mensagem.get("tool_calls")
        if not isinstance(chamadas, list) or not chamadas:
            break
        conversa.append({"role": "assistant", "content": "", "tool_calls": chamadas})
        for chamada in chamadas:
            nome, argumentos, problema = validar_chamada(chamada, pergunta, vistos)
            if problema:
                texto = f"Recusado: {problema}."
            elif ja_feita(consultas, nome, argumentos):
                texto = "Essa consulta já foi feita."
            else:
                texto = consultar(consultas, nome, argumentos, "modelo", base)
                vistos.update(perguntas.achar_numeros(texto))
            conversa.append({"role": "tool", "tool_name": nome or "", "content": texto})
    return consultas


def escolher_detalhes(pergunta, detalhes):
    # o modelo devolve so os codigos (F1, F2...). Codigo que nao existe e descartado
    if not detalhes:
        return []
    codigos = {f"F{i}": frase for i, frase in enumerate(detalhes, start=1)}
    formato = {"type": "object", "required": ["fatos"], "properties": {
        "fatos": {"type": "array", "items": {"type": "string", "enum": list(codigos)}}}}
    lista = "\n".join(f"{codigo}: {frase}" for codigo, frase in codigos.items())
    mensagem = perguntas.conversar(
        [{"role": "system", "content": INSTRUCOES_ESCOLHA},
         {"role": "user", "content": f"Pergunta: {pergunta}\n\nDetalhes:\n{lista}"}],
        format=formato)
    try:
        escolhidos = json.loads(mensagem.get("content") or "")["fatos"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return detalhes
    if not isinstance(escolhidos, list):
        return detalhes
    validos = [frase for codigo, frase in codigos.items() if codigo in escolhidos]
    # se o modelo so devolveu codigo inventado, melhor mostrar tudo
    return validos if validos or not escolhidos else detalhes


def descrever(consultas):
    # em portugues, para a pessoa conferir se a pergunta foi entendida
    nomes = {"ver_prioridades": "prioridades", "ver_caminhao": "próximo caminhão",
             "ver_apontamentos_esquecidos": "apontamentos esquecidos"}
    partes = []
    for consulta in consultas:
        argumentos = consulta["argumentos"]
        if consulta["ferramenta"] == "consultar_numero":
            partes.append(f"número {argumentos['numero']}")
        elif consulta["ferramenta"] == "buscar_ordens":
            partes.append(perguntas.descrever({**perguntas.filtro_vazio(), **argumentos}))
        else:
            partes.append(nomes[consulta["ferramenta"]])
    return "; ".join(partes)


def responder(pergunta, ops, prazos, hoje):
    # None = nada foi consultado, entao nao ha o que responder
    base = Base(ops, prazos, hoje)
    consultas = investigar(pergunta, base)
    for nome, argumentos in consultas_certas(pergunta):
        if not ja_feita(consultas, nome, argumentos):
            consultar(consultas, nome, argumentos, "codigo", base)
    if not consultas:
        return None

    detalhes = list(dict.fromkeys(f for c in consultas for f in c["achado"]["detalhes"]))
    escolhidos = escolher_detalhes(pergunta, detalhes)
    frases = []
    for consulta in consultas:
        frases += consulta["achado"]["principais"]
        frases += [f for f in consulta["achado"]["detalhes"] if f in escolhidos]
    # sem repetir a OP que veio em duas consultas
    ordens = {op["numero"]: op for c in consultas for op in c["achado"]["ordens"]}
    return {
        "entendido": descrever(consultas),
        "resposta": " ".join(frases),
        "consultas": [{c: consulta[c] for c in ("ferramenta", "argumentos", "quem")}
                      for consulta in consultas],
        "quantidade": len(ordens),
        "ordens": list(ordens.values())}
