# Abre a tela de verdade, com banco temporario, e procura erros. Nao precisa do Ollama.

import json
import os
import tempfile
import unittest
from unittest import mock

from streamlit.testing.v1 import AppTest

import acoes
import perguntas

TELA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
VAZIO = json.dumps({})


class TestTela(unittest.TestCase):

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.originais = acoes.BANCO, acoes.PLANILHA
        acoes.BANCO = os.path.join(self.pasta.name, "teste.db")
        acoes.PLANILHA = os.path.join(self.pasta.name, "ultima.xlsx")
        self.tela = AppTest.from_file(TELA, default_timeout=60).run()
        self.clicar("Usar dados inventados")

    def tearDown(self):
        acoes.BANCO, acoes.PLANILHA = self.originais
        self.pasta.cleanup()

    def clicar(self, nome):
        [botao for botao in self.tela.button if botao.label == nome][0].click()
        self.tela.run()
        self.assertEqual([erro.value for erro in self.tela.exception], [])

    def perguntar(self, texto, resposta=VAZIO):
        with mock.patch.object(perguntas, "perguntar_ao_modelo", return_value=resposta):
            self.tela.text_input[0].set_value(texto)
            self.clicar("Perguntar")
        return " ".join(item.value for item in list(self.tela.info) + list(self.tela.warning))

    def test_abre_com_todas_as_abas(self):
        nomes = [aba.label.split(" (")[0] for aba in self.tela.tabs]
        self.assertEqual(nomes[:3], ["Prazos", "Perguntar", "Prioridades"])
        # cada motivo tem um exemplo
        anotados = {acao["motivo"] for acao in acoes.listar()}
        self.assertEqual(anotados, set(acoes.MOTIVOS))
        self.assertEqual({acao["tipo"] for acao in acoes.listar()}, set(acoes.TIPOS))

    def test_jeitos_de_escrever_a_mesma_pergunta(self):
        for texto in ("pedidos atrasados", "pedidos atrasados ", "  PEDIDOS   ATRASADOS!! ",
                      "pedidos atrazados", "Pedido atrasado?"):
            with self.subTest(texto):
                self.assertIn("só pedidos; situação: Atrasada", self.perguntar(texto))

    def test_perguntas_estranhas_nao_quebram(self):
        for texto in ("' OR 1=1; --", "<b>oi</b>", "**", "🚚", "a" * 200, "%", "0"):
            with self.subTest(texto):
                self.assertIn("Não entendi", self.perguntar(texto))
        self.assertIn("Escreva uma pergunta", self.perguntar("    "))

    def test_ollama_desligado_ainda_responde(self):
        with mock.patch.object(perguntas, "perguntar_ao_modelo",
                               side_effect=ConnectionError("Ollama desligado.")):
            self.tela.text_input[0].set_value("pedidos atrasados")
            self.clicar("Perguntar")
        avisos = " ".join(item.value for item in self.tela.warning)
        self.assertIn("Respondi só pelas palavras", avisos)
        self.assertIn("só pedidos", " ".join(item.value for item in self.tela.info))

    def test_mais_usada_vira_botao(self):
        self.perguntar("o que falta cravar?")
        with mock.patch.object(perguntas, "perguntar_ao_modelo", return_value=VAZIO):
            self.clicar("o que falta cravar?")
        self.assertEqual(acoes.mais_usadas(1), [("o que falta cravar?", 2)])

    def test_trocar_dados_duas_vezes_nao_repete_exemplos(self):
        antes = len(acoes.listar())
        self.clicar("Trocar por dados inventados")
        self.assertEqual(len(acoes.listar()), antes)


if __name__ == "__main__":
    unittest.main()
