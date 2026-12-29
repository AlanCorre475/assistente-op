# Testes do agente. Nao precisam do Ollama: as respostas do modelo sao simuladas.

import datetime
import json
import unittest
from unittest import mock

import agente
import avaliar
import perguntas
import regras

# quinta-feira. O proximo caminhao e terca, 22/12
HOJE = datetime.date(2026, 12, 17)
FINAIS = {final: codigo for codigo, final in regras.ETAPAS.items()}


def op(ordem, pedido, etapa, dias, saldo=10, **extras):
    codigo = FINAIS[etapa]
    return {"ordem": ordem, "item": "01", "sequencia": codigo, "numero": ordem + "01" + codigo,
            "pedido": pedido, "produto": f"ZZA-AAA-10/{codigo}", "etapa": etapa,
            "quantidade": 10, "saldo": saldo, "produzido": 10 - saldo,
            "emissao": HOJE - datetime.timedelta(days=20),
            "entrega": HOJE + datetime.timedelta(days=dias), **extras}


def dados(**extras):
    return [
        # atrasado: o corte segura a costura, e a costura segura o produto final
        op("900001", "700123", "Produto final", -4, **extras),
        op("900001", "700123", "Costura", -4), op("900001", "700123", "Corte", -4),
        op("900001", "700123", "Colagem", -4, saldo=0),
        # o mais atrasado: a cadeira saiu, mas a colagem nao foi apontada
        op("900002", "700150", "Produto final", -9, saldo=0),
        op("900002", "700150", "Colagem", -9),
        op("900003", "700160", "Costura", 9), op("900003", "700160", "Corte", 9, saldo=0),
        op("900004", "700170", "Corte", -2, saldo=0),
        op("900005", "Estoque", "Costura", -20)]


def chamar(nome, **argumentos):
    return {"ferramenta": nome, **argumentos}


def usa(*chamadas):
    return {"role": "assistant", "content": json.dumps({"consultas": list(chamadas)})}


def escolhe(*codigos):
    return {"role": "assistant", "content": json.dumps({"fatos": list(codigos)})}


FIM = usa()


class ComModelo(unittest.TestCase):

    def responder(self, pergunta, *respostas, ops=None):
        # guarda em self.pedidos o que foi mandado ao modelo em cada vez
        self.pedidos = []
        fila = list(respostas)

        def falso(mensagens, **opcoes):
            self.pedidos.append((json.loads(json.dumps(mensagens)), opcoes))
            return fila.pop(0) if fila else FIM

        ops = dados() if ops is None else ops
        prazos = regras.verificar_prazos(ops, HOJE, 3)
        with mock.patch.object(perguntas, "conversar", side_effect=falso):
            return agente.responder(pergunta, ops, prazos, HOJE)

    def nomes(self, resposta):
        return [(c["ferramenta"], c["quem"]) for c in resposta["consultas"]]


class TestResposta(ComModelo):

    def test_pergunta_composta(self):
        resposta = self.responder(
            "por que o pedido 700123 atrasou e o que faço primeiro?",
            usa(chamar("consultar_numero", numero="700123"), chamar("ver_prioridades")), FIM)
        self.assertEqual(self.nomes(resposta), [
            ("consultar_numero", "modelo"), ("ver_prioridades", "modelo")])
        texto = resposta["resposta"]
        self.assertIn("O pedido 700123 está 4 dias atrasado (entrega em 13/12).", texto)
        self.assertIn("O que segura agora: Corte (OP 90000101050, faltam 10).", texto)
        self.assertIn("Pedido 700150: 9 dias de atraso", texto)
        self.assertEqual({o["pedido"] for o in resposta["ordens"]}, {"700123"})
        self.assertEqual(resposta["entendido"], "número 700123; prioridades")

    def test_o_modelo_ve_o_resultado_da_consulta(self):
        self.responder("por que o pedido 700123 atrasou?",
                       usa(chamar("consultar_numero", numero="700123")), FIM)
        self.assertIn("4 dias atrasado", self.pedidos[1][0][-1]["content"])

    def test_formato_so_oferece_numeros_ja_vistos(self):
        self.responder("o que faço primeiro?", usa(chamar("ver_prioridades")), FIM)
        antes, depois = [json.dumps(opcoes["format"]) for _, opcoes in self.pedidos[:2]]
        self.assertNotIn("consultar_numero", antes)
        self.assertIn("700150", depois)

    def test_etapa_atrasada_e_consultada_mesmo_sem_o_modelo(self):
        resposta = self.responder("a costura está atrasada: o que faço primeiro?", FIM)
        self.assertIn(
            {"ferramenta": "buscar_ordens", "quem": "codigo",
             "argumentos": {"etapas": ["Costura"], "situacoes": ["Atrasada"]}},
            resposta["consultas"])

    def test_o_codigo_consulta_o_que_o_modelo_esqueceu(self):
        resposta = self.responder("por que o pedido 700123 atrasou e o que faço primeiro?", FIM)
        self.assertEqual(self.nomes(resposta), [
            ("consultar_numero", "codigo"), ("ver_prioridades", "codigo")])

    def test_modelo_escolhe_os_detalhes(self):
        pergunta = "por que o pedido 700123 atrasou?"
        consulta = usa(chamar("consultar_numero", numero="700123"))
        self.responder(pergunta, consulta, FIM)
        detalhes = self.pedidos[-1][1]["format"]["properties"]["fatos"]["items"]["enum"]
        com = self.responder(pergunta, consulta, FIM, escolhe(*detalhes))["resposta"]
        sem = self.responder(pergunta, consulta, FIM, escolhe())["resposta"]
        self.assertIn("Etapas em aberto", com)
        self.assertNotIn("Etapas em aberto", sem)
        # o principal aparece mesmo que o modelo nao escolha
        self.assertIn("4 dias atrasado", sem)

    def test_dois_pedidos_com_o_mesmo_motivo(self):
        # cada pedido mostra o seu motivo, mesmo que a frase seja igual
        ops = [op("900001", "700123", "Corte", -4, motivo_anotado="Falta de tecido"),
               op("900002", "700150", "Corte", -4, motivo_anotado="Falta de tecido")]
        resposta = self.responder("por que os pedidos 700123 e 700150 atrasaram?", FIM, ops=ops)
        self.assertEqual(resposta["resposta"].count("Motivo anotado: Falta de tecido."), 2)

    def test_sem_nada_para_consultar(self):
        self.assertIsNone(self.responder("por que a produção é assim?", FIM))

    def test_nao_fica_em_laco(self):
        self.responder("explica as OPs atrasadas do corte",
                       *[usa(chamar("ver_prioridades"))] * 30)
        self.assertLessEqual(len(self.pedidos), agente.MAX_RODADAS + 1)


class TestSemModelo(ComModelo):

    def test_responde_so_com_o_codigo(self):
        ops = dados()
        prazos = regras.verificar_prazos(ops, HOJE, 3)
        with mock.patch.object(perguntas, "conversar") as conversar:
            resposta = agente.responder("por que o pedido 700123 atrasou e o que faço primeiro?",
                                        ops, prazos, HOJE, com_modelo=False)
            nada = agente.responder("por que a OP pronta não teve baixa?",
                                    ops, prazos, HOJE, com_modelo=False)
        conversar.assert_not_called()
        self.assertEqual(self.nomes(resposta), [
            ("consultar_numero", "codigo"), ("ver_prioridades", "codigo")])
        self.assertIn("Etapas em aberto", resposta["resposta"])
        self.assertEqual(" ".join(resposta["frases"]), resposta["resposta"])
        self.assertIsNone(nada)


class TestInvencoes(ComModelo):

    def test_texto_do_modelo_nunca_chega_na_resposta(self):
        mentira = {"role": "assistant", "content": "O pedido 799999 atrasou 80 dias."}
        resposta = self.responder(
            "por que o pedido 700123 atrasou?",
            usa(chamar("consultar_numero", numero="700123")), mentira, mentira)
        self.assertNotIn("799999", json.dumps(resposta, default=str))
        self.assertNotIn("80 dias", resposta["resposta"])

    def test_numero_que_ninguem_citou_e_recusado(self):
        resposta = self.responder(
            "por que o pedido 700123 atrasou?", usa(chamar("consultar_numero", numero="700160")))
        self.assertEqual(resposta["consultas"], [
            {"ferramenta": "consultar_numero", "argumentos": {"numero": "700123"},
             "quem": "codigo"}])
        self.assertIn("Recusado", self.pedidos[1][0][-1]["content"])

    def test_numero_que_apareceu_em_uma_consulta_pode(self):
        resposta = self.responder(
            "o que faço primeiro e por que ele atrasou?", usa(chamar("ver_prioridades")),
            usa(chamar("consultar_numero", numero="700150")), FIM)
        self.assertEqual(self.nomes(resposta), [
            ("ver_prioridades", "modelo"), ("consultar_numero", "modelo")])

    def test_chamadas_estranhas_nao_quebram(self):
        estranhas = [
            chamar("apagar_tudo"), chamar("consultar_numero"),
            chamar("consultar_numero", numero=["700123"]), chamar("buscar_ordens"),
            chamar("buscar_ordens", etapas=["Pintura"]), chamar(None), chamar(["x"]), "oi", {}]
        for estranha in estranhas:
            with self.subTest(estranha):
                resposta = self.responder("por que o pedido 700123 atrasou?", usa(estranha), FIM)
                self.assertIn("4 dias atrasado", resposta["resposta"])

    def test_resposta_que_nao_e_uma_lista_de_consultas(self):
        for conteudo in ("oi", "[]", "{}", '{"consultas": "ver_prioridades"}', None,
                         '{"consultas": [{"ferramenta": "consultar_numero", "numero": "XX-XX-'):
            with self.subTest(conteudo):
                resposta = self.responder(
                    "por que o pedido 700123 atrasou?", {"role": "assistant", "content": conteudo})
                self.assertEqual(self.nomes(resposta), [("consultar_numero", "codigo")])

    def test_filtro_inventado_na_busca_e_tirado(self):
        resposta = self.responder(
            "por que o corte está atrasado?",
            usa(chamar("buscar_ordens", etapas=["Corte", "Colagem"], situacoes=["Atrasada"])))
        self.assertEqual(
            resposta["consultas"][0]["argumentos"],
            {"etapas": ["Corte"], "situacoes": ["Atrasada"]})
        self.assertEqual({o["etapa"] for o in resposta["ordens"]}, {"Corte"})

    def test_escolha_invalida_mostra_todos_os_detalhes(self):
        for conteudo in ("oi", "[]", '{"fatos": "F1"}', '{"fatos": [["F1"], "F99"]}'):
            with self.subTest(conteudo):
                resposta = self.responder(
                    "por que o pedido 700123 atrasou?",
                    usa(chamar("consultar_numero", numero="700123")), FIM,
                    {"role": "assistant", "content": conteudo})
                self.assertIn("Etapas em aberto", resposta["resposta"])


class TestFerramentas(unittest.TestCase):

    def consultar(self, nome, ops=None, **argumentos):
        ops = dados() if ops is None else ops
        base = agente.Base(ops, regras.verificar_prazos(ops, HOJE, 3), HOJE)
        achado = agente.FERRAMENTAS[nome]["funcao"](base, **argumentos)
        return " ".join(achado["principais"]), " ".join(achado["detalhes"])

    def test_causa_so_aparece_se_existe_anotacao(self):
        # a API nao tem anotacoes: dizer "sem motivo" seria inventar
        principal, _ = self.consultar("consultar_numero", numero="700123")
        self.assertIn("Os motivos anotados não estão nesta consulta", principal)
        principal, _ = self.consultar(
            "consultar_numero", dados(motivo_anotado="Falta de chassi"), numero="700123")
        self.assertIn("Motivo anotado: Falta de chassi.", principal)
        principal, _ = self.consultar(
            "consultar_numero", dados(motivo_anotado=""), numero="700123")
        self.assertIn("Nenhum motivo foi anotado", principal)

    def test_prioridade_sem_motivo_precisa_de_anotacao(self):
        self.assertNotIn("sem motivo", " ".join(self.consultar("ver_prioridades")))
        self.assertIn(
            "sem motivo", " ".join(self.consultar("ver_prioridades", dados(motivo_anotado=""))))

    def test_pedido_terminado_no_prazo_ou_que_nao_existe(self):
        self.assertIn("não tem OP em aberto",
                      self.consultar("consultar_numero", numero="700170")[0])
        self.assertIn("Não achei o número 799999",
                      self.consultar("consultar_numero", numero="799999")[0])
        self.assertIn("não está atrasado",
                      self.consultar("consultar_numero", numero="700160")[0])

    def test_numero_da_ordem_e_da_op(self):
        for numero in ("900001", "90000101040"):
            principal, _ = self.consultar("consultar_numero", numero=numero)
            self.assertIn("A ordem 900001 está 4 dias atrasada", principal)

    def test_nova_data_vale_mais_que_a_da_planilha(self):
        ops = [op("900001", "700123", "Corte", -4)]
        prazos = regras.verificar_prazos(ops, HOJE, 3)
        prazos[0].update(dias=5, prazo=HOJE + datetime.timedelta(days=5), situacao="No prazo")
        achado = agente.consultar_numero(agente.Base(ops, prazos, HOJE), "700123")
        self.assertIn("vence em 5 dias (22/12): não está atrasado", achado["principais"][0])

    def test_apontamento_esquecido(self):
        principal, _ = self.consultar("consultar_numero", numero="700150")
        self.assertIn("pode ser só falta de apontar", principal)
        principal, _ = self.consultar("ver_apontamentos_esquecidos")
        self.assertIn("90000201020", principal)

    def test_op_marcada_na_tela_nao_e_dada_como_apontada(self):
        # a tela tira da lista as excluidas e finalizadas, mas elas continuam com saldo
        base = agente.Base(dados(), [], HOJE)
        principal = " ".join(agente.consultar_numero(base, "700123")["principais"])
        self.assertIn("excluída ou finalizada", principal)
        self.assertNotIn("já foi apontado", principal)
        self.assertIn("Não achei", agente.ver_apontamentos_esquecidos(base)["principais"][0])

    def test_caminhao(self):
        principal, _ = self.consultar("ver_caminhao")
        self.assertIn("terça, 22/12", principal)
        self.assertIn("2 pedidos", principal)

    def test_busca(self):
        principal, _ = self.consultar(
            "buscar_ordens", etapas=["Costura"], situacoes=["Atrasada"])
        self.assertIn("2 OPs", principal)

    def test_sem_dados(self):
        for nome, argumentos in (
                ("ver_prioridades", {}), ("ver_caminhao", {}),
                ("ver_apontamentos_esquecidos", {}), ("buscar_ordens", {"etapas": ["Corte"]}),
                ("consultar_numero", {"numero": "700123"})):
            with self.subTest(nome):
                self.assertTrue(self.consultar(nome, [], **argumentos)[0])


class TestCaminho(unittest.TestCase):

    def test_quais_perguntas_vao_para_o_agente(self):
        for pergunta, _ in avaliar.CASOS_COMPOSTOS + avaliar.CASOS_COMPOSTOS_NOVOS:
            with self.subTest(pergunta):
                self.assertTrue(perguntas.eh_composta(pergunta))
        for pergunta in ("quais pedidos estão atrasados?", "tudo do corte", "por que o céu é azul?",
                         "como está o pedido 700123?", "o pedido mais urgente", "oi, tudo bem?"):
            with self.subTest(pergunta):
                self.assertFalse(perguntas.eh_composta(pergunta))


class TestAvaliacaoComposta(unittest.TestCase):

    def test_modelo_perfeito_acerta_todos(self):
        # as consultas esperadas tem que passar pela validacao do agente
        for pergunta, esperadas in avaliar.CASOS_COMPOSTOS + avaliar.CASOS_COMPOSTOS_NOVOS:
            chamadas = [chamar(nome, **argumentos) for nome, argumentos in esperadas]
            with self.subTest(pergunta), mock.patch.object(
                    perguntas, "conversar", side_effect=[usa(*chamadas), FIM]):
                self.assertTrue(avaliar.igual_composta(avaliar.consultas_do_modelo(pergunta), esperadas))

    def test_palavras_nao_resolvem_todos(self):
        certas = sum(avaliar.igual_composta(agente.consultas_certas(p), e)
                     for p, e in avaliar.CASOS_COMPOSTOS)
        self.assertLess(certas, len(avaliar.CASOS_COMPOSTOS))

    def test_casos_nao_estao_nos_exemplos(self):
        exemplos = {pergunta for pergunta, _ in agente.EXEMPLOS}
        casos = avaliar.CASOS_COMPOSTOS + avaliar.CASOS_COMPOSTOS_NOVOS
        self.assertFalse(exemplos & {pergunta for pergunta, _ in casos})

    def test_consulta_a_mais_e_erro(self):
        certa = ("ver_caminhao", {})
        self.assertTrue(avaliar.igual_composta([certa], [certa]))
        self.assertFalse(avaliar.igual_composta([certa, ("ver_prioridades", {})], [certa]))


if __name__ == "__main__":
    unittest.main()
