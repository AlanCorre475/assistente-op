# Testes da aba Prioridades. Para rodar: py -m unittest

import datetime
import unittest

import acoes
import prioridades
import regras

# quinta-feira. O proximo caminhao e terca, 22/12
HOJE = datetime.date(2026, 12, 17)


def op(pedido, dias, motivo="", etapa="Costura"):
    entrega = HOJE + datetime.timedelta(days=dias)
    return {"numero": f"{pedido}-{dias}", "pedido": pedido, "produto": "A", "etapa": etapa,
            "dias": dias, "entrega": entrega, "motivo_anotado": motivo,
            "situacao": regras.situacao_do_prazo({"entrega": entrega}, HOJE, 3)}


class TestPrioridades(unittest.TestCase):

    def test_sem_pedido_nao_tem_prioridade(self):
        self.assertEqual(prioridades.listar([], HOJE), [])
        self.assertEqual(prioridades.listar([op("Estoque", -30), op("", -30)], HOJE), [])
        self.assertEqual(prioridades.listar([op("700101", 20)], HOJE), [])

    def test_falta_que_vai_atrasar_pedidos(self):
        ops = [op("700101", -1, "Falta de chassi"), op("700102", 5, "Falta de chassi"),
               op("700103", 20, "Falta de chassi"), op("700104", 20, "Falta de tecido")]
        lista = {item["titulo"]: item for item in prioridades.listar(ops, HOJE)}
        chassi = lista["Falta de chassi: 3 pedidos"]
        self.assertEqual(chassi["nivel"], prioridades.URGENTE)
        self.assertEqual(
            chassi["detalhe"], "1 já está atrasado e 1 pode perder o caminhão de terça, 22/12. "
            "Pedidos: 700101, 700102, 700103.")
        self.assertEqual(lista["Falta de tecido: 1 pedido"]["nivel"], prioridades.ATENCAO)

    def test_urgente_vem_primeiro(self):
        ops = [op("700101", 20, "Falta de tecido"), op("700102", -9), op("700103", 4)]
        niveis = [item["nivel"] for item in prioridades.listar(ops, HOJE)]
        self.assertEqual(niveis, sorted(niveis, key=lambda n: n != prioridades.URGENTE))
        self.assertIn("700102: 9 dias", prioridades.listar(ops, HOJE)[0]["titulo"])

    def test_a_resposta_combina_com_o_motivo(self):
        # um pedido para cada motivo: a pergunta tem que achar so o dele
        ops = [op(str(700101 + i), 20 - i, motivo) for i, motivo in enumerate(acoes.MOTIVOS)]
        motivos = [item for item in prioridades.listar(ops, HOJE) if "peso" in item]
        self.assertEqual(len(motivos), len(acoes.MOTIVOS) - 1)
        for item in motivos:
            with self.subTest(item["pergunta"]):
                achadas = prioridades.responder(item, ops, HOJE)
                self.assertEqual(
                    [o["motivo_anotado"] for o in achadas], [item["titulo"].split(":")[0]])

    def test_atrasados_sem_motivo(self):
        ops = [op("700101", -2), op("700101", -1, "Falta de base"), op("700102", -1)]
        item = [i for i in prioridades.listar(ops, HOJE) if "sem motivo" in i["titulo"]][0]
        self.assertEqual(item["titulo"], "1 pedido atrasado sem motivo")
        achadas = prioridades.responder(item, ops, HOJE)
        self.assertEqual([o["pedido"] for o in achadas], ["700102"])


if __name__ == "__main__":
    unittest.main()
