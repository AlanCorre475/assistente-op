# Mede quantas perguntas o modelo entende certo. Precisa do Ollama aberto.
# Para comparar modelos no PowerShell: $env:OLLAMA_MODELO = "outro"; py avaliar.py
# Estas perguntas nao aparecem nos exemplos mostrados ao modelo.

import datetime
import io
import time

import acoes
import agente
import gerar_dados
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

# Perguntas compostas: o que se mede e quais consultas o modelo pede ao agente.
# So vale se forem exatamente estas: consulta a mais tambem e erro
CASOS_COMPOSTOS = [
    ("por que o pedido 700123 atrasou e o que faço primeiro?",
     [("consultar_numero", {"numero": "700123"}), ("ver_prioridades", {})]),
    ("explica o atraso do pedido 700108 e o que mais vai no próximo caminhão",
     [("consultar_numero", {"numero": "700108"}), ("ver_caminhao", {})]),
    ("entre os pedidos 700114 e 700129, qual eu faço primeiro?",
     [("consultar_numero", {"numero": "700114"}), ("consultar_numero", {"numero": "700129"})]),
    ("por que a ordem 900015 ainda não saiu?", [("consultar_numero", {"numero": "900015"})]),
    ("o que ataco primeiro para não perder o caminhão?",
     [("ver_prioridades", {}), ("ver_caminhao", {})]),
    ("por que a colagem continua aberta se a cadeira já saiu?",
     [("ver_apontamentos_esquecidos", {})]),
    ("explica por que o sistema ainda mostra OP de coisa que já terminou",
     [("ver_apontamentos_esquecidos", {})]),
    ("a costura está atrasada: quantas são e o que faço primeiro?",
     [("buscar_ordens", {"etapas": ["Costura"], "situacoes": ["Atrasada"]}),
      ("ver_prioridades", {})]),
    ("por que tem tanto corte vencido, e o que ainda precisa ir no caminhão?",
     [("buscar_ordens", {"etapas": ["Corte"], "situacoes": ["Atrasada"]}),
      ("ver_caminhao", {})])]

# Escritas depois do agente pronto e medidas uma vez, sem mexer nele por causa delas:
# mostram melhor o acerto com pergunta nova
CASOS_COMPOSTOS_NOVOS = [
    ("me explica o que aconteceu com o pedido 700156",
     [("consultar_numero", {"numero": "700156"})]),
    ("por que o pedido 700165 está travado e ele entra no caminhão?",
     [("consultar_numero", {"numero": "700165"}), ("ver_caminhao", {})]),
    ("cheguei agora na fábrica, por onde começo?", [("ver_prioridades", {})]),
    ("por que tem ordem pronta que ninguém deu baixa?", [("ver_apontamentos_esquecidos", {})]),
    ("a cadeira foi entregue, por que a OP não fechou?", [("ver_apontamentos_esquecidos", {})]),
    ("quem está pior, o pedido 700199 ou o pedido 700154?",
     [("consultar_numero", {"numero": "700199"}), ("consultar_numero", {"numero": "700154"})]),
    ("por que o cravamento vive atrasado?",
     [("buscar_ordens", {"etapas": ["Cravamento"], "situacoes": ["Atrasada"]})]),
    ("explica a OP 90010801002 e me diz a prioridade do dia",
     [("consultar_numero", {"numero": "90010801002"}), ("ver_prioridades", {})])]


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


def igual_composta(recebidas, esperadas):
    # a ordem das consultas nao importa
    return (len(recebidas) == len(esperadas)
            and all(consulta in recebidas for consulta in esperadas))


def com_o_codigo(pergunta, consultas):
    # o que a pessoa recebe: o codigo completa o que o modelo esqueceu
    certas = agente.consultas_certas(pergunta)
    return consultas + [consulta for consulta in certas if consulta not in consultas]


def consultas_do_modelo(pergunta):
    # so o que o modelo pediu e passou na validacao, sem a ajuda do codigo
    agora = datetime.datetime.combine(HOJE, datetime.time(8))
    ops = regras.ler_planilha(io.BytesIO(gerar_dados.gerar(agora)))
    base = agente.Base(ops, regras.verificar_prazos(ops, HOJE, 3), HOJE)
    return [(c["ferramenta"], c["argumentos"]) for c in agente.investigar(pergunta, base)]


def medir_compostas(nome, casos):
    print(f"--- {nome}")
    certas = juntos = 0
    inicio = time.time()
    for pergunta, esperadas in casos:
        recebidas = consultas_do_modelo(pergunta)
        acertou = igual_composta(recebidas, esperadas)
        certas += acertou
        juntos += igual_composta(com_o_codigo(pergunta, recebidas), esperadas)
        print("OK  " if acertou else "ERRO", pergunta)
        if not acertou:
            print("     consultou:", recebidas or "nada")
    segundos = (time.time() - inicio) / len(casos)
    so_codigo = sum(igual_composta(agente.consultas_certas(p), e) for p, e in casos)
    print(f"Sem o LLM, so com o codigo: {so_codigo} de {len(casos)}")
    print(f"O modelo com o codigo: {juntos} de {len(casos)}")
    print(f"{perguntas.MODELO}: {certas} de {len(casos)} certas, "
          f"{segundos:.1f} s por pergunta")


def main():
    medir("As 14 de antes", CASOS)
    medir("Do dia a dia do PCP", CASOS_PCP)
    medir_compostas("Compostas (agente)", CASOS_COMPOSTOS)
    medir_compostas("Compostas novas (agente)", CASOS_COMPOSTOS_NOVOS)


if __name__ == "__main__":
    main()
