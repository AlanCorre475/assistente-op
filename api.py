# API do Assistente de OP: deixa outro programa consultar as ordens.
# As contas continuam no regras.py. Aqui so ficam os enderecos da API.

import datetime
import io
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, Field

import gerar_dados
import perguntas
import regras

DIAS_AVISO = 3

# valores aceitos nos filtros. Qualquer outro recebe o erro 422
Situacao = Literal["Atrasada", "Vence hoje", "Vence logo", "No prazo"]
Etapa = Literal["Produto final", "Montagem", "Colagem", "Cravamento", "Costura", "Corte"]
# o numero da OP tem 11 digitos: ordem (6) + item (2) + sequencia (3)
NumeroOP = Annotated[str, Path(pattern=r"^[0-9]{11}$")]

app = FastAPI(title="API do Assistente de OP")


class Pergunta(BaseModel):
    # o que o outro programa precisa mandar no POST
    texto: str = Field(min_length=3, max_length=200, examples=["Quais costuras estão atrasadas?"])


def carregar_ordens():
    # usa so dados inventados, criados com base na data de hoje
    agora = datetime.datetime.now()
    planilha = io.BytesIO(gerar_dados.gerar(agora))
    ops = regras.ler_planilha(planilha)
    return regras.verificar_prazos(ops, agora.date(), DIAS_AVISO)


@app.get("/saude")
def saude():
    # serve para saber se a API esta ligada
    return {"situacao": "funcionando"}


@app.get("/ordens")
def listar_ordens(situacao: Situacao = None, etapa: Etapa = None):
    ordens = carregar_ordens()
    if situacao:
        ordens = [op for op in ordens if op["situacao"] == situacao]
    if etapa:
        ordens = [op for op in ordens if op["etapa"] == etapa]
    return ordens


@app.get("/ordens/{numero}")
def buscar_ordem(numero: NumeroOP):
    for op in carregar_ordens():
        if op["numero"] == numero:
            return op
    raise HTTPException(404, "Ordem em aberto não encontrada. Confira o número.")


@app.post("/perguntas")
def perguntar(pergunta: Pergunta):
    # o LLM so transforma a pergunta em filtro. Quem procura as ordens e o codigo
    try:
        resposta = perguntas.perguntar_ao_modelo(pergunta.texto)
    except ConnectionError as erro:
        raise HTTPException(503, str(erro))

    filtro = perguntas.validar(resposta)
    if filtro["acoes"] or filtro["motivos"]:
        raise HTTPException(422, "A API não tem as anotações. Pergunte sobre etapa, prazo ou número.")
    entendido = perguntas.descrever(filtro)
    if not entendido:
        raise HTTPException(422, "Não entendi a pergunta. Tente citar a etapa ou o prazo.")

    ordens = perguntas.aplicar(carregar_ordens(), filtro)
    return {"entendido": entendido, "quantidade": len(ordens), "ordens": ordens}
