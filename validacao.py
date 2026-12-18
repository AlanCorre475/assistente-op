# Confere o que foi digitado antes de salvar, para uma data ou situacao
# errada nao esconder uma OP atrasada.

import acoes
import regras

DIAS_LONGE = 60


def problema_na_data(op, data_nova, hoje):
    # devolve o motivo para nao aceitar a data, ou vazio se ela serve
    if data_nova < hoje:
        return f"a data {data_nova:%d/%m/%Y} já passou"
    if data_nova == op["entrega"]:
        return f"{data_nova:%d/%m/%Y} é a mesma data que já está no sistema"
    return ""


def aviso_de_data_longe(data_nova, hoje):
    dias = (data_nova - hoje).days
    if dias > DIAS_LONGE:
        return f"a data {data_nova:%d/%m/%Y} está longe, daqui a {dias} dias. Confira o ano"
    return ""


def revisar_data(op, tipo, data_nova, salva, hoje):
    # salva: a nova data que ja estava gravada.
    # devolve (data para gravar, problema, aviso)
    if data_nova and tipo and tipo != acoes.DATA_ALTERADA:
        return None, (
            f"a nova data {data_nova:%d/%m/%Y} não ficou salva, porque só vale com "
            f"\"{acoes.DATA_ALTERADA}\" em O que fiz"), ""
    # a data gravada antes pode ter vencido depois: so confere quando ela muda
    if not data_nova or data_nova == salva:
        return data_nova, "", ""
    problema = problema_na_data(op, data_nova, hoje)
    if problema:
        return salva, f"{problema}. Não salvei essa data", ""
    return data_nova, "", aviso_de_data_longe(data_nova, hoje)


def problema_na_situacao(nova, calculada):
    # SITUACOES vai da mais urgente para a menos urgente
    if regras.SITUACOES.index(nova) > regras.SITUACOES.index(calculada):
        return (
            f"pelo prazo ela está \"{calculada}\", então não dá para trocar para "
            f"\"{nova}\". Informe a nova data")
    return ""
