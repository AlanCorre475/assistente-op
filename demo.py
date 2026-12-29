# Demonstracao publica: a mesma tela do app.py, so com dados inventados e com as
# anotacoes separadas por visitante. E este arquivo que vai para a internet:
#   streamlit run demo.py

import os
import time

import visitante

visitante.ligar()
if hasattr(time, "tzset"):
    # o servidor fica em outro fuso: sem isto, a noite a tela mostraria o dia seguinte
    os.environ["TZ"] = "BRT3"
    time.tzset()

TELA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
with open(TELA, encoding="utf-8") as arquivo_da_tela:
    codigo = arquivo_da_tela.read()
# exec, e nao runpy: o runpy nao serve para varios visitantes ao mesmo tempo
exec(compile(codigo, TELA, "exec"), globals())
