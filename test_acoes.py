# Testes das acoes, com OPs inventadas e um banco temporario (nunca o acoes.db)

import datetime
import io
import os
import sqlite3
import tempfile
import unittest

import openpyxl

import acoes
import questionario
import regras
from test_regras import criar_op

ANTES = datetime.datetime(2026, 12, 17, 11, 0)
ANOTADO = datetime.datetime(2026, 12, 17, 12, 0)
DEPOIS = datetime.datetime(2026, 12, 18, 8, 0)
NOVA_DATA = datetime.date(2026, 12, 22)


class TestAcoes(unittest.TestCase):

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.original = acoes.BANCO
        acoes.BANCO = os.path.join(self.pasta.name, "teste.db")
        self.planilha = acoes.PLANILHA
        acoes.PLANILHA = os.path.join(self.pasta.name, "ultima.xlsx")
        self.op = criar_op("1", "001", "A/040")
        self.vizinha = criar_op("2", "001", "B/040")

    def tearDown(self):
        acoes.BANCO = self.original
        acoes.PLANILHA = self.planilha
        self.pasta.cleanup()

    def resultado(self, tipo, ops, data_planilha=DEPOIS, data_nova=None):
        acoes.registrar(self.op, tipo, data_nova, "", ANOTADO)
        return acoes.conferir_todas(ops, data_planilha)[0]["resultado"]

    def test_planilha_antiga_aguarda(self):
        self.assertEqual(
            self.resultado(acoes.EXCLUIDA, [self.op], ANTES), acoes.AGUARDANDO)

    def test_excluida_que_continua_no_sistema_avisa(self):
        self.assertEqual(self.resultado(acoes.EXCLUIDA, [self.op]), acoes.NAO_FEITA)

    def test_excluida_que_saiu_confirma_e_fica_confirmada(self):
        self.assertEqual(self.resultado(acoes.EXCLUIDA, [self.vizinha]), acoes.CONFIRMADA)
        # abrir a planilha antiga de novo nao desfaz a confirmacao
        self.assertEqual(
            acoes.conferir_todas([self.op], ANTES)[0]["resultado"], acoes.CONFIRMADA)

    def test_excluida_fora_do_periodo_nao_confirma(self):
        outra = criar_op("2", "001", "B/040", emissao=datetime.date(2026, 12, 10))
        self.assertEqual(self.resultado(acoes.EXCLUIDA, [outra]), acoes.SEM_CONFERIR)

    def test_data_alterada(self):
        mudou = criar_op("1", "001", "A/040", entrega=NOVA_DATA)
        self.assertEqual(
            self.resultado(acoes.DATA_ALTERADA, [mudou], data_nova=NOVA_DATA),
            acoes.CONFIRMADA)

    def test_data_que_nao_mudou_avisa(self):
        self.assertEqual(
            self.resultado(acoes.DATA_ALTERADA, [self.op], data_nova=NOVA_DATA),
            acoes.NAO_FEITA)

    def test_apontada(self):
        self.assertEqual(self.resultado(acoes.FINALIZADA, [self.op]), acoes.NAO_FEITA)
        pronta = criar_op("1", "001", "A/040", produzido=10)
        self.assertEqual(
            acoes.conferir_todas([pronta], DEPOIS)[0]["resultado"], acoes.CONFIRMADA)

    def test_cobranca_so_acompanha(self):
        self.assertEqual(self.resultado(acoes.COBRADA, [self.op]), acoes.ACOMPANHANDO)

    def test_vale_a_ultima_anotacao_e_da_para_apagar(self):
        acoes.registrar(self.op, acoes.COBRADA, None, "", ANOTADO)
        acoes.registrar(self.op, acoes.EXCLUIDA, None, "", ANOTADO)
        lista = acoes.listar()
        self.assertEqual(acoes.ultima_de_cada_op(lista)["101001"]["tipo"], acoes.EXCLUIDA)
        acoes.apagar(lista[0]["id"])
        self.assertEqual([a["tipo"] for a in acoes.listar()], [acoes.COBRADA])

    def salvar(self, tipo, data_nova=None, observacao="", data_planilha=ANTES, agora=ANOTADO):
        acoes.salvar_da_tabela(self.op, tipo, data_nova, observacao, data_planilha, agora)
        return acoes.listar()

    def test_mudar_a_linha_nao_repete_anotacao(self):
        self.salvar(acoes.EXCLUIDA)
        lista = self.salvar(acoes.COBRADA, observacao="falei com a produção")
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["tipo"], acoes.COBRADA)
        self.assertEqual(self.salvar(None), [])

    def test_data_alterada_salva_mesmo_sem_a_data(self):
        self.salvar(acoes.DATA_ALTERADA)
        self.assertEqual(
            acoes.conferir_todas([self.op], DEPOIS)[0]["resultado"], acoes.FALTA_DATA)
        lista = self.salvar(acoes.DATA_ALTERADA, NOVA_DATA, data_planilha=DEPOIS)
        self.assertEqual([a["data_nova"] for a in lista], [NOVA_DATA])

    def test_acao_ja_conferida_fica_no_historico(self):
        self.salvar(acoes.EXCLUIDA)
        lista = self.salvar(acoes.FINALIZADA, data_planilha=DEPOIS,
                            agora=DEPOIS + datetime.timedelta(hours=1))
        self.assertEqual([a["tipo"] for a in lista], [acoes.FINALIZADA, acoes.EXCLUIDA])

    def test_so_observacao_vira_outra(self):
        self.assertEqual(self.salvar(None, observacao="ver depois")[0]["tipo"], acoes.OUTRA)

    def test_guarda_a_ultima_planilha(self):
        self.assertIsNone(acoes.ler_planilha_guardada())
        acoes.guardar_planilha(b"um")
        acoes.guardar_planilha(b"dois")
        self.assertEqual(acoes.ler_planilha_guardada(), b"dois")

    def situacao(self, hoje=datetime.date(2026, 12, 17), data_planilha=ANTES):
        prazos = regras.verificar_prazos([self.op], hoje, 3)
        ultimas = acoes.ultima_de_cada_op(acoes.conferir_todas([self.op], data_planilha))
        acoes.ajustar_situacoes(prazos, ultimas, data_planilha, hoje, 3)
        return prazos[0]["situacao"]

    def test_nova_data_muda_a_situacao_sozinha(self):
        self.op["entrega"] = datetime.date(2026, 12, 10)
        self.assertEqual(self.situacao(), "Atrasada")
        self.salvar(acoes.DATA_ALTERADA, NOVA_DATA)
        self.assertEqual(self.situacao(), "No prazo")
        # se a planilha nova ainda traz a data velha, volta a ficar atrasada
        self.assertEqual(self.situacao(data_planilha=DEPOIS), "Atrasada")

    def test_situacao_trocada_na_mao(self):
        self.op["entrega"] = datetime.date(2026, 12, 18)
        acoes.salvar_situacao("101001", "No prazo", "Vence logo", ANOTADO)
        self.assertEqual(self.situacao(), "No prazo")
        # passou o dia ou veio planilha nova: volta a calcular
        self.assertEqual(self.situacao(hoje=datetime.date(2026, 12, 19)), "Atrasada")
        self.assertEqual(self.situacao(data_planilha=DEPOIS), "Vence logo")

    def test_excluida_e_finalizada_ficam_marcadas_ate_conferir(self):
        for tipo in (acoes.EXCLUIDA, acoes.FINALIZADA):
            self.salvar(tipo)
            acao = acoes.conferir_todas([self.op], ANTES)[0]
            self.assertEqual(acoes.marca(acao), tipo)
            # a planilha nova mostra que nao foi feito: perde a marca
            acao = acoes.conferir_todas([self.op], DEPOIS)[0]
            self.assertEqual(acoes.marca(acao), "")
        self.salvar(acoes.COBRADA)
        self.assertEqual(acoes.marca(acoes.conferir_todas([self.op], ANTES)[0]), "")

    def test_motivo(self):
        acoes.salvar_da_tabela(
            self.op, acoes.COBRADA, None, "", ANTES, ANOTADO, "Falta de outro material")
        self.assertEqual(acoes.listar()[0]["motivo"], "Falta de outro material")

    def test_perguntas_mais_usadas(self):
        for pergunta in ("Quais atrasadas?", "o que vence hoje?", "quais  atrasadas"):
            acoes.contar_pergunta(pergunta)
        self.assertEqual(
            acoes.mais_usadas(5), [("quais atrasadas?", 2), ("o que vence hoje?", 1)])
        self.assertEqual(len(acoes.mais_usadas(1)), 1)

    def test_banco_antigo_ganha_motivo_sem_perder_nada(self):
        self.salvar(acoes.EXCLUIDA)
        conexao = sqlite3.connect(acoes.BANCO)
        with conexao:
            conexao.execute("ALTER TABLE acoes DROP COLUMN motivo")
            conexao.execute("UPDATE acoes SET tipo = 'Apontada'")
        conexao.close()
        lista = acoes.listar()
        self.assertEqual([(a["tipo"], a["motivo"]) for a in lista], [(acoes.FINALIZADA, "")])

    def test_planilha_para_a_producao(self):
        hoje = datetime.date(2026, 12, 17)
        ops = regras.verificar_prazos([self.op, criar_op("3", "001", "C/050")], hoje, 3)
        ops[0]["observacao"] = "=1+1"
        livro = openpyxl.load_workbook(io.BytesIO(questionario.gerar(ops, hoje, acoes.MOTIVOS)))
        self.assertEqual(livro.sheetnames, ["Corte", "Costura", "Motivos"])
        # a lista de motivos fica escondida e completa
        self.assertEqual(livro["Motivos"].sheet_state, "hidden")
        self.assertEqual([c.value for c in livro["Motivos"]["A"]], acoes.MOTIVOS)
        escolha = livro["Costura"].data_validations.dataValidation[0]
        self.assertEqual(escolha.formula1, f"Motivos!$A$1:$A${len(acoes.MOTIVOS)}")
        aba = livro["Costura"]
        titulos = [c.value for c in aba[3]]
        self.assertNotIn("Observação", titulos)
        self.assertEqual(titulos[-2:], ["Motivo do atraso", "Nova previsão"])
        self.assertEqual(aba["B4"].value, "101001")
        self.assertIsNone(aba.cell(4, len(titulos)).value)
        livro = openpyxl.load_workbook(
            io.BytesIO(questionario.gerar(ops, hoje, acoes.MOTIVOS, True)))
        celula = [c for c in livro["Costura"][4] if c.value == "=1+1"][0]
        self.assertEqual(celula.data_type, "s")


if __name__ == "__main__":
    unittest.main()
