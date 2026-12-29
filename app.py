# Tela do Assistente de OP. Para abrir: dois cliques no iniciar.bat
# So le a planilha: nao altera nada no sistema nem no arquivo.

import datetime
import io

import pandas as pd
import streamlit as st

import acoes
import agente
import estilo
import gerar_dados
import imprimir
import perguntas
import prioridades
import questionario
import regras
import validacao
import visitante

st.set_page_config(page_title="Assistente de OP", page_icon="🪑", layout="wide")
st.html(estilo.CSS)

NOMES = {
    "numero": "OP",
    "pedido": "Pedido",
    "motivo_anotado": "Motivo do atraso",
    "observacao": "Observação",
    "produto": "Produto",
    "etapa": "Etapa",
    "quantidade": "Quantidade",
    "produzido": "Produzido",
    "saldo": "Saldo",
    "emissao": "Emissão",
    "entrega": "Entrega",
    "dias": "Dias",
    "situacao": "Situação",
    "motivo": "Por que desconfiar",
    "falta": "Falta",
    "acao": "Conferência"}

# colunas da resposta de uma pergunta
CAMPOS_RESPOSTA = [
    "situacao", "numero", "pedido", "produto", "etapa", "saldo", "entrega", "dias",
    "motivo_anotado", "observacao"]

CORES = {
    "Atrasada": "background-color: #F8D0D0",
    "Vence hoje": "background-color: #FFD9B0",
    "Vence logo": "background-color: #FFF3BF"}

# excluida e finalizada pintam a linha inteira
CORES_MARCA = {
    acoes.EXCLUIDA: "background-color: #D5D5D5; color: #7A7A7A",
    acoes.FINALIZADA: "background-color: #CDEBD0; color: #1E6B2B"}
SIMBOLOS = {acoes.EXCLUIDA: "❌ Excluída", acoes.FINALIZADA: "✅ Finalizada"}


def mostrar_tabela(lista, campos):
    tabela = pd.DataFrame(lista)[campos].rename(columns=NOMES)
    if "situacao" in campos:
        tabela = tabela.style.map(lambda valor: CORES.get(valor, ""), subset=["Situação"])
    st.dataframe(
        tabela, hide_index=True, width="stretch",
        column_config={
            "Emissão": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Entrega": st.column_config.DateColumn(format="DD/MM/YYYY")})


def dia_de_hoje():
    # vale o dia real, ou o da tela se voce colocou um dia mais para frente
    return max(hoje, datetime.date.today())


def problema_na_acao(tipo, data_nova, observacao, lista):
    # devolve o que falta corrigir, ou vazio se estiver tudo certo
    if tipo == acoes.DATA_ALTERADA:
        if not data_nova:
            return "informe a nova data"
        for op in lista:
            problema = validacao.problema_na_data(op, data_nova, dia_de_hoje())
            if problema:
                return f"OP {op['numero']}: {problema}"
    if tipo == acoes.OUTRA and not observacao.strip():
        return "escreva na observação o que foi feito"
    return ""


def terminar_de_salvar(quantidade):
    st.session_state["aviso"] = (
        f"{quantidade} OP(s) anotada(s). Confiro na próxima planilha.")
    # o numero muda depois de salvar, para os campos voltarem vazios
    st.session_state["vez"] += 1
    st.rerun()


def montar_tabela(lista, campos):
    # as colunas laranja ja vem preenchidas com o que foi salvo antes
    tabela = pd.DataFrame(lista)[campos].rename(columns=NOMES)
    em_aberto = acoes.todas_em_aberto()
    salvas = [em_aberto.get(op["numero"]) for op in lista]
    # as anotacoes ficam logo depois do numero da OP e do pedido
    inicio = 3 if "pedido" in campos else 2
    tabela.insert(inicio, "O que fiz", pd.Series(
        [a["tipo"] if a else None for a in salvas], dtype="object"))
    tabela.insert(inicio + 1, "Nova data", pd.to_datetime(pd.Series(
        [a["data_nova"] if a else None for a in salvas], dtype="object")))
    tabela.insert(inicio + 2, "Motivo do atraso", pd.Series(
        [(a["motivo"] or None) if a else None for a in salvas], dtype="object"))
    tabela.insert(inicio + 3, "Observação", [a["observacao"] if a else "" for a in salvas])
    return tabela


def salvar_tabela(nome, chave, lista, data_planilha):
    # roda sozinha a cada mudanca na tabela
    guardada = st.session_state[f"tabela_{nome}"]
    for posicao, mudancas in st.session_state[chave]["edited_rows"].items():
        posicao = int(posicao)
        # so grava a linha que mudou agora, nao as que ja foram gravadas
        if guardada["gravadas"].get(posicao) == mudancas:
            continue
        op = lista[posicao]
        antes = guardada["gravadas"].get(posicao, {})
        linha = {**guardada["tabela"].iloc[posicao].to_dict(), **mudancas}
        tipo = None if pd.isna(linha["O que fiz"]) else linha["O que fiz"]
        data_nova = None
        if not pd.isna(linha["Nova data"]):
            data_nova = pd.Timestamp(linha["Nova data"]).date()
        observacao = "" if pd.isna(linha["Observação"]) else str(linha["Observação"])
        motivo = "" if pd.isna(linha["Motivo do atraso"]) else linha["Motivo do atraso"]
        salva = acoes.em_aberto(op["numero"])
        data_nova, problema, aviso = validacao.revisar_data(
            op, tipo, data_nova, salva["data_nova"] if salva else None, dia_de_hoje())
        acoes.salvar_da_tabela(
            op, tipo, data_nova, observacao, data_planilha, datetime.datetime.now(), motivo)
        if mudancas.get("Nova data") != antes.get("Nova data"):
            if not problema:
                # a data nova manda: a situacao volta a ser calculada
                acoes.apagar_situacao(op["numero"])
        elif mudancas.get("Situação") and mudancas["Situação"] != antes.get("Situação"):
            errada = validacao.problema_na_situacao(mudancas["Situação"], op["calculada"])
            if errada:
                problema = errada
            else:
                acoes.salvar_situacao(
                    op["numero"], mudancas["Situação"], op["calculada"],
                    datetime.datetime.now())
            guardada["chave"] = None
            st.session_state[f"versao_{nome}"] += 1
        guardada["gravadas"][posicao] = dict(mudancas)
        if problema or aviso:
            st.session_state.setdefault("alertas", []).append(
                f"OP {op['numero']}: {problema or aviso}.")
        if problema:
            # remonta para a tela voltar a mostrar o que esta gravado
            guardada["chave"] = None
            st.session_state[f"versao_{nome}"] += 1
        else:
            st.session_state["salvo"] = f"OP {op['numero']} salva"
        if not tipo and (data_nova or motivo or observacao.strip()):
            # o tipo foi preenchido pelo programa: remonta para aparecer
            guardada["chave"] = None
            st.session_state[f"versao_{nome}"] += 1
    # a mesma OP pode estar na outra tabela, que precisa ser remontada
    for outra in ("prazos", "esquecidas"):
        if outra != nome:
            st.session_state[f"versao_{outra}"] = st.session_state.get(f"versao_{outra}", 0) + 1


def tabela_com_acao(lista, campos, nome):
    # tabela em que da para escolher a acao direto na linha da OP
    st.caption(
        "Para anotar: dois cliques na coluna laranja **O que fiz** e escolha a opção. "
        "**Salva sozinho.** Para desfazer, deixe as colunas laranja em branco. "
        "❌ Excluída e ✅ Finalizada ficam marcadas até uma planilha nova conferir.")
    if "situacao" in campos:
        st.caption(
            "A **Situação** muda sozinha quando você informa a nova data. Na mão, só dá para "
            "deixar mais urgente: vale até o prazo mudar ou entrar uma planilha mais nova.")

    # a chave muda se a lista de OPs mudar, para a acao nunca cair na OP errada
    linhas = tuple(
        (op["numero"], op["saldo"], op["entrega"], op.get("situacao"), op["marca"])
        for op in lista)
    versao = st.session_state.setdefault(f"versao_{nome}", 0)
    chave = f"{nome}_{st.session_state['vez']}_{versao}_{hash((linhas, data_planilha))}"
    guardada = st.session_state.get(f"tabela_{nome}")
    if not guardada or guardada["chave"] != chave:
        # enquanto a chave for a mesma a tabela nao e remontada, para a tela nao pular
        guardada = {"chave": chave, "tabela": montar_tabela(lista, campos), "gravadas": {}}
        st.session_state[f"tabela_{nome}"] = guardada

    tabela = guardada["tabela"]
    livres = ["Situação", "O que fiz", "Nova data", "Motivo do atraso", "Observação"]

    def pintar(linha):
        # coluna editavel nao aceita cor, entao a situacao aparece no numero da OP
        op = lista[linha.name]
        if op["marca"]:
            return [CORES_MARCA[op["marca"]]] * len(linha)
        cor = CORES.get(op.get("situacao"), "")
        return [cor if coluna == "OP" else "" for coluna in linha.index]

    st.data_editor(
        tabela.style.apply(pintar, axis=1), height=560, hide_index=True, width="stretch", key=chave, num_rows="fixed",
        on_change=salvar_tabela, args=(nome, chave, lista, data_planilha),
        disabled=[coluna for coluna in tabela.columns if coluna not in livres],
        column_config={
            "Situação": st.column_config.SelectboxColumn(
                "🟠 Situação", options=regras.SITUACOES, required=True),
            "O que fiz": st.column_config.SelectboxColumn(
                "🟠 O que fiz", options=acoes.TIPOS,
                format_func=lambda tipo: SIMBOLOS.get(tipo, tipo)),
            "Motivo do atraso": st.column_config.SelectboxColumn(
                "🟠 Motivo do atraso", options=acoes.MOTIVOS),
            "Nova data": st.column_config.DateColumn("🟠 Nova data", format="DD/MM/YYYY"),
            "Observação": st.column_config.TextColumn("🟠 Observação"),
            "Emissão": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Entrega": st.column_config.DateColumn(format="DD/MM/YYYY")})


def escolher_visiveis(lista, mostrar):
    # a OP que muda de situacao continua na tela ate o filtro mudar: se a linha
    # sumisse na hora, o proximo clique cairia na OP errada
    filtro = (tuple(mostrar), tuple(escolhidas), data_planilha, hoje, dias_aviso)
    if st.session_state.get("filtro_visivel") != filtro:
        st.session_state["filtro_visivel"] = filtro
        st.session_state["visiveis"] = set()
    numeros = st.session_state["visiveis"]
    numeros.update(
        op["numero"] for op in lista if not mostrar or op["situacao"] in mostrar)
    return [op for op in lista if op["numero"] in numeros]


def botao_imprimir(lista, campos, mostrar):
    # no papel sai so o que esta na situacao escolhida agora
    lista = [op for op in lista if not mostrar or op["situacao"] in mostrar]
    # agrupa por situacao; excluidas e finalizadas vao para o fim
    lista.sort(key=lambda op: (bool(op["marca"]), regras.SITUACOES.index(op["situacao"])))
    esquerda, direita = st.columns([1, 2], vertical_alignment="center")
    com_anotacoes = direita.checkbox(
        "Imprimir também minhas anotações", value=True,
        help="Desmarque para a letra sair maior ou se a folha vai para outras pessoas.")
    titulo = f"OPs em {hoje:%d/%m/%Y}: {', '.join(mostrar) or 'todas as situações'}"
    if escolhidas:
        titulo += f" | {', '.join(escolhidas)}"
    titulo += f" | {len(lista)} OP(s)"

    if not lista:
        return
    tabela = montar_tabela(lista, campos)
    if not com_anotacoes:
        tabela = tabela.drop(columns=[
            "O que fiz", "Nova data", "Motivo do atraso", "Observação", "Conferência"])
    esquerda.download_button(
        f"Baixar Excel para imprimir ({len(lista)} OPs)",
        imprimir.gerar(tabela, [op["marca"] for op in lista], titulo),
        file_name=f"ops_{hoje:%Y-%m-%d}.xlsx", type="primary",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# guarda poucas planilhas: na demonstracao cada visitante cria uma
@st.cache_data(show_spinner="Lendo a planilha...", max_entries=20)
def carregar(conteudo):
    ops = regras.ler_planilha(io.BytesIO(conteudo))
    return ops, regras.ler_data_planilha(io.BytesIO(conteudo))


def usar_dados_inventados():
    agora = datetime.datetime.now()
    conteudo = gerar_dados.gerar(agora)
    acoes.guardar_planilha(conteudo)
    exemplos = gerar_dados.escolher_exemplos(regras.ler_planilha(io.BytesIO(conteudo)))
    acoes.anotar_exemplos(exemplos, agora)
    st.rerun()


def responder_pergunta(pergunta):
    # devolve (filtro, resposta do agente ou None, aviso de que o LLM nao respondeu).
    # A pergunta composta vai para o agente. Se ela fala de motivo ou anotacao, e uma
    # lista de OPs, e o filtro responde melhor
    so_palavras = perguntas.completar(pergunta, perguntas.filtro_vazio(), hoje)
    composta = perguntas.eh_composta(pergunta) and not (
        so_palavras["motivos"] or so_palavras["acoes"] or so_palavras["sem_motivo"])
    try:
        if not visitante.tem_modelo():
            raise ConnectionError("Esta demonstração roda sem o LLM.")
        resposta = agente.responder(pergunta, ops, sem_marca, hoje) if composta else None
        filtro = so_palavras if resposta else perguntas.entender(pergunta, hoje)
        return filtro, resposta, ""
    except ConnectionError as erro:
        # sem o LLM ainda da para responder o que tem palavra certa
        resposta = (agente.responder(pergunta, ops, sem_marca, hoje, com_modelo=False)
                    if composta else None)
        return so_palavras, resposta, str(erro)


def retrato_dos_dados():
    # se algo daqui muda, a resposta escrita pelo agente ficou velha
    return hoje, dias_aviso, data_planilha, sorted(
        (op["numero"], op["dias"], op["marca"], op["motivo_anotado"]) for op in abertas)


# ---------------- ESCOLHA DA PLANILHA ----------------

st.html(estilo.faixa("Assistente de OP", "O que está atrasado, por quê, e o que olhar primeiro."))

if visitante.em_demonstracao():
    # ninguem envia planilha de verdade para a internet
    arquivo = None
    st.info(
        "**Demonstração com dados inventados.** Pode mexer à vontade: o que você anotar "
        "só aparece para você e some quando você fechar ou recarregar a página.")
    if st.sidebar.button("Recomeçar do zero"):
        visitante.recomecar()
        usar_dados_inventados()
    if acoes.ler_planilha_guardada() is None:
        usar_dados_inventados()
else:
    arquivo = st.sidebar.file_uploader("Planilha de OPs do sistema (.xlsx)", type="xlsx")
conteudo = arquivo.getvalue() if arquivo else acoes.ler_planilha_guardada()
if conteudo is None:
    st.info("Escolha ao lado a planilha de OPs, ou teste com dados inventados.")
    if st.button("Usar dados inventados", type="primary"):
        usar_dados_inventados()
    st.stop()
if arquivo is None and not visitante.em_demonstracao():
    st.sidebar.caption("Usando a última planilha que você abriu. Para atualizar, escolha outra.")
    if st.sidebar.button("Trocar por dados inventados"):
        usar_dados_inventados()

try:
    ops, data_planilha = carregar(conteudo)
except Exception as erro:
    st.error(f"Não consegui ler esta planilha. {erro}")
    st.stop()

if not ops:
    st.warning("A planilha não tem nenhuma OP.")
    st.stop()

if arquivo:
    acoes.guardar_planilha(conteudo)

# ---------------- FILTROS ----------------

hoje = st.sidebar.date_input("Data de hoje", datetime.date.today(), format="DD/MM/YYYY")
dias_aviso = st.sidebar.number_input("Avisar quantos dias antes", 1, 30, 3)
etapas = sorted({op["etapa"] for op in ops})
escolhidas = st.sidebar.multiselect("Etapa", etapas, placeholder="Todas")


def filtrar(lista):
    return [op for op in lista if not escolhidas or op["etapa"] in escolhidas]


abertas = regras.verificar_prazos(ops, hoje, dias_aviso)
prazos = filtrar(abertas)
esquecidas = filtrar(regras.apontamentos_esquecidos(ops))
sem_filha = filtrar(regras.filhas_faltando(ops))
duplicadas = regras.possiveis_duplicadas(ops)

inicio = min(op["emissao"] for op in ops)
fim = max(op["emissao"] for op in ops)
gerada = f"Planilha gerada em {data_planilha:%d/%m/%Y às %H:%M}. " if data_planilha else ""
st.caption(
    f"{gerada}{len(ops)} linhas lidas, emitidas de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}. "
    "OPs abertas antes desse período não aparecem aqui.")

# ---------------- CONFERENCIA DAS ACOES ----------------

vez = st.session_state.setdefault("vez", 0)
if "aviso" in st.session_state:
    st.success(st.session_state.pop("aviso"))
if "salvo" in st.session_state:
    st.toast(st.session_state.pop("salvo"), icon="✅")
for alerta in st.session_state.pop("alertas", []):
    # fica na tela ate voce fechar
    st.toast(alerta, icon="⚠️", duration="infinite")

minhas_acoes = acoes.conferir_todas(ops, data_planilha)
ultimas = acoes.ultima_de_cada_op(minhas_acoes)
acoes.ajustar_situacoes(abertas, ultimas, data_planilha, hoje, dias_aviso)

for op in abertas + esquecidas + sem_filha:
    acao = ultimas.get(op["numero"])
    # enquanto so espera a nova planilha nao ha o que mostrar
    conferida = acao and acao["resultado"] not in (acoes.AGUARDANDO, acoes.FALTA_DATA)
    op["acao"] = f"{acao['tipo']} - {acao['resultado']}" if conferida else ""
    op["marca"] = acoes.marca(acao)
    op["motivo_anotado"] = op["observacao"] = ""
    if acao:
        op["tipo"] = acao["tipo"]
        op["motivo_anotado"] = acao["motivo"]
        op["observacao"] = acao["observacao"]

# as demarcadas saem da contagem na hora, mas so vao para o fim quando a pagina
# e aberta: se a linha pulasse, o proximo clique cairia na OP errada
if st.session_state.get("ordem_de") != data_planilha or "no_fim" not in st.session_state:
    st.session_state["ordem_de"] = data_planilha
    st.session_state["no_fim"] = {a["numero"] for a in ultimas.values() if acoes.marca(a)}
no_fim = st.session_state["no_fim"]
prazos.sort(key=lambda op: op["numero"] in no_fim)
esquecidas.sort(key=lambda op: op["numero"] in no_fim)
pendentes = [op for op in prazos if not op["marca"]]
esquecidas_pendentes = [op for op in esquecidas if not op["marca"]]

sem_data = [a["numero"] for a in ultimas.values() if a["resultado"] == acoes.FALTA_DATA]

if data_planilha:
    desta = data_planilha.isoformat(timespec="seconds")
    confirmadas = [a["tipo"] for a in minhas_acoes if a["confirmada_em"] == desta]
    if confirmadas:
        resumo = ", ".join(
            f"{confirmadas.count(tipo)} {tipo}" for tipo in acoes.TIPOS if tipo in confirmadas)
        st.success(f"Esta planilha confirmou {len(confirmadas)} ação(ões) sua(s): {resumo}.")

nao_feitas = [a for a in ultimas.values() if a["resultado"] == acoes.NAO_FEITA]
if nao_feitas:
    linhas = [
        f"- **{a['numero']}** ({a['produto']}): você anotou **{a['tipo']}** em "
        f"{a['registrada_em']:%d/%m às %H:%M}. {a['explicacao']}"
        for a in nao_feitas]
    st.error(
        f"{len(nao_feitas)} ação(ões) não apareceram no sistema:\n\n" + "\n".join(linhas))

# ---------------- RESUMO ----------------


def contar(situacao):
    return sum(op["situacao"] == situacao for op in pendentes)


st.html(estilo.cartoes([
    ("OPs abertas", len(pendentes), estilo.GRAFITE),
    ("Atrasadas", contar("Atrasada"), estilo.VERMELHO),
    ("Vencem hoje", contar("Vence hoje"), estilo.LARANJA),
    (f"Vencem em até {dias_aviso} dias", contar("Vence logo"), estilo.AMARELO),
    ("Apontamento esquecido?", len(esquecidas_pendentes), estilo.GRAFITE)]))
if len(pendentes) < len(prazos):
    st.caption(
        f"Fora da conta: {len(prazos) - len(pendentes)} OP(s) que você marcou como excluída "
        "ou finalizada. A próxima planilha confere se deu certo.")

# excluidas e finalizadas nao pedem mais atencao
sem_marca = [op for op in abertas if not op["marca"]]
caminhao = regras.proximo_caminhao(hoje)
precisam_ir = regras.para_o_caminhao(sem_marca, caminhao)
if precisam_ir:
    pedidos = {op["pedido"] for op in precisam_ir}
    st.info(
        f"🚚 **Próximo caminhão: {regras.nome_do_dia(caminhao)}.** "
        f"{len(pedidos)} pedido(s) com entrega até esse dia ainda têm {len(precisam_ir)} OP(s) "
        "em aberto.")
if not any(op["pedido"] for op in ops):
    st.warning(
        "Não achei pedidos nesta planilha. Ela precisa ter uma coluna de descrição com o "
        "número do pedido (6 dígitos) ou a palavra ESTOQUE.")
lista_prioridades = prioridades.listar(sem_marca, hoje)

(aba_prazos, aba_perguntar, aba_prioridades, aba_acoes, aba_esquecidas, aba_duplicadas, aba_filhas,
 aba_mensagem) = st.tabs([
    "Prazos",
    "Perguntar",
    f"Prioridades ({len(lista_prioridades)})",
    "Minhas ações",
    f"Apontamento esquecido ({len(esquecidas_pendentes)})",
    f"Duplicadas ({len(duplicadas)})",
    f"Sem filha ({len(sem_filha)})",
    "Questionar produção"])

with aba_prazos:
    if prazos:
        mostrar = st.pills(
            "Mostrar só (pode escolher mais de uma; sem escolher, mostra todas)",
            regras.SITUACOES, selection_mode="multi", key="mostrar")
        visiveis = escolher_visiveis(prazos, mostrar)
        campos = [
            "situacao", "numero", "pedido", "produto", "etapa", "saldo", "entrega", "dias",
            "acao", "quantidade", "produzido", "emissao"]
        if visiveis:
            botao_imprimir(visiveis, campos, mostrar)
            tabela_com_acao(visiveis, campos, "prazos")
        else:
            st.info("Nenhuma OP nessa situação.")
    else:
        st.success("Nenhuma OP aberta.")
    # fica embaixo para nao empurrar a tabela enquanto voce clica
    if sem_data:
        st.warning("Falta informar a nova data: " + ", ".join(sem_data) + ".")

with aba_perguntar:
    st.write("Pergunte em português sobre as OPs abertas.")
    pedidos_abertos = [op for op in sem_marca if regras.eh_pedido(op)]
    if pedidos_abertos:
        pior = min(pedidos_abertos, key=lambda op: op["dias"])
        st.caption(
            "Também dá para pedir uma explicação. Ex.: por que o pedido "
            f"{pior['pedido']} atrasou e o que faço primeiro?")
    with st.form("pergunta"):
        pergunta = st.text_input(
            "Pergunta", placeholder="Ex.: quais pedidos estão atrasados na costura?",
            max_chars=200)
        enviou = st.form_submit_button("Perguntar", type="primary")

    # a resposta fica logo abaixo da pergunta, antes das mais usadas
    lugar_da_resposta = st.container()

    usadas = acoes.mais_usadas(5)
    if usadas:
        st.write("**Suas perguntas mais usadas**")
        for texto, vezes in usadas:
            esquerda, direita = st.columns([3, 2], vertical_alignment="center")
            if esquerda.button(texto, key=f"usada_{texto}", width="stretch"):
                pergunta, enviou = texto, True
            direita.caption(f"{vezes} vez(es)")

    pergunta = pergunta.strip()
    if enviou and not pergunta:
        st.session_state.pop("filtro", None)
        lugar_da_resposta.warning("Escreva uma pergunta.")
    elif enviou:
        with st.spinner("Entendendo a pergunta..."):
            filtro, resposta, sem_ollama = responder_pergunta(pergunta)
        st.session_state["sem_ollama"] = sem_ollama
        st.session_state["pergunta_feita"] = pergunta
        st.session_state["filtro"] = filtro
        st.session_state["resposta"] = resposta
        st.session_state["retrato"] = retrato_dos_dados()
        # pergunta de um pedido so perde o sentido depois: nao entra nas mais usadas
        if ((resposta or perguntas.descrever(filtro))
                and not perguntas.achar_numeros(pergunta) and not filtro["pedido"]):
            acoes.contar_pergunta(pergunta)
            # monta a tela de novo para a pergunta ja aparecer nas mais usadas
            st.rerun()

    with lugar_da_resposta:
        if "filtro" in st.session_state:
            st.text(f"Pergunta: {st.session_state['pergunta_feita']}")
            if st.session_state.get("sem_ollama"):
                st.warning(
                    f"{st.session_state['sem_ollama']} Respondi só pelas palavras da pergunta.")
            resposta = st.session_state.get("resposta")
            entendido = perguntas.descrever(st.session_state["filtro"])
            if resposta and st.session_state["retrato"] != retrato_dos_dados():
                st.info("Os dados mudaram depois desta resposta. Pergunte de novo.")
            elif resposta:
                st.info(f"**Entendi assim:** {resposta['entendido']}.")
                st.markdown("\n".join(f"- {frase}" for frase in resposta["frases"]))
                numeros = {op["numero"] for op in resposta["ordens"]}
                encontradas = [op for op in abertas if op["numero"] in numeros]
                if encontradas:
                    st.write(f"**OPs desta resposta ({len(encontradas)})**")
                    mostrar_tabela(encontradas, CAMPOS_RESPOSTA)
            elif not entendido:
                st.warning(
                    "Não entendi a pergunta. Tente citar a etapa, o prazo, o pedido ou o motivo.")
            else:
                encontradas = perguntas.aplicar(abertas, st.session_state["filtro"])
                st.info(f"**Entendi assim:** {entendido}. Encontrei {len(encontradas)} OP(s).")
                if encontradas:
                    mostrar_tabela(encontradas, CAMPOS_RESPOSTA)
    if visitante.tem_modelo():
        onde = "no servidor" if visitante.em_demonstracao() else "neste computador"
        sobre_o_modelo = (
            f"O modelo ({perguntas.MODELO}) roda {onde} e só recebe a pergunta. "
            "Se ela pede uma explicação, ele também recebe o resultado das consultas. "
            "Quem procura as OPs e escreve a resposta é o programa.")
    else:
        sobre_o_modelo = (
            f"No programa completo, um LLM ({perguntas.MODELO}) transforma a pergunta em filtro ou "
            "escolhe o que consultar. "
            "Esta demonstração roda sem o LLM e entende só as palavras que o programa conhece.")
    st.caption(f"{sobre_o_modelo} O filtro de etapa ao lado não vale aqui.")

with aba_prioridades:
    st.write(
        "O que o sistema acha bom você olhar agora. **Só pedidos.** "
        "Clique na pergunta para ver as OPs.")
    if not lista_prioridades:
        st.success("Nenhum pedido precisa de atenção agora.")
    mostradas = lista_prioridades
    if len(lista_prioridades) > 6 and not st.toggle(
            f"Mostrar todas ({len(lista_prioridades)})"):
        mostradas = lista_prioridades[:6]
    esquerda, direita = st.columns(2)
    for posicao, item in enumerate(mostradas):
        coluna = esquerda if posicao % 2 == 0 else direita
        with coluna.container(border=True):
            st.html(estilo.prioridade(item))
            respostas = prioridades.responder(item, sem_marca, hoje)
            quantas = prioridades.contar(len(respostas), "OP", "OPs")
            with st.expander(f"{item['pergunta'].capitalize()} ({quantas})"):
                mostrar_tabela(respostas, CAMPOS_RESPOSTA)

with aba_acoes:
    st.write("Use aqui para anotar várias OPs de uma vez ou uma OP já encerrada.")
    por_numero = {op["numero"]: op for op in ops}
    # as abertas aparecem primeiro na lista
    numeros = sorted(por_numero, key=lambda n: (por_numero[n]["saldo"] <= 0, n))

    marcadas = st.multiselect(
        "OP (digite o número ou o produto; pode escolher várias)", numeros,
        format_func=lambda n: (
            f"{n} | {por_numero[n]['produto']} | {por_numero[n]['etapa']} | "
            f"saldo {por_numero[n]['saldo']}"),
        placeholder="Escolha a OP", key=f"ops_{vez}", max_selections=50)
    esquerda, direita = st.columns(2)
    tipo = esquerda.selectbox("O que você fez", acoes.TIPOS, key=f"tipo_{vez}")
    data_nova = None
    if tipo == acoes.DATA_ALTERADA:
        data_nova = direita.date_input(
            "Nova data de entrega", value=None, format="DD/MM/YYYY", key=f"data_{vez}")
    motivo = st.selectbox(
        "Motivo do atraso (opcional)", acoes.MOTIVOS, index=None, placeholder="Escolha",
        key=f"motivo_{vez}")
    observacao = st.text_input(
        "Observação", placeholder="Ex.: faltou material, caminhão mudou para sexta",
        key=f"obs_{vez}")

    if st.button("Salvar", type="primary"):
        falta = problema_na_acao(
            tipo, data_nova, observacao, [por_numero[numero] for numero in marcadas])
        if not marcadas:
            st.warning("Escolha pelo menos uma OP.")
        elif falta:
            st.warning(f"Nada foi salvo ainda: {falta}.")
        else:
            for numero in marcadas:
                acoes.registrar(
                    por_numero[numero], tipo, data_nova, observacao,
                    datetime.datetime.now(), motivo or "")
            longe = data_nova and validacao.aviso_de_data_longe(data_nova, dia_de_hoje())
            if longe:
                st.session_state["alertas"] = [f"Salvei, mas {longe}."]
            terminar_de_salvar(len(marcadas))

    if minhas_acoes:
        st.subheader("Histórico")
        st.dataframe(
            pd.DataFrame([{
                "Resultado": a["resultado"],
                "OP": a["numero"],
                "Produto": a["produto"],
                "Etapa": a["etapa"],
                "O que fiz": a["tipo"],
                "Data original": a["data_original"],
                "Nova data": a["data_nova"],
                "Motivo": a["motivo"],
                "Observação": a["observacao"],
                "Anotado em": a["registrada_em"],
                "Detalhe": a["explicacao"]}
                for a in minhas_acoes]),
            hide_index=True, width="stretch",
            column_config={
                "Data original": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "Nova data": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "Anotado em": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")})
        with st.expander("Apagar uma anotação feita por engano"):
            por_id = {a["id"]: a for a in minhas_acoes}
            escolhida = st.selectbox(
                "Anotação", list(por_id), index=None, placeholder="Escolha",
                format_func=lambda i: (
                    f"{por_id[i]['numero']} | {por_id[i]['tipo']} | "
                    f"{por_id[i]['registrada_em']:%d/%m/%Y %H:%M}"))
            st.caption("Apaga só a anotação daqui. Não muda nada no sistema.")
            if st.button("Apagar anotação", disabled=escolhida is None):
                acoes.apagar(escolhida)
                st.session_state["aviso"] = "Anotação apagada."
                st.session_state["vez"] += 1
                st.rerun()

with aba_esquecidas:
    st.write("A filha continua aberta, mas o pai já foi apontado. Confirme com a produção.")
    if esquecidas:
        tabela_com_acao(esquecidas, [
            "numero", "produto", "etapa", "saldo", "entrega", "motivo", "acao"], "esquecidas")
    else:
        st.success("Nenhum caso encontrado.")

with aba_duplicadas:
    st.write(
        "Mesmo produto e mesma quantidade em ordens diferentes. Pode ser pedido "
        "diferente: confira antes de excluir. O filtro de etapa não vale aqui.")
    if duplicadas:
        st.dataframe(
            pd.DataFrame([{
                "Ordem 1": par["ordem_1"],
                "Ordem 2": par["ordem_2"],
                "Quantidade": par["quantidade"],
                "Produtos iguais": ", ".join(par["produtos"]),
                "Tem OP aberta?": "Sim" if par["aberta"] else "Não",
                "Emitidas no mesmo dia?": "Sim" if par["mesmo_dia"] else "Não"}
                for par in duplicadas]),
            hide_index=True, width="stretch")
    else:
        st.success("Nenhum caso encontrado.")

with aba_filhas:
    st.write("Costura sem corte, ou colagem sem cravamento quando o produto costuma ter.")
    if sem_filha:
        mostrar_tabela(sem_filha, [
            "numero", "produto", "etapa", "quantidade", "saldo", "emissao", "falta", "acao"])
    else:
        st.success("Nenhum caso encontrado.")

with aba_mensagem:
    st.write("Use o filtro de etapa para mandar a cada líder só o que é dele.")

    st.subheader("Planilha")
    quais = st.multiselect(
        "Quais OPs entram", regras.SITUACOES, default=["Atrasada", "Vence hoje"],
        placeholder="Escolha")
    com_anotacoes = st.checkbox(
        "Incluir minhas anotações (o que fiz, motivo e observação)",
        help="Deixe desmarcado se a planilha vai para outras pessoas.")
    na_planilha = [op for op in pendentes if op["situacao"] in quais]
    if na_planilha:
        st.download_button(
            f"Baixar planilha ({len(na_planilha)} OPs)",
            questionario.gerar(na_planilha, hoje, acoes.MOTIVOS, com_anotacoes),
            file_name=f"questionar_producao_{hoje:%Y-%m-%d}.xlsx", type="primary",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.caption(
            "Uma aba por etapa. Motivo e nova previsão vão em branco para a produção "
            "preencher. Excluídas e finalizadas ficam de fora.")
    else:
        st.info("Nenhuma OP nessas situações.")

    st.subheader("Mensagem")
    # o que voce ja resolveu e so espera a nova planilha nao precisa ser cobrado
    cobrar = [
        op for op in prazos
        if op["numero"] not in ultimas
        or ultimas[op["numero"]]["resultado"] != acoes.AGUARDANDO]
    if len(cobrar) < len(prazos):
        st.caption(
            f"{len(prazos) - len(cobrar)} OP(s) ficaram de fora: você já anotou a "
            "solução e falta só a nova planilha.")
    st.code(regras.montar_mensagem(cobrar, hoje), language=None)
