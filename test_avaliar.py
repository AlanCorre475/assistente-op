import contextlib
import io
import json
import unittest
from unittest import mock

import avaliar
import perguntas
import perguntas_novas

TODAS = [caso for casos in perguntas_novas.GRUPOS.values() for caso in casos]


class TestPerguntasNovas(unittest.TestCase):
    def test_nao_repete_pergunta_usada_para_ajustar(self):
        novas = {pergunta for pergunta, _ in TODAS}
        antigas = {pergunta for pergunta, _ in avaliar.CASOS + avaliar.CASOS_PCP}
        exemplos = {pergunta for pergunta, _ in perguntas.EXEMPLOS}
        self.assertEqual(len(novas), len(TODAS))
        self.assertFalse(novas & (antigas | exemplos))

    def test_resposta_esperada_usa_valores_que_existem(self):
        for pergunta, esperado in TODAS:
            with self.subTest(pergunta):
                self.assertLessEqual(set(esperado), set(perguntas.filtro_vazio()))
                for campo, aceitos in perguntas.LISTAS.items():
                    self.assertLessEqual(set(esperado.get(campo, [])), set(aceitos))


class TestIgual(unittest.TestCase):
    def test_a_ordem_da_lista_nao_importa(self):
        recebido = {**perguntas.filtro_vazio(), "etapas": ["Colagem", "Cravamento"]}
        self.assertTrue(avaliar.igual(recebido, {"etapas": ["Cravamento", "Colagem"]}))
        self.assertFalse(avaliar.igual(recebido, {"etapas": ["Cravamento"]}))


class TestComparar(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, perguntas, "MODELO", perguntas.MODELO)

    def rodar(self, modelo_falso):
        saida = io.StringIO()
        with mock.patch.object(perguntas, "perguntar_ao_modelo", modelo_falso):
            with contextlib.redirect_stdout(saida):
                codigo = avaliar.comparar(["pequeno", "grande"])
        return codigo, saida.getvalue()

    def test_usa_cada_modelo_pedido(self):
        usados = []

        def falso(pergunta):
            usados.append(perguntas.MODELO)
            return json.dumps(perguntas.filtro_vazio())
        codigo, saida = self.rodar(falso)
        self.assertEqual(codigo, 0)
        self.assertEqual(set(usados), {"pequeno", "grande"})
        self.assertIn("| Perguntas novas | Só o código | pequeno | grande |", saida)

    def test_sem_ollama_nao_inventa_nota(self):
        codigo, saida = self.rodar(mock.Mock(side_effect=ConnectionError("desligado")))
        self.assertEqual(codigo, 1)
        self.assertIn("| Perguntas novas | Só o código |\n", saida)
        self.assertIn("NAO MEDIDO pequeno", saida)


if __name__ == "__main__":
    unittest.main()
