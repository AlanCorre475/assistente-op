# Testes da API e da pagina. Nao precisam do Ollama: a resposta do modelo e simulada.

import json
import unittest
from unittest import mock

from fastapi.testclient import TestClient

import pagina
import perguntas

cliente = TestClient(pagina.app)


class TestOrdens(unittest.TestCase):

    def test_saude(self):
        resposta = cliente.get("/saude")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"situacao": "funcionando"})

    def test_os_dois_filtros_juntos(self):
        ordens = cliente.get("/ordens", params={"etapa": "Costura", "situacao": "Atrasada"}).json()
        self.assertTrue(ordens)
        for op in ordens:
            self.assertEqual((op["etapa"], op["situacao"]), ("Costura", "Atrasada"))

    def test_pedido_vem_antes_do_estoque(self):
        ordens = cliente.get("/ordens").json()
        pedidos = cliente.get("/ordens?destino=Pedido").json()
        estoque = cliente.get("/ordens?destino=Estoque").json()
        self.assertTrue(pedidos and estoque)
        self.assertEqual(ordens, pedidos + estoque)

    def test_busca_pelo_numero(self):
        primeira = cliente.get("/ordens").json()[0]
        resposta = cliente.get("/ordens/" + primeira["numero"])
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), primeira)

    def test_pedidos_errados(self):
        # 404 = procurou e nao achou. 422 = o pedido esta errado, nem procura
        casos = {
            "/ordens/123": 422,
            "/ordens/88888888888": 404,
            "/ordens?etapa=Pintura": 422,
            "/ordens?situacao=atrasada": 422}
        for endereco, codigo in casos.items():
            with self.subTest(endereco):
                self.assertEqual(cliente.get(endereco).status_code, codigo)


class TestPerguntas(unittest.TestCase):

    def perguntar(self, resposta_do_modelo, texto="Quais costuras estão atrasadas?"):
        with mock.patch.object(perguntas, "perguntar_ao_modelo", return_value=resposta_do_modelo):
            return cliente.post("/perguntas", json={"texto": texto})

    def test_devolve_as_ordens_do_filtro(self):
        resposta = self.perguntar(json.dumps({"etapas": ["Costura"], "situacoes": ["Atrasada"]}))
        esperadas = cliente.get("/ordens?etapa=Costura&situacao=Atrasada").json()
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {
            "entendido": "etapa: Costura; situação: Atrasada",
            "quantidade": len(esperadas),
            "ordens": esperadas})

    def test_etapa_inventada_pelo_modelo_e_descartada(self):
        resposta = self.perguntar(
            json.dumps({"etapas": ["Pintura"], "situacoes": ["Atrasada"]}), "o que está atrasado?")
        self.assertEqual(resposta.json()["entendido"], "situação: Atrasada")

    def test_nao_entendeu(self):
        for texto in ("Claro! Aqui estão as OPs", "{}", json.dumps({"etapas": ["Pintura"]}),
                      json.dumps({"acoes": ["Cobrei a produção"]})):
            with self.subTest(texto):
                self.assertEqual(self.perguntar(texto, "oi, tudo bem?").status_code, 422)

    def test_so_espaco_e_pedido_errado(self):
        self.assertEqual(self.perguntar("{}", "     ").status_code, 422)

    def test_ollama_desligado(self):
        with mock.patch.object(perguntas, "perguntar_ao_modelo", side_effect=ConnectionError("desligado")):
            resposta = cliente.post("/perguntas", json={"texto": "tudo do corte"})
        self.assertEqual(resposta.status_code, 503)
        self.assertEqual(resposta.json(), {"detail": "desligado"})


class TestPagina(unittest.TestCase):

    def test_mostra_as_mesmas_ordens_da_api(self):
        filtro = {"etapa": "Costura", "situacao": "Atrasada"}
        texto = cliente.get("/ver", params=filtro).text
        ordens = cliente.get("/ordens", params=filtro).json()
        self.assertEqual(texto.count("<tr><td>"), len(ordens))
        for op in ordens:
            self.assertIn(op["numero"], texto)


if __name__ == "__main__":
    unittest.main()
