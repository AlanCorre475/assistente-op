# Testa a demonstracao publica: um visitante nunca ve o que o outro anotou.
# Nao precisa do Ollama nem de internet.

import os
import tempfile
import time
import unittest
from unittest import mock

from streamlit.testing.v1 import AppTest

import acoes
import perguntas
import visitante

PASTA = os.path.dirname(os.path.abspath(__file__))
OBSERVACAO = "anotação só do primeiro visitante"


class TestDemonstracao(unittest.TestCase):

    def setUp(self):
        # o banco de quem usa no computador fica em uma pasta vigiada: a demo nao pode tocar nele
        self.pasta = tempfile.TemporaryDirectory()
        self.originais = acoes.BANCO, acoes.PLANILHA
        acoes.BANCO = os.path.join(self.pasta.name, "acoes.db")
        acoes.PLANILHA = os.path.join(self.pasta.name, "ultima.xlsx")
        ambiente = {nome: valor for nome, valor in os.environ.items()
                    if nome != "OLLAMA_ENDERECO"}
        self.ambiente = mock.patch.dict(os.environ, ambiente, clear=True)
        self.ambiente.start()

    def tearDown(self):
        self.ambiente.stop()
        if hasattr(time, "tzset"):
            time.tzset()
        acoes.BANCO, acoes.PLANILHA = self.originais
        self.pasta.cleanup()

    def abrir(self, arquivo="demo.py"):
        tela = AppTest.from_file(os.path.join(PASTA, arquivo), default_timeout=60).run()
        self.sem_erro(tela)
        return tela

    def sem_erro(self, tela):
        self.assertEqual([erro.value for erro in tela.exception], [])

    def clicar(self, tela, nome):
        [botao for botao in tela.button if botao.label == nome][0].click()
        tela.run()
        self.sem_erro(tela)

    def anotar(self, tela, observacao):
        campo = [c for c in tela.multiselect if c.label.startswith("OP (digite")][0]
        campo.select(campo.options[0])
        [c for c in tela.text_input if c.label == "Observação"][0].set_value(observacao)
        self.clicar(tela, "Salvar")

    def historico(self, tela):
        tabelas = [t.value for t in tela.dataframe if "Resultado" in t.value.columns]
        return list(tabelas[0]["Observação"])

    def perguntar(self, tela, texto):
        [c for c in tela.text_input if c.label == "Pergunta"][0].set_value(texto)
        self.clicar(tela, "Perguntar")

    def test_abre_direto_nos_dados_inventados_e_sem_envio_de_planilha(self):
        tela = self.abrir()
        self.assertTrue(self.historico(tela))
        self.assertEqual(len(tela.get("file_uploader")), 0)
        self.assertIn("inventados", " ".join(item.value for item in tela.info))

    def test_abertura_explica_o_projeto_e_mostra_o_codigo(self):
        abertura = " ".join(item.value for item in self.abrir().info)
        self.assertIn("ordem de produção", abertura)
        self.assertIn("https://github.com/AlanCorre475/assistente-op", abertura)

    def test_todo_exemplo_de_pergunta_tem_resposta(self):
        tela = self.abrir()
        exemplos = [b.label for b in tela.button if (b.key or "").startswith("exemplo_")]
        self.assertGreaterEqual(len(exemplos), 3)
        for exemplo in exemplos:
            with self.subTest(exemplo):
                self.clicar(tela, exemplo)
                respostas = [i.value for i in tela.info if "Entendi assim" in i.value]
                self.assertEqual(len(respostas), 1)
                self.assertNotIn("Encontrei 0 ", respostas[0])

    def test_prazo_da_pergunta_nao_e_ignorado(self):
        tela = self.abrir()
        self.perguntar(tela, "OPs de colagem que vencem amanhã")
        self.assertIn("vence de hoje até 1 dia", " ".join(item.value for item in tela.info))

    def test_celula_vazia_nao_mostra_none(self):
        tela = self.abrir()
        com_vazios = [t for t in tela.dataframe if t.value.isna().any().any()]
        self.assertTrue(com_vazios)
        for tabela in com_vazios:
            self.assertTrue(tabela.proto.HasField("placeholder"))
            self.assertEqual(tabela.proto.placeholder, "")

    def test_um_visitante_nao_ve_a_anotacao_do_outro(self):
        primeiro, segundo = self.abrir(), self.abrir()
        self.anotar(primeiro, OBSERVACAO)
        segundo.run()
        self.assertIn(OBSERVACAO, self.historico(primeiro))
        self.assertNotIn(OBSERVACAO, self.historico(segundo))
        self.assertNotIn(OBSERVACAO, self.historico(self.abrir()))

    def test_um_visitante_nao_ve_a_pergunta_do_outro(self):
        primeiro, segundo = self.abrir(), self.abrir()
        self.perguntar(primeiro, "o que falta cravar?")
        segundo.run()
        nome = "o que falta cravar?"
        self.assertIn(nome, [botao.label for botao in primeiro.button])
        self.assertNotIn(nome, [botao.label for botao in segundo.button])

    def test_nada_e_gravado_no_banco_do_computador(self):
        self.anotar(self.abrir(), OBSERVACAO)
        self.assertEqual(os.listdir(self.pasta.name), [])

    def test_recomecar_apaga_so_as_anotacoes_do_visitante(self):
        primeiro, segundo = self.abrir(), self.abrir()
        self.anotar(primeiro, OBSERVACAO)
        self.anotar(segundo, "do segundo")
        self.clicar(primeiro, "Recomeçar do zero")
        self.assertNotIn(OBSERVACAO, self.historico(primeiro))
        segundo.run()
        self.assertIn("do segundo", self.historico(segundo))

    def test_sem_ollama_nem_tenta_e_explica_para_o_visitante(self):
        tela = self.abrir()
        with mock.patch.object(perguntas, "perguntar_ao_modelo") as modelo:
            self.perguntar(tela, "pedidos atrasados")
        modelo.assert_not_called()
        self.assertIn("só pedidos", " ".join(item.value for item in tela.info))
        textos = " ".join(i.value for i in list(tela.warning) + list(tela.caption))
        self.assertIn("sem o LLM", textos)
        self.assertNotIn("Ele está instalado", textos)
        self.assertNotIn("roda neste computador", textos)

    def test_com_endereco_do_ollama_usa_o_modelo(self):
        os.environ["OLLAMA_ENDERECO"] = "http://exemplo.invalid"
        tela = self.abrir()
        with mock.patch.object(perguntas, "perguntar_ao_modelo", return_value="{}") as modelo:
            self.perguntar(tela, "pedidos atrasados")
        modelo.assert_called()

    @unittest.skipUnless(hasattr(time, "tzset"), "o Windows nao troca o fuso assim")
    def test_usa_o_dia_do_brasil(self):
        self.abrir()
        self.assertEqual(time.strftime("%z"), "-0300")

    def test_no_computador_continua_gravando_no_mesmo_lugar(self):
        tela = self.abrir("app.py")
        self.clicar(tela, "Usar dados inventados")
        self.assertEqual(sorted(os.listdir(self.pasta.name)), ["acoes.db", "ultima.xlsx"])
        self.assertEqual(len(tela.get("file_uploader")), 1)


if __name__ == "__main__":
    unittest.main()
