# Mede quantas perguntas o modelo entende certo. Precisa do Ollama aberto.
# Para comparar modelos no PowerShell: $env:OLLAMA_MODELO = "outro"; py avaliar.py
# Estas perguntas nao aparecem nos exemplos mostrados ao modelo.

import time

import perguntas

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
     {"etapas": ["Montagem"], "motivos": ["Esqueceu de apontar"]}),
    ("procura o produto ZZA-BBB-10", {"texto": "ZZA-BBB-10"}),
    ("como está a ordem 900015?", {"texto": "900015"}),
    ("produto final que está no prazo",
     {"etapas": ["Produto final"], "situacoes": ["No prazo"]})]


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


def main():
    certas = 0
    inicio = time.time()
    for pergunta, esperado in CASOS:
        recebido = perguntas.validar(perguntas.perguntar_ao_modelo(pergunta))
        acertou = igual(recebido, esperado)
        certas += acertou
        print("OK  " if acertou else "ERRO", pergunta)
        if not acertou:
            print("     entendeu:", perguntas.descrever(recebido) or "nada")
    segundos = (time.time() - inicio) / len(CASOS)
    print(f"{perguntas.MODELO}: {certas} de {len(CASOS)} certas, {segundos:.1f} s por pergunta")


if __name__ == "__main__":
    main()
