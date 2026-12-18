# Testes das regras, com OPs inventadas. Para rodar: py -m unittest -v

import datetime
import io
import unittest

import openpyxl

import regras

HOJE = datetime.date(2026, 12, 17)


def criar_op(ordem, sequencia, produto, quantidade=10, produzido=0,
             entrega=HOJE, emissao=datetime.date(2026, 12, 1)):
    return {
        "ordem": ordem,
        "item": "01",
        "sequencia": sequencia,
        "numero": ordem + "01" + sequencia,
        "produto": produto,
        "etapa": regras.descobrir_etapa(produto),
        "quantidade": quantidade,
        "produzido": produzido,
        "saldo": quantidade - produzido,
        "emissao": emissao,
        "entrega": entrega}


class TestPrazos(unittest.TestCase):

    def situacao(self, dias):
        op = criar_op("1", "001", "A/040", entrega=HOJE + datetime.timedelta(days=dias))
        return regras.situacao_do_prazo(op, HOJE, 3)

    def test_situacoes(self):
        self.assertEqual(self.situacao(-1), "Atrasada")
        self.assertEqual(self.situacao(0), "Vence hoje")
        self.assertEqual(self.situacao(3), "Vence logo")
        self.assertEqual(self.situacao(4), "No prazo")

    def test_op_encerrada_nao_aparece(self):
        ops = [criar_op("1", "001", "A/040", produzido=10)]
        self.assertEqual(regras.verificar_prazos(ops, HOJE, 3), [])


class TestApontamentos(unittest.TestCase):

    def test_final_pronto_com_cravamento_aberto(self):
        ops = [
            criar_op("1", "001", "A", produzido=10),
            criar_op("1", "002", "A/010", produzido=10),
            criar_op("1", "003", "A/020"),
            criar_op("1", "004", "A/030")]
        numeros = [op["numero"] for op in regras.apontamentos_esquecidos(ops)]
        self.assertEqual(numeros, ["101003", "101004"])

    def test_corte_pronto_e_costura_aberta_e_normal(self):
        ops = [criar_op("1", "001", "A/040"), criar_op("1", "002", "A/050", produzido=10)]
        self.assertEqual(regras.apontamentos_esquecidos(ops), [])


class TestDuplicadas(unittest.TestCase):

    def test_duas_abertas_iguais(self):
        ops = [
            criar_op("1", "001", "A/040"),
            criar_op("2", "001", "A/040", emissao=datetime.date(2026, 12, 9))]
        resultado = regras.possiveis_duplicadas(ops)
        self.assertEqual(len(resultado), 1)
        self.assertTrue(resultado[0]["aberta"])

    def test_quantidade_diferente_nao_avisa(self):
        ops = [criar_op("1", "001", "A/040"), criar_op("2", "001", "A/040", quantidade=8)]
        self.assertEqual(regras.possiveis_duplicadas(ops), [])

    def test_encerradas_em_dias_diferentes_nao_avisa(self):
        ops = [
            criar_op("1", "001", "A/040", produzido=10),
            criar_op("2", "001", "A/040", produzido=10, emissao=datetime.date(2026, 12, 9))]
        self.assertEqual(regras.possiveis_duplicadas(ops), [])


class TestFilhas(unittest.TestCase):

    def test_costura_sem_corte(self):
        resultado = regras.filhas_faltando([criar_op("1", "001", "A/040")])
        self.assertEqual(resultado[0]["falta"], "Corte (/050)")

    def test_colagem_que_nunca_tem_cravamento_nao_avisa(self):
        self.assertEqual(regras.filhas_faltando([criar_op("1", "001", "A/020")]), [])

    def test_colagem_que_costuma_ter_cravamento_avisa(self):
        ops = [
            criar_op("1", "001", "A/020"),
            criar_op("2", "001", "A/020"),
            criar_op("2", "002", "A/030")]
        resultado = regras.filhas_faltando(ops)
        self.assertEqual([op["numero"] for op in resultado], ["101001"])


class TestLerPlanilha(unittest.TestCase):

    def test_le_com_cabecalho_repetido(self):
        livro = openpyxl.Workbook()
        aba = livro.active
        cabecalho = list(regras.COLUNAS)
        data = datetime.datetime(2026, 12, 2)
        aba.append(["Dt.Ref: 17/12/2026"])
        aba.append(cabecalho)
        aba.append(["100001", "01", "001", "A/040 ", 10, 4, data, data, 6])
        aba.append(cabecalho)
        aba.append(["100002", "01", "001", "B", 1, 1, data, data, 0])
        arquivo = io.BytesIO()
        livro.save(arquivo)
        arquivo.seek(0)

        ops = regras.ler_planilha(arquivo)
        self.assertEqual([op["numero"] for op in ops], ["10000101001", "10000201001"])
        self.assertEqual(ops[0]["etapa"], "Costura")
        self.assertEqual(ops[1]["etapa"], "Produto final")

    def test_planilha_errada_avisa(self):
        livro = openpyxl.Workbook()
        livro.active.append(["outra", "coisa"])
        arquivo = io.BytesIO()
        livro.save(arquivo)
        arquivo.seek(0)
        with self.assertRaises(ValueError):
            regras.ler_planilha(arquivo)


if __name__ == "__main__":
    unittest.main()
