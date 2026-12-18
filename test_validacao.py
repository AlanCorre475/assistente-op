# Testa a conferencia do que foi digitado. Para rodar: py -m unittest

import datetime
import unittest

import acoes
import validacao

HOJE = datetime.date(2026, 12, 18)
OP = {"numero": "90000101001", "entrega": datetime.date(2026, 12, 21)}


def dia(numero, mes=12, ano=2026):
    return datetime.date(ano, mes, numero)


class TestValidacao(unittest.TestCase):

    def revisar(self, data_nova, tipo=None, salva=None):
        return validacao.revisar_data(OP, tipo, data_nova, salva, HOJE)

    def test_data_no_passado_mantem_a_anterior(self):
        data, problema, _ = self.revisar(dia(10), acoes.DATA_ALTERADA, salva=dia(22))
        self.assertEqual(data, dia(22))
        self.assertIn("já passou", problema)
        self.assertIsNone(self.revisar(dia(10))[0])

    def test_hoje_e_datas_futuras_valem(self):
        self.assertEqual(self.revisar(HOJE), (HOJE, "", ""))
        self.assertEqual(self.revisar(dia(22)), (dia(22), "", ""))

    def test_mesma_data_do_sistema_nao_vale(self):
        data, problema, _ = self.revisar(dia(21))
        self.assertIsNone(data)
        self.assertIn("mesma data", problema)

    def test_data_que_venceu_depois_de_salva_nao_atrapalha(self):
        resultado = self.revisar(dia(15), acoes.DATA_ALTERADA, salva=dia(15))
        self.assertEqual(resultado, (dia(15), "", ""))

    def test_data_com_outro_tipo_avisa(self):
        data, problema, _ = self.revisar(dia(22), acoes.COBRADA)
        self.assertIsNone(data)
        self.assertIn("não ficou salva", problema)

    def test_data_longe_salva_com_aviso(self):
        data, problema, aviso = self.revisar(dia(22, ano=2062))
        self.assertEqual((data, problema), (dia(22, ano=2062), ""))
        self.assertIn("Confira o ano", aviso)

    def test_situacao_so_pode_ficar_mais_urgente(self):
        self.assertTrue(validacao.problema_na_situacao("No prazo", "Atrasada"))
        self.assertTrue(validacao.problema_na_situacao("Vence logo", "Vence hoje"))
        self.assertFalse(validacao.problema_na_situacao("Vence hoje", "Vence logo"))
        self.assertFalse(validacao.problema_na_situacao("Atrasada", "Atrasada"))


if __name__ == "__main__":
    unittest.main()
