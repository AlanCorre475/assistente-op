# Mede quantas perguntas o modelo entende certo. Precisa do Ollama aberto.
# Para comparar modelos no PowerShell: $env:OLLAMA_MODELO = "outro"; py avaliar.py
# Estas perguntas nao aparecem nos exemplos mostrados ao modelo.

import datetime
import time

import acoes
import perguntas
import regras

HOJE = datetime.date.today()
CAMINHAO = regras.proximo_caminhao(HOJE)

CASOS = [
    ("quais OPs de corte estão atrasadas?", {"etapas": ["Corte"], "situacoes": ["Atrasada"]}),
    ("me mostra tudo da colagem", {"etapas": ["Colagem"]}),
    ("o que vence hoje?", {"situacoes": ["Vence hoje"]}),
    ("costura ou corte que vence em até 3 dias",
     {"etapas": ["Costura", "Corte"], "vence_em_ate": 3}),
    ("OPs com mais de 3 dias de atraso", {"atraso_minimo": 4}),
    ("cravamento atrasado 2 dias ou mais", {"etapas": ["Cravamento"], "atraso_minimo": 2}),
    ("quais eu marquei como excluída?", {"acoes": ["Excluída"]}),
    ("quais já foram finalizadas?", {"acoes": ["Finalizada"]}),
    ("onde mudei a data?", {"acoes": ["Data alterada"]}),
    ("atrasos por máquina parada", {"motivos": ["Máquina parada"]}),
    ("quais esqueceram de apontar na montagem?",
     {"etapas": ["Produto final"], "motivos": ["Esqueceu de apontar"]}),
    ("procura o produto ZZA-BBB-10", {"texto": "ZZA-BBB-10"}),
    ("como está a ordem 900015?", {"texto": "900015"}),
    ("produto final que está no prazo",
     {"etapas": ["Produto final"], "situacoes": ["No prazo"]})]

# Perguntas do dia a dia do PCP. Vieram depois, por isso tem uma nota separada
CASOS_PCP = [
    ("quais pedidos estão atrasados?", {"destino": "Pedido", "situacoes": ["Atrasada"]}),
    ("por que os pedidos estão atrasados?", {"destino": "Pedido", "situacoes": ["Atrasada"]}),
    ("como está o pedido 700123 e o que falta para fechar?",
     {"destino": "Pedido", "pedido": "700123"}),
    ("tem pedido parado na costura?", {"destino": "Pedido", "etapas": ["Costura"]}),
    ("quais ordens são de estoque?", {"destino": "Estoque"}),
    ("o que precisa ficar pronto para o próximo caminhão?",
     {"destino": "Pedido", "caminhao": CAMINHAO}),
    ("o que ficou de fora do último caminhão?",
     {"destino": "Pedido", "caminhao": regras.ultimo_caminhao(HOJE)}),
    ("quais pedidos estão parados por falta de chassi?",
     {"destino": "Pedido", "motivos": ["Falta de chassi"]}),
    ("tem alguma OP esperando tecido?", {"motivos": ["Falta de tecido"]}),
    ("quais pedidos atrasaram por falta de material?",
     {"destino": "Pedido", "situacoes": ["Atrasada"], "motivos": acoes.FALTAS}),
    ("o que atrasou na costura por máquina parada?",
     {"etapas": ["Costura"], "situacoes": ["Atrasada"], "motivos": ["Máquina parada"]}),
    ("onde foi erro de cadastro?", {"motivos": ["Erro de cadastro"]}),
    ("o que está no prazo na colagem?", {"etapas": ["Colagem"], "situacoes": ["No prazo"]}),
    ("o que a costura tem para hoje?", {"etapas": ["Costura"], "situacoes": ["Vence hoje"]}),
    ("corte e costura atrasados",
     {"etapas": ["Costura", "Corte"], "situacoes": ["Atrasada"]}),
    ("o que falta cravar?", {"etapas": ["Cravamento"]}),
    ("quais eu cobrei e continuam atrasadas?",
     {"acoes": ["Cobrei a produção"], "situacoes": ["Atrasada"]}),
    ("na montagem, quais tiveram a data alterada?",
     {"etapas": ["Produto final"], "acoes": ["Data alterada"]}),
    ("procura o produto ZZB-CCC-20", {"texto": "ZZB-CCC-20"})]


def igual(recebido, esperado):
    # "atrasada" e "1 dia ou mais de atraso" querem dizer a mesma coisa
    recebido, esperado = dict(recebido), {**perguntas.filtro_vazio(), **esperado}
    for filtro in (recebido, esperado):
        if filtro["atraso_minimo"] is not None:
            filtro["atraso_minimo"] = max(1, filtro["atraso_minimo"])
            filtro["situacoes"] = [s for s in filtro["situacoes"] if s != "Atrasada"]
        elif filtro["situacoes"] == ["Atrasada"]:
            filtro["atraso_minimo"], filtro["situacoes"] = 1, []
        if filtro["situacoes"] == ["Vence hoje"] and filtro["vence_em_ate"] in (None, 0):
            filtro["vence_em_ate"], filtro["situacoes"] = 0, []
    return recebido == esperado


def medir(nome, casos):
    print(f"--- {nome}")
    certas = 0
    inicio = time.time()
    for pergunta, esperado in casos:
        recebido = perguntas.entender(pergunta, HOJE)
        acertou = igual(recebido, esperado)
        certas += acertou
        print("OK  " if acertou else "ERRO", pergunta)
        if not acertou:
            print("     entendeu:", perguntas.descrever(recebido) or "nada")
    segundos = (time.time() - inicio) / len(casos)
    so_codigo = sum(
        igual(perguntas.completar(p, perguntas.filtro_vazio(), HOJE), e) for p, e in casos)
    print(f"Sem o LLM, so com o codigo: {so_codigo} de {len(casos)}")
    print(f"{perguntas.MODELO}: {certas} de {len(casos)} certas, {segundos:.1f} s por pergunta")


def main():
    medir("As 14 de antes", CASOS)
    medir("Do dia a dia do PCP", CASOS_PCP)


if __name__ == "__main__":
    main()
