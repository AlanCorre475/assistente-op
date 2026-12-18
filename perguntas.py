# Perguntas em portugues sobre as OPs.
#
# O LLM so transforma a pergunta em filtro (JSON). Quem procura as OPs e este codigo.
# Assim o LLM nunca ve a planilha e nao tem como inventar um numero de OP.

import json
import os
import urllib.error
import urllib.request

import acoes
import regras

ENDERECO = os.environ.get("OLLAMA_ENDERECO", "http://localhost:11434")
MODELO = os.environ.get("OLLAMA_MODELO", "qwen2.5:1.5b")

ETAPAS = [regras.ETAPA_FINAL] + list(regras.ETAPAS.values())

# campo do filtro -> valores aceitos
LISTAS = {
    "etapas": ETAPAS,
    "situacoes": regras.SITUACOES,
    "acoes": acoes.TIPOS,
    "motivos": acoes.MOTIVOS}
NUMEROS = ["atraso_minimo", "vence_em_ate"]

# formato que o modelo e obrigado a seguir
FORMATO = {
    "type": "object",
    "properties": {
        **{campo: {"type": "array", "items": {"type": "string", "enum": valores}}
           for campo, valores in LISTAS.items()},
        **{campo: {"type": ["integer", "null"]} for campo in NUMEROS},
        "texto": {"type": "string"}},
    "required": list(LISTAS) + NUMEROS + ["texto"]}

INSTRUCOES = f"""Voce transforma perguntas sobre ordens de producao (OPs) em um filtro JSON.
Nao responda a pergunta. Preencha so o que a pergunta pede; o resto fica vazio ([] , null ou "").

Campos:
- etapas: {", ".join(ETAPAS)}
- situacoes: {", ".join(regras.SITUACOES)}
- acoes (o que o usuario ja fez na OP): {", ".join(acoes.TIPOS)}
- motivos (do atraso): {", ".join(acoes.MOTIVOS)}
- atraso_minimo: minimo de dias de atraso. "mais de 2 dias" = 3. "2 dias ou mais" = 2.
- vence_em_ate: vence de hoje ate N dias. "amanha" = 1. "esta semana" = 7.
- texto: numero de OP ou codigo de produto citado na pergunta."""

# exemplos mostrados ao modelo antes da pergunta
EXEMPLOS = [
    ("Quais OPs de costura estao atrasadas?",
     {"etapas": ["Costura"], "situacoes": ["Atrasada"]}),
    ("montagem com mais de 5 dias de atraso",
     {"etapas": ["Montagem"], "atraso_minimo": 6}),
    ("o que vence ate amanha?", {"vence_em_ate": 1}),
    ("quais eu ja cobrei por falta de material?",
     {"acoes": ["Cobrei a produção"], "motivos": ["Falta de material"]}),
    ("como esta a OP 90000101002?", {"texto": "90000101002"})]


def filtro_vazio():
    return {**{campo: [] for campo in LISTAS}, **{campo: None for campo in NUMEROS}, "texto": ""}


def montar_conversa(pergunta):
    conversa = [{"role": "system", "content": INSTRUCOES}]
    for exemplo, filtro in EXEMPLOS:
        conversa.append({"role": "user", "content": exemplo})
        resposta = json.dumps({**filtro_vazio(), **filtro}, ensure_ascii=False)
        conversa.append({"role": "assistant", "content": resposta})
    conversa.append({"role": "user", "content": pergunta})
    return conversa


def perguntar_ao_modelo(pergunta):
    # devolve o texto do modelo. ConnectionError = Ollama desligado ou sem o modelo
    pedido = urllib.request.Request(
        ENDERECO + "/api/chat",
        data=json.dumps({
            "model": MODELO,
            "messages": montar_conversa(pergunta),
            "format": FORMATO,
            "stream": False,
            "options": {"temperature": 0}}).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as resposta:
            return json.load(resposta)["message"]["content"]
    except urllib.error.HTTPError as erro:
        raise ConnectionError(
            f"O Ollama respondeu com erro {erro.code}. O modelo {MODELO} foi baixado? "
            f"Use: ollama pull {MODELO}") from erro
    except (urllib.error.URLError, TimeoutError) as erro:
        raise ConnectionError(
            "Não consegui falar com o Ollama. Ele está instalado e aberto?") from erro


def validar(texto):
    # nunca confia no modelo: so passa o que existe nas listas
    try:
        recebido = json.loads(texto)
    except json.JSONDecodeError:
        return filtro_vazio()
    if not isinstance(recebido, dict):
        return filtro_vazio()

    filtro = filtro_vazio()
    for campo, aceitos in LISTAS.items():
        valores = recebido.get(campo)
        if isinstance(valores, list):
            filtro[campo] = [valor for valor in aceitos if valor in valores]
    for campo in NUMEROS:
        valor = recebido.get(campo)
        # True e False contam como int no Python, por isso a segunda checagem
        if isinstance(valor, int) and not isinstance(valor, bool) and 0 <= valor <= 365:
            filtro[campo] = valor
    if isinstance(recebido.get("texto"), str):
        filtro["texto"] = recebido["texto"].strip()[:40]
    return filtro


def aplicar(ops, filtro):
    resultado = []
    for op in ops:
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
    return resultado


def descrever(filtro):
    # o filtro em portugues, para o usuario conferir se a pergunta foi entendida
    partes = []
    nomes = {"etapas": "etapa", "situacoes": "situação", "acoes": "o que fiz", "motivos": "motivo"}
    for campo, nome in nomes.items():
        if filtro[campo]:
            partes.append(f"{nome}: {' ou '.join(filtro[campo])}")
    if filtro["atraso_minimo"] is not None:
        partes.append(f"atraso de {max(1, filtro['atraso_minimo'])} dia(s) ou mais")
    if filtro["vence_em_ate"] is not None:
        partes.append(f"vence de hoje até {filtro['vence_em_ate']} dia(s)")
    if filtro["texto"]:
        partes.append(f"contém: {filtro['texto']}")
    return "; ".join(partes)
