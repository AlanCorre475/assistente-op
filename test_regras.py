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


class TestPedidoECaminhao(unittest.TestCase):

    def test_descobrir_pedido(self):
        casos = {
            "PEDIDO 700123": "700123", "700123": "700123", 700123: "700123",
            "ESTOQUE": "Estoque", "Estoque geral": "Estoque",
            "CADEIRA 12": "", "70012345": "", "": "", None: ""}
        for descricao, esperado in casos.items():
            with self.subTest(descricao):
                self.assertEqual(regras.descobrir_pedido(descricao), esperado)

    def test_pedido_vem_antes_do_estoque_mesmo_com_prazo_maior(self):
        estoque = {**criar_op("1", "001", "A/040"), "pedido": "Estoque"}
        pedido = {**criar_op("2", "001", "A/040", entrega=HOJE + datetime.timedelta(days=5)),
                  "pedido": "700123"}
        lista = regras.verificar_prazos([estoque, pedido], HOJE, 3)
        self.assertEqual([op["pedido"] for op in lista], ["700123", "Estoque"])

    def test_dias_do_caminhao(self):
        # 22/12/2026 e terca e 23/12/2026 e quarta
        terca, quarta = datetime.date(2026, 12, 22), datetime.date(2026, 12, 23)
        self.assertEqual(regras.proximo_caminhao(HOJE), terca)
        self.assertEqual(regras.proximo_caminhao(terca), terca)
        self.assertEqual(regras.proximo_caminhao(quarta), quarta)
        self.assertEqual(
            regras.proximo_caminhao(datetime.date(2026, 12, 24)), datetime.date(2026, 12, 29))
        self.assertEqual(regras.ultimo_caminhao(quarta), terca)
        self.assertEqual(regras.ultimo_caminhao(terca), datetime.date(2026, 12, 16))

    def test_para_o_caminhao(self):
        def op(pedido, dias):
            entrega = HOJE + datetime.timedelta(days=dias)
            return {**criar_op("1", "001", "A/040", entrega=entrega), "pedido": pedido}
        ops = [op("700101", -3), op("700102", 5), op("700103", 6), op("Estoque", 0)]
        lista = regras.para_o_caminhao(ops, regras.proximo_caminhao(HOJE))
        self.assertEqual([o["pedido"] for o in lista], ["700101", "700102"])


class TestApontamentos(unittest.TestCase):

    def test_final_pronto_com_cravamento_aberto(self):
        ops = [
            criar_op("1", "001", "A", produzido=10),
            criar_op("1", "002", "A/010", produzido=10),
            criar_op("1", "003", "A/020"),
            criar_op("1", "004", "A/030")]
        numeros = [op["numero"] for op in regras.apontamentos_esquecidos(ops)]
        self.assertEqual(numeros, ["101003", "101004"])

    def test_010_e_o_produto_final(self):
        self.assertEqual(regras.descobrir_etapa("A/010"), "Produto final")
        # produto apontado sem apontar o /010
        ops = [criar_op("1", "001", "A", produzido=10), criar_op("1", "002", "A/010")]
        numeros = [op["numero"] for op in regras.apontamentos_esquecidos(ops)]
        self.assertEqual(numeros, ["101002"])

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
        # planilha sem a coluna de descricao continua funcionando
        self.assertEqual(ops[0]["pedido"], "")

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
