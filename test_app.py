# Abre a tela de verdade, com banco temporario, e procura erros. Nao precisa do Ollama.

import datetime
import json
import os
import tempfile
import unittest
from unittest import mock

from streamlit.testing.v1 import AppTest

import acoes
import perguntas
import regras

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

    def pior_pedido(self):
        ops = regras.ler_planilha(acoes.PLANILHA)
        prazos = regras.verificar_prazos(ops, datetime.date.today(), 3)
        return min((op for op in prazos if regras.eh_pedido(op)), key=lambda op: op["dias"])["pedido"]

    def textos(self):
        return " ".join(i.value for i in list(self.tela.info) + list(self.tela.warning)
                        + list(self.tela.markdown) + list(self.tela.caption))

    def perguntar_ao_agente(self, texto, **modelo):
        with mock.patch.object(perguntas, "conversar", **modelo):
            self.tela.text_input[0].set_value(texto)
            self.clicar("Perguntar")
        return self.textos()

    def test_pergunta_composta_usa_o_agente(self):
        pedido = self.pior_pedido()
        texto = self.perguntar_ao_agente(
            f"por que o pedido {pedido} atrasou e o que faço primeiro?",
            side_effect=[
                {"content": json.dumps(
                    {"consultas": [{"ferramenta": "consultar_numero", "numero": pedido}]})},
                {"content": '{"consultas": []}'}, {"content": '{"fatos": []}'}])
        self.assertIn(f"número {pedido}; prioridades", texto)
        self.assertIn(f"O pedido {pedido} está", texto)
        self.assertIn("O que segura agora", texto)
        # a tela tem as anotacoes: nao pode dizer que elas faltam
        self.assertNotIn("não estão nesta consulta", texto)
        # pergunta de um pedido so nao vira atalho
        self.assertEqual(acoes.mais_usadas(5), [])

    def test_agente_com_ollama_desligado(self):
        texto = self.perguntar_ao_agente(
            f"por que o pedido {self.pior_pedido()} atrasou?",
            side_effect=ConnectionError("Ollama desligado."))
        self.assertIn("Respondi só pelas palavras", texto)
        self.assertIn("O que segura agora", texto)

    def test_resposta_do_agente_sai_quando_os_dados_mudam(self):
        self.perguntar_ao_agente("o que faço primeiro?", side_effect=ConnectionError("x"))
        self.assertIn("Prioridade 1", self.textos())
        self.tela.date_input[0].set_value(datetime.date.today() + datetime.timedelta(days=1)).run()
        self.assertNotIn("Prioridade 1", self.textos())
        self.assertIn("Pergunte de novo", self.textos())

    def test_pergunta_simples_depois_da_composta(self):
        self.perguntar_ao_agente("o que faço primeiro?", side_effect=ConnectionError("x"))
        self.assertIn("situação: Atrasada", self.perguntar("pedidos atrasados"))
        self.assertNotIn("Prioridade 1", self.textos())

    def test_motivo_continua_no_filtro(self):
        # a tela tem os motivos: "por que ... falta de chassi" e uma lista de OPs
        self.assertIn("motivo: Falta de chassi",
                      self.perguntar("por que os pedidos estão parados por falta de chassi?"))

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
