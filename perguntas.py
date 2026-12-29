# Perguntas em portugues sobre as OPs.
#
# O LLM so transforma a pergunta em filtro (JSON). Quem procura as OPs e este codigo.
# Assim o LLM nunca ve a planilha e nao tem como inventar um numero de OP.
# O que tem palavra certa (pedido, estoque, caminhao, chassi...) nem passa pelo LLM:
# a funcao completar procura a palavra na pergunta.

import difflib
import json
import os
import re
import unicodedata
import urllib.error
import urllib.request

import acoes
import regras

ENDERECO = os.environ.get("OLLAMA_ENDERECO", "http://localhost:11434")
MODELO = os.environ.get("OLLAMA_MODELO", "qwen2.5:1.5b")
# o modelo pequeno as vezes repete sem parar. As respostas certas sao bem menores que isto
MAX_PALAVRAS = 400

ETAPAS = list(regras.ETAPAS.values())

# campo do filtro -> valores aceitos
LISTAS = {
    "etapas": ETAPAS,
    "situacoes": regras.SITUACOES,
    "acoes": acoes.TIPOS,
    "motivos": acoes.MOTIVOS}
NUMEROS = ["atraso_minimo", "vence_em_ate"]
# campos que o LLM preenche. Os outros sao do codigo
LISTAS_MODELO = ["etapas", "situacoes", "acoes"]

# motivo -> palavras que indicam esse motivo, sem acento e no singular
PALAVRAS_MOTIVO = {
    "Falta de chassi": ["chassi"],
    "Falta de tecido": ["tecido", "rolo", "revestimento"],
    "Falta de espuma": ["espuma"],
    "Falta de base": ["base"],
    "Falta de rodízio ou sapata": ["rodizio", "sapata"],
    "Falta de mecanismo": ["mecanismo"],
    "Falta de braço": ["braco"],
    "Falta de madeira": ["madeira"],
    "Falta de porca-garra ou grampo": ["porca", "grampo"],
    "Falta de linha ou zíper": ["linha", "ziper", "velcro"],
    "Falta de capa do encosto": ["capa"],
    "Falta de pessoal": ["pessoal", "gente", "funcionario"],
    "Máquina parada": ["maquina"],
    "Etapa anterior atrasada": ["anterior"],
    "Perda na produção": ["perda"],
    "Esqueceu de apontar": ["esqueceu", "esqueceram", "esquecida"],
    "Erro de cadastro": ["cadastro"],
    "Pedido extra ou aumento": ["extra", "aumento", "aumentou"],
    "Passou outro pedido na frente": ["frente"],
    "Cliente mudou o pedido": ["mudou", "trocou"]}
# "espuma" sozinha pode ser so o assunto. Com uma destas, e falta de espuma
PALAVRAS_FALTA = ["falta", "faltando", "faltou", "sem", "esperando", "aguardando",
                  "parado", "parada", "travado", "travada", "acabou"]
# O LLM as vezes inventa um filtro que ninguem pediu. Cada valor so e aceito
# se a pergunta tiver uma palavra que combina com ele
COMBINA = {
    "Produto final": r"\b(mont|produtos? fina|cadeira)",
    "Colagem": r"\b(cola|espuma)",
    "Cravamento": r"\bcrav",
    "Costura": r"\bcostur",
    "Corte": r"\bcort",
    "Atrasada": r"\b(atras|vencid|venceu|passou)",
    "Vence hoje": r"\bhoje",
    "Vence logo": r"\b(venc|logo|proxim)",
    "No prazo": r"\b(prazo|em dia)",
    "Excluída": r"\b(exclu|cancel|apag)",
    "Finalizada": r"\b(finaliz|termin|encerr)",
    "Data alterada": r"\b(data|mud|alter|adi)",
    "Cobrei a produção": r"\bcobr",
    "Outra": r"\boutr"}
# numero de dias escrito na pergunta. "700123" e pedido, nao dias
TEM_DIAS = r"\b(\d{1,3}|um|uma|dois|duas|tres|quatro|cinco|dez|amanha|semana|mes)\b"
# Estas palavras nao deixam duvida: o codigo preenche mesmo que o LLM esqueca
CERTEZA = {
    "etapas": {
        "Produto final": r"\b(mont|produtos? fina)",
        "Colagem": r"\bcola",
        "Cravamento": r"\bcrav",
        "Costura": r"\bcostur",
        "Corte": r"\bcort"},
    "situacoes": {
        "Atrasada": r"\b(atrasad|atrasou|atrasaram|(em|com) atraso|vencid)",
        "Vence hoje": r"\bhoje",
        "No prazo": r"\bno prazo"},
    "acoes": {
        "Excluída": r"\bexclu",
        "Finalizada": r"\bfinaliz",
        "Cobrei a produção": r"\bcobr"}}
# pergunta composta: pede explicacao ou o que fazer primeiro. Vai para o agente.py
PEDE_EXPLICACAO = r"\b(por ?que|expli(ca|que|car))\b"
PEDE_PRIORIDADE = (r"\b(primeiro|prioridades?|priorizar|por onde (eu )?comec"
                   r"|o que (eu )?(faco|fazer|ataco|resolvo))")
# "por que o ceu e azul?" pede explicacao, mas nao e sobre as OPs
ASSUNTO = (r"\b(ops?\b|orde[mn]|pedido|atras|vencid|estoque|caminhao|cost|cort|cola|crav"
           r"|mont|produ[cz]|apont|\d{6}\b|\d{11}\b)")
# palavras que o programa conhece, para corrigir erro de digitacao
CONHECIDAS = [
    "pedido", "estoque", "caminhao", "proximo", "ultimo", "motivo", "prazo", "atraso",
    "atrasada", "atrasado", "atrasou", "atrasaram", "vencida", "vencido", "falta", "faltando",
    "costura", "corte", "colagem", "cravamento", "montagem", "chassi", "tecido", "espuma",
    "rodizio", "mecanismo", "madeira", "maquina", "parada", "parado", "excluida",
    "finalizada", "cobrei", "material", "componente", "cadastro"]

# formato que o modelo e obrigado a seguir
FORMATO = {
    "type": "object",
    "properties": {
        **{campo: {"type": "array", "items": {"type": "string", "enum": LISTAS[campo]}}
           for campo in LISTAS_MODELO},
        **{campo: {"type": ["integer", "null"]} for campo in NUMEROS},
        "texto": {"type": "string"}},
    "required": LISTAS_MODELO + NUMEROS + ["texto"]}

INSTRUCOES = f"""Voce transforma perguntas sobre ordens de producao (OPs) em um filtro JSON.
Nao responda a pergunta. Preencha so o que a pergunta pede; o resto fica vazio ([] , null ou "").

Campos:
- etapas: {", ".join(ETAPAS)}
- situacoes: {", ".join(regras.SITUACOES)}
- acoes (o que o usuario ja fez na OP): {", ".join(acoes.TIPOS)}
- atraso_minimo: minimo de dias de atraso. "mais de 2 dias" = 3. "2 dias ou mais" = 2.
- vence_em_ate: vence de hoje ate N dias. "amanha" = 1. "esta semana" = 7.
- "montagem" e o mesmo que Produto final.
- texto: numero de OP ou codigo de produto citado na pergunta."""

# exemplos mostrados ao modelo antes da pergunta
EXEMPLOS = [
    ("Quais OPs de costura estao atrasadas?",
     {"etapas": ["Costura"], "situacoes": ["Atrasada"]}),
    ("montagem com mais de 5 dias de atraso",
     {"etapas": ["Produto final"], "atraso_minimo": 6}),
    ("o que vence ate amanha?", {"vence_em_ate": 1}),
    ("quais eu ja cobrei?", {"acoes": ["Cobrei a produção"]}),
    ("como esta a OP 90000101002?", {"texto": "90000101002"})]


def filtro_vazio():
    # destino: "Pedido" ou "Estoque". caminhao: o dia em que ele sai
    # limite: quantas mostrar em "as 5 mais atrasadas"
    return {**{campo: [] for campo in LISTAS}, **{campo: None for campo in NUMEROS},
            "texto": "", "destino": "", "pedido": "", "caminhao": None,
            "sem_motivo": False, "limite": None}


def montar_conversa(pergunta):
    conversa = [{"role": "system", "content": INSTRUCOES}]
    for exemplo, filtro in EXEMPLOS:
        conversa.append({"role": "user", "content": exemplo})
        completo = {**filtro_vazio(), **filtro}
        resposta = json.dumps({campo: completo[campo] for campo in FORMATO["required"]},
                              ensure_ascii=False)
        conversa.append({"role": "assistant", "content": resposta})
    conversa.append({"role": "user", "content": pergunta})
    return conversa


def conversar(mensagens, **opcoes):
    # devolve a mensagem do modelo. opcoes: "format", o JSON Schema da resposta.
    # ConnectionError = Ollama desligado ou sem o modelo
    pedido = urllib.request.Request(
        ENDERECO + "/api/chat",
        data=json.dumps({
            "model": MODELO,
            "messages": mensagens,
            "stream": False,
            "options": {"temperature": 0, "num_predict": MAX_PALAVRAS},
            **opcoes}).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as resposta:
            return json.load(resposta)["message"]
    except urllib.error.HTTPError as erro:
        raise ConnectionError(
            f"O Ollama respondeu com erro {erro.code}. O modelo {MODELO} foi baixado? "
            f"Use: ollama pull {MODELO}") from erro
    except (urllib.error.URLError, TimeoutError) as erro:
        raise ConnectionError(
            "Não consegui falar com o Ollama. Ele está instalado e aberto?") from erro


def perguntar_ao_modelo(pergunta):
    # devolve o filtro em texto, do jeito que o modelo escreveu
    return conversar(montar_conversa(pergunta), format=FORMATO)["content"]


def validar(texto):
    # nunca confia no modelo: so passa o que existe nas listas
    try:
        recebido = json.loads(texto)
    except json.JSONDecodeError:
        return filtro_vazio()
    if not isinstance(recebido, dict):
        return filtro_vazio()

    filtro = filtro_vazio()
    for campo in LISTAS_MODELO:
        valores = recebido.get(campo)
        if isinstance(valores, list):
            filtro[campo] = [valor for valor in LISTAS[campo] if valor in valores]
    for campo in NUMEROS:
        valor = recebido.get(campo)
        # True e False contam como int no Python, por isso a segunda checagem
        if isinstance(valor, int) and not isinstance(valor, bool) and 0 <= valor <= 365:
            filtro[campo] = valor
    if isinstance(recebido.get("texto"), str):
        filtro["texto"] = recebido["texto"].strip()[:40]
    return filtro


def tirar_acentos(pergunta):
    texto = unicodedata.normalize("NFD", pergunta.lower())
    return "".join(letra for letra in texto if not unicodedata.combining(letra))


def separar_palavras(pergunta):
    # "Está sem rodízios?" -> ["esta", "sem", "rodizios"]
    return re.findall(r"[a-z0-9]+", tirar_acentos(pergunta))


def tirar_inventados(pergunta, texto, filtro):
    # tira do filtro o que o LLM colocou sem estar na pergunta
    for campo in LISTAS_MODELO:
        filtro[campo] = [v for v in filtro[campo] if re.search(COMBINA[v], texto)]
    tem_dias = re.search(TEM_DIAS, texto)
    if not tem_dias or not re.search(COMBINA["Atrasada"], texto):
        filtro["atraso_minimo"] = None
    if not tem_dias:
        filtro["vence_em_ate"] = None
    # codigo de produto e numero de OP sempre tem numero
    procurado = filtro["texto"]
    if procurado.lower() not in pergunta.lower() or not re.search(r"\d", procurado):
        filtro["texto"] = ""


def tem_palavra(palavras, procuradas):
    return any(p in palavras or p + "s" in palavras for p in procuradas)


def achar_motivos(palavras):
    falta = tem_palavra(palavras, PALAVRAS_FALTA)
    motivos = []
    for motivo, procuradas in PALAVRAS_MOTIVO.items():
        if motivo.startswith("Falta") and not falta:
            continue
        if tem_palavra(palavras, procuradas):
            motivos.append(motivo)
    # "falta de material" sem dizer qual: vale qualquer componente
    if falta and not motivos and tem_palavra(palavras, ["material", "materiais", "componente"]):
        return ["Falta de outro material"] if "outro" in palavras else list(acoes.FALTAS)
    return motivos


def corrigir(pergunta):
    # "pedidos atrazados " -> "pedidos atrasados". So mexe em palavra parecida com as conhecidas
    palavras = []
    for palavra in tirar_acentos(pergunta).split():
        limpa = palavra.strip(".,;:!?()\"'")
        conhecida = limpa in CONHECIDAS or limpa.rstrip("s") in CONHECIDAS
        if len(limpa) >= 5 and limpa.isalpha() and not conhecida:
            parecidas = difflib.get_close_matches(
                limpa, CONHECIDAS + [p + "s" for p in CONHECIDAS], n=1, cutoff=0.88)
            if parecidas:
                limpa = parecidas[0]
        palavras.append(limpa)
    return " ".join(palavras)


def achar_numeros(texto):
    # numeros de pedido ou ordem (6 digitos) e de OP (11), sem repetir
    return list(dict.fromkeys(re.findall(r"\b(?:\d{11}|\d{6})\b", texto)))


def eh_composta(pergunta):
    # um filtro nao responde "por que atrasou" nem "o que faco primeiro"
    texto = corrigir(pergunta)
    if re.search(PEDE_PRIORIDADE, texto):
        return True
    if re.search(PEDE_EXPLICACAO, texto) and re.search(ASSUNTO, texto):
        return True
    return "pedido" in texto and len(achar_numeros(texto)) > 1


def achar_dias(texto):
    # "mais de 3 dias" = 4. "3 dias ou mais" = 3. Sem numero de dias = None
    achou = re.search(r"\b(\d{1,3}) dias?\b", texto)
    if not achou:
        return None
    return int(achou.group(1)) + (1 if "mais de " + achou.group() in texto else 0)


def completar(pergunta, filtro, hoje):
    # confere o que o LLM entendeu e preenche o que da para saber pela palavra
    texto = corrigir(pergunta)
    palavras = separar_palavras(texto)
    filtro = dict(filtro)
    tirar_inventados(pergunta, texto, filtro)
    filtro["motivos"] = achar_motivos(palavras)
    filtro["sem_motivo"] = "sem motivo" in texto

    for campo in ("etapas", "acoes"):
        certas = [v for v, padrao in CERTEZA[campo].items() if re.search(padrao, texto)]
        filtro[campo] = [v for v in LISTAS[campo] if v in certas + filtro[campo]]

    # quantas: "as 5 mais atrasadas" ou "o pedido mais atrasado"
    mais = re.search(r"\b(?:(\d{1,2}) )?(?:\w+ )?mais (atrasad|urgente|critic)", texto)
    if mais:
        filtro["limite"] = int(mais.group(1) or 1)
        filtro["situacoes"] = ["Atrasada"]
        filtro["atraso_minimo"] = None

    dias = achar_dias(texto)
    if dias is not None and re.search(r"\batras", texto):
        filtro["atraso_minimo"], filtro["vence_em_ate"] = dias, None
    elif dias is not None and "mais de" not in texto:
        filtro["vence_em_ate"], filtro["atraso_minimo"] = dias, None

    if tem_palavra(palavras, ["pedido"]):
        filtro["destino"] = "Pedido"
        numeros = [p for p in palavras if p.isdigit() and len(p) == 6]
        if numeros:
            filtro["pedido"] = numeros[0]
            # o LLM costuma copiar o numero para o texto, que procura na OP
            if numeros[0] in filtro["texto"]:
                filtro["texto"] = ""
    elif "estoque" in palavras:
        filtro["destino"] = "Estoque"

    if "caminhao" in palavras:
        filtro["destino"] = "Pedido"
        if "ultimo" in palavras:
            filtro["caminhao"] = regras.ultimo_caminhao(hoje)
        else:
            filtro["caminhao"] = regras.proximo_caminhao(hoje)

    sem_prazo = filtro["atraso_minimo"] is None and filtro["vence_em_ate"] is None
    if sem_prazo:
        # "etapa anterior atrasada" e um motivo, nao a situacao da OP
        sem_o_motivo = texto.replace("anterior atrasada", "anterior")
        certas = [v for v, padrao in CERTEZA["situacoes"].items()
                  if re.search(padrao, sem_o_motivo)]
        if re.search(r"\bnao (esta|estao|foi|foram) atrasad", texto):
            certas = ["Vence hoje", "Vence logo", "No prazo"]
            filtro["situacoes"] = []
        filtro["situacoes"] = [
            v for v in regras.SITUACOES if v in certas + filtro["situacoes"]]
    return filtro


def entender(pergunta, hoje):
    # o caminho inteiro: LLM, conferencia e palavras certas
    return completar(pergunta, validar(perguntar_ao_modelo(pergunta)), hoje)


def aplicar(ops, filtro):
    # o motivo anotado em uma OP vale para o pedido inteiro
    com_motivo = {op["pedido"] for op in ops if op.get("motivo_anotado") and regras.eh_pedido(op)}
    resultado = []
    for op in ops:
        if filtro["destino"] == "Pedido" and not regras.eh_pedido(op):
            continue
        if filtro["destino"] == "Estoque" and op.get("pedido") != "Estoque":
            continue
        if filtro["sem_motivo"] and (op.get("motivo_anotado") or op.get("pedido") in com_motivo):
            continue
        if filtro["pedido"] and op.get("pedido") != filtro["pedido"]:
            continue
        if filtro["caminhao"] and (op.get("prazo") or op["entrega"]) > filtro["caminhao"]:
            continue
        if filtro["etapas"] and op["etapa"] not in filtro["etapas"]:
            continue
        if filtro["situacoes"] and op["situacao"] not in filtro["situacoes"]:
            continue
        if filtro["acoes"] and op.get("tipo") not in filtro["acoes"]:
            continue
        if filtro["motivos"] and op.get("motivo_anotado") not in filtro["motivos"]:
            continue
        if filtro["atraso_minimo"] is not None and -op["dias"] < max(1, filtro["atraso_minimo"]):
            continue
        if filtro["vence_em_ate"] is not None and not 0 <= op["dias"] <= filtro["vence_em_ate"]:
            continue
        procurado = filtro["texto"].upper()
        if procurado and procurado not in op["numero"] and procurado not in op["produto"].upper():
            continue
        resultado.append(op)
    if filtro["limite"]:
        resultado = sorted(resultado, key=lambda op: op["dias"])[:filtro["limite"]]
    return resultado


def descrever(filtro):
    # o filtro em portugues, para o usuario conferir se a pergunta foi entendida
    partes = []
    if filtro["pedido"]:
        partes.append(f"pedido {filtro['pedido']}")
    elif filtro["destino"]:
        partes.append("só pedidos" if filtro["destino"] == "Pedido" else "só estoque")
    if filtro["caminhao"]:
        partes.append(f"entrega até o caminhão de {regras.nome_do_dia(filtro['caminhao'])}")
    nomes = {"etapas": "etapa", "situacoes": "situação", "acoes": "o que fiz", "motivos": "motivo"}
    for campo, nome in nomes.items():
        if campo == "motivos" and filtro[campo] == acoes.FALTAS:
            partes.append("motivo: falta de qualquer material")
        elif filtro[campo]:
            partes.append(f"{nome}: {' ou '.join(filtro[campo])}")
    if filtro["atraso_minimo"] is not None:
        partes.append(f"atraso de {max(1, filtro['atraso_minimo'])} dia(s) ou mais")
    if filtro["vence_em_ate"] is not None:
        partes.append(f"vence de hoje até {filtro['vence_em_ate']} dia(s)")
    if filtro["sem_motivo"]:
        partes.append("sem motivo anotado")
    if filtro["limite"]:
        partes.append("a mais atrasada" if filtro["limite"] == 1
                      else f"as {filtro['limite']} mais atrasadas")
    if filtro["texto"]:
        partes.append(f"contém: {filtro['texto']}")
    return "; ".join(partes)
