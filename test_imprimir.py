# Testa o Excel para imprimir. Para rodar: py -m unittest

import datetime
import io
import unittest

import openpyxl
import pandas as pd

import imprimir


class TestImprimir(unittest.TestCase):

    def test_planilha_pronta_para_imprimir(self):
        tabela = pd.DataFrame([
            {"Situação": "Vence hoje", "OP": "90000101001", "Nova data": pd.NaT,
             "Observação": "=1+1", "Entrega": datetime.date(2026, 12, 18)},
            {"Situação": "Atrasada", "OP": "90000101002",
             "Nova data": pd.Timestamp(2026, 12, 21),
             "Observação": None, "Entrega": datetime.date(2026, 12, 14)}])
        arquivo = imprimir.gerar(tabela, ["", "Excluída"], "OPs: Vence hoje")
        aba = openpyxl.load_workbook(io.BytesIO(arquivo)).active

        self.assertEqual([c.value for c in aba[2]], list(tabela.columns))
        self.assertEqual(aba["B3"].value, "90000101001")
        self.assertIsNone(aba["C3"].value)
        self.assertEqual(aba["D3"].data_type, "s")
        self.assertEqual(aba["C4"].value, datetime.datetime(2026, 12, 21))
        self.assertEqual(aba["E3"].number_format, "DD/MM/YYYY")
        self.assertTrue(aba["B3"].fill.fgColor.rgb.endswith("FFD9B0"))
        self.assertTrue(aba["E4"].fill.fgColor.rgb.endswith("D5D5D5"))
        self.assertEqual(aba.page_setup.orientation, "landscape")
        self.assertEqual(aba.print_title_rows, "$2:$2")


if __name__ == "__main__":
    unittest.main()
