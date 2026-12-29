# API do Assistente de OP: deixa outro programa consultar as ordens.
# As contas continuam no regras.py. Aqui so ficam os enderecos da API.

import datetime
import io
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

import agente
import gerar_dados
import perguntas
import regras

DIAS_AVISO = 3

# valores aceitos nos filtros. Qualquer outro recebe o erro 422
Situacao = Literal["Atrasada", "Vence hoje", "Vence logo", "No prazo"]
Destino = Literal["Pedido", "Estoque"]
Etapa = Literal["Produto final", "Colagem", "Cravamento", "Costura", "Corte"]
# o numero da OP tem 11 digitos: ordem (6) + item (2) + sequencia (3)
NumeroOP = Annotated[str, Path(pattern=r"^[0-9]{11}$")]

app = FastAPI(title="API do Assistente de OP")


class Pergunta(BaseModel):
    # o que o outro programa precisa mandar no POST
    model_config = ConfigDict(str_strip_whitespace=True)
    texto: str = Field(min_length=3, max_length=200, examples=["Quais costuras estão atrasadas?"])


def ler_dados():
    # usa so dados inventados, criados com base na data de hoje.
    # devolve (todas as OPs, so as abertas com o prazo conferido, a data de hoje)
    agora = datetime.datetime.now()
    planilha = io.BytesIO(gerar_dados.gerar(agora))
    ops = regras.ler_planilha(planilha)
    return ops, regras.verificar_prazos(ops, agora.date(), DIAS_AVISO), agora.date()


def carregar_ordens():
    return ler_dados()[1]


@app.get("/saude")
def saude():
    # serve para saber se a API esta ligada
    return {"situacao": "funcionando"}


@app.get("/ordens")
def listar_ordens(situacao: Situacao = None, etapa: Etapa = None, destino: Destino = None):
    ordens = carregar_ordens()
    if situacao:
        ordens = [op for op in ordens if op["situacao"] == situacao]
    if etapa:
        ordens = [op for op in ordens if op["etapa"] == etapa]
    if destino == "Pedido":
        ordens = [op for op in ordens if regras.eh_pedido(op)]
    if destino == "Estoque":
        ordens = [op for op in ordens if op["pedido"] == "Estoque"]
    return ordens


@app.get("/ordens/{numero}")
def buscar_ordem(numero: NumeroOP):
    for op in carregar_ordens():
        if op["numero"] == numero:
            return op
    raise HTTPException(404, "Ordem em aberto não encontrada. Confira o número.")


def recusar_anotacoes(filtro):
    if filtro["acoes"] or filtro["motivos"] or filtro["sem_motivo"]:
        raise HTTPException(422, "A API não tem as anotações. Pergunte sobre etapa, prazo ou número.")


@app.post("/perguntas")
def perguntar(pergunta: Pergunta):
    # pergunta simples: o LLM so transforma em filtro, e o codigo procura as ordens.
    # pergunta composta ("por que atrasou e o que faço primeiro?"): vai para o agente
    hoje = datetime.date.today()
    try:
        if perguntas.eh_composta(pergunta.texto):
            recusar_anotacoes(
                perguntas.completar(pergunta.texto, perguntas.filtro_vazio(), hoje))
            resposta = agente.responder(pergunta.texto, *ler_dados())
            if resposta:
                # as frases separadas sao para a tela
                del resposta["frases"]
                return resposta
        filtro = perguntas.entender(pergunta.texto, hoje)
    except ConnectionError as erro:
        raise HTTPException(503, str(erro))

    recusar_anotacoes(filtro)
    entendido = perguntas.descrever(filtro)
    if not entendido:
        raise HTTPException(422, "Não entendi a pergunta. Tente citar a etapa ou o prazo.")

    ordens = perguntas.aplicar(carregar_ordens(), filtro)
    return {"entendido": entendido, "quantidade": len(ordens), "ordens": ordens}
