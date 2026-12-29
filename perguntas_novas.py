# Perguntas para medir o assistente, escritas ANTES de olhar as regras do perguntas.py.
# Nao ajuste o codigo olhando os erros daqui: se fizer isso, a nota deixa de valer
# e e preciso escrever outras perguntas.

import datetime

import regras

HOJE = datetime.date.today()

ETAPA_E_PRAZO = [
    ("tem coisa vencida no corte?", {"etapas": ["Corte"], "situacoes": ["Atrasada"]}),
    ("a colagem está devendo alguma OP?", {"etapas": ["Colagem"], "situacoes": ["Atrasada"]}),
    ("lista o que passou do prazo no cravamento",
     {"etapas": ["Cravamento"], "situacoes": ["Atrasada"]}),
    ("me dá só as OPs da costureira", {"etapas": ["Costura"]}),
    ("o que tem pra cortar?", {"etapas": ["Corte"]}),
    ("o que tem que sair hoje da montagem?",
     {"etapas": ["Produto final"], "situacoes": ["Vence hoje"]}),
    ("quais vencem até amanhã?", {"vence_em_ate": 1}),
    ("OPs de colagem com entrega nos próximos 5 dias",
     {"etapas": ["Colagem"], "vence_em_ate": 5}),
    ("atraso de uma semana ou mais", {"atraso_minimo": 7}),
    ("costura parada há mais de 10 dias além do prazo",
     {"etapas": ["Costura"], "atraso_minimo": 11}),
    ("corte com pelo menos 4 dias de atraso", {"etapas": ["Corte"], "atraso_minimo": 4}),
    ("o que ainda está dentro do prazo?", {"situacoes": ["No prazo"]}),
    ("cravamento e colagem que estão em dia",
     {"etapas": ["Cravamento", "Colagem"], "situacoes": ["No prazo"]}),
    ("mostra tudo que está atrazado na custura",
     {"etapas": ["Costura"], "situacoes": ["Atrasada"]})]

PEDIDO_E_CAMINHAO = [
    ("tem pedido de cliente vencendo hoje?",
     {"destino": "Pedido", "situacoes": ["Vence hoje"]}),
    ("o que é só para repor estoque?", {"destino": "Estoque"}),
    ("estoque atrasado no corte",
     {"destino": "Estoque", "etapas": ["Corte"], "situacoes": ["Atrasada"]}),
    ("situação do pedido 700142", {"destino": "Pedido", "pedido": "700142"}),
    ("o 700118 já foi costurado?",
     {"destino": "Pedido", "pedido": "700118", "etapas": ["Costura"]}),
    ("o que vai no próximo caminhão?",
     {"destino": "Pedido", "caminhao": regras.proximo_caminhao(HOJE)}),
    ("o que ainda falta costurar para o próximo caminhão?",
     {"destino": "Pedido", "etapas": ["Costura"], "caminhao": regras.proximo_caminhao(HOJE)}),
    ("quais pedidos perderam o último caminhão?",
     {"destino": "Pedido", "caminhao": regras.ultimo_caminhao(HOJE)}),
    ("pedidos com mais de 5 dias de atraso", {"destino": "Pedido", "atraso_minimo": 6})]

MOTIVO_E_ACAO = [
    ("quem está sem espuma?", {"motivos": ["Falta de espuma"]}),
    ("o rodízio não chegou para quais ordens?", {"motivos": ["Falta de rodízio ou sapata"]}),
    ("faltou gente na costura, quais OPs?",
     {"etapas": ["Costura"], "motivos": ["Falta de pessoal"]}),
    ("quais pararam porque a máquina quebrou?", {"motivos": ["Máquina parada"]}),
    ("onde o cliente trocou o pedido depois?", {"motivos": ["Cliente mudou o pedido"]}),
    ("quais foram feitas mas ninguém apontou?", {"motivos": ["Esqueceu de apontar"]}),
    ("perdeu peça em quais OPs do corte?",
     {"etapas": ["Corte"], "motivos": ["Perda na produção"]}),
    ("quais atrasadas estão sem motivo?", {"situacoes": ["Atrasada"], "sem_motivo": True}),
    ("quais OPs eu já cobrei?", {"acoes": ["Cobrei a produção"]}),
    ("o que eu excluí na colagem?", {"etapas": ["Colagem"], "acoes": ["Excluída"]}),
    ("me lembra em quais eu troquei a data", {"acoes": ["Data alterada"]})]

BUSCA_E_FORA = [
    ("cadê a OP 900027?", {"texto": "900027"}),
    ("acha pra mim o XPT-DDD-45", {"texto": "XPT-DDD-45"}),
    ("tem ZZC-AAA-33 na costura?", {"texto": "ZZC-AAA-33", "etapas": ["Costura"]}),
    # fora do assunto: o certo e nao inventar filtro nenhum
    ("bom dia, tudo bem?", {}),
    ("quem ganhou o jogo ontem?", {}),
    ("qual o telefone do fornecedor?", {})]

GRUPOS = {
    "Etapa e prazo": ETAPA_E_PRAZO,
    "Pedido e caminhão": PEDIDO_E_CAMINHAO,
    "Motivo e ação": MOTIVO_E_ACAO,
    "Busca e fora do assunto": BUSCA_E_FORA}
