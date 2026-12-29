# Na demonstracao publica, cada visitante tem a sua propria pasta temporaria, com o
# banco e a planilha dele. No computador nada muda: vale a pasta do programa.

import os
import tempfile

# uma variavel de ambiente, e nao uma do Python, para continuar valendo se o
# Streamlit recarregar este arquivo com a demonstracao aberta
AMBIENTE = "ASSISTENTE_DEMO"
CHAVE = "pasta_do_visitante"
CODIGO = "https://github.com/AlanCorre475/assistente-op"
# perguntas para o visitante clicar. Todas tem resposta nos dados inventados
EXEMPLOS = [
    "Quais pedidos estão atrasados na costura?",
    "O que precisa ficar pronto para o próximo caminhão?",
    "Quais pedidos estão parados por falta de tecido?",
    "O que vence amanhã na colagem?"]


def ligar():
    os.environ[AMBIENTE] = "1"


def em_demonstracao():
    return os.environ.get(AMBIENTE) == "1"


def tem_modelo():
    # na demonstracao so existe LLM se alguem configurou o endereco dele
    return not em_demonstracao() or bool(os.environ.get("OLLAMA_ENDERECO"))


def caminho(arquivo):
    # onde ler e gravar este arquivo para quem esta usando agora.
    # E chamada a cada leitura, porque o Streamlit salva a tabela antes de rodar a tela
    if not em_demonstracao():
        return arquivo
    import streamlit as st
    if CHAVE not in st.session_state:
        # a pasta e apagada sozinha quando a sessao do visitante acaba
        st.session_state[CHAVE] = tempfile.TemporaryDirectory(
            prefix="visitante_", ignore_cleanup_errors=True)
    return os.path.join(st.session_state[CHAVE].name, os.path.basename(arquivo))


def recomecar():
    # esquece tudo deste visitante. A vez avanca para os campos voltarem vazios
    import streamlit as st
    vez = st.session_state.get("vez", 0)
    st.session_state.clear()
    st.session_state["vez"] = vez + 1
