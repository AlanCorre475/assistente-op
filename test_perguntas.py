# Testes das perguntas. Nao precisam do Ollama: um servidor de mentira responde no lugar.

import datetime
import http.server
import io
import json
import random
import threading
import unittest

import acoes
import avaliar
import gerar_dados
import perguntas
import regras

HOJE = datetime.date(2026, 12, 17)


def filtro(**campos):
    return {**perguntas.filtro_vazio(), **campos}


class TestValidar(unittest.TestCase):

    def test_descarta_o_que_nao_existe(self):
        resposta = json.dumps({
            "etapas": ["Costura", "Pintura"], "situacoes": "Atrasada",
            "atraso_minimo": -5, "vence_em_ate": True, "texto": None, "apagar": "tudo"})
        self.assertEqual(perguntas.validar(resposta), filtro(etapas=["Costura"]))

    def test_resposta_que_nao_e_json(self):
        for resposta in ("Claro! Aqui estão as OPs", "[1, 2]", ""):
            self.assertEqual(perguntas.validar(resposta), filtro())


class TestAplicar(unittest.TestCase):

    def op(self, numero, etapa, dias, **extras):
        situacao = regras.situacao_do_prazo(
            {"entrega": HOJE + datetime.timedelta(days=dias)}, HOJE, 3)
        return {"numero": numero, "produto": "ZZA-AAA-10", "etapa": etapa, "dias": dias,
                "situacao": situacao, **extras}

    def setUp(self):
        self.ops = [
            self.op("1", "Costura", -5), self.op("2", "Costura", -2, tipo="Excluída"),
            self.op("3", "Corte", 0, motivo_anotado="Falta de outro material"),
            self.op("4", "Corte", 1), self.op("5", "Montagem", 8)]

    def numeros(self, **campos):
        return [op["numero"] for op in perguntas.aplicar(self.ops, filtro(**campos))]

    def test_filtros(self):
        self.assertEqual(self.numeros(etapas=["Costura"], situacoes=["Atrasada"]), ["1", "2"])
        self.assertEqual(self.numeros(atraso_minimo=3), ["1"])
        self.assertEqual(self.numeros(atraso_minimo=0), ["1", "2"])
        self.assertEqual(self.numeros(vence_em_ate=1), ["3", "4"])
        self.assertEqual(self.numeros(acoes=["Excluída"]), ["2"])
        self.assertEqual(self.numeros(motivos=["Falta de outro material"]), ["3"])
        self.assertEqual(self.numeros(texto="zza-aaa"), ["1", "2", "3", "4", "5"])

    def test_descrever(self):
        self.assertEqual(
            perguntas.descrever(filtro(etapas=["Corte"], atraso_minimo=3)),
            "etapa: Corte; atraso de 3 dia(s) ou mais")
        self.assertEqual(perguntas.descrever(filtro()), "")


class TestCompletar(unittest.TestCase):

    def completar(self, pergunta, **campos):
        # HOJE e quinta, 17/12/2026
        return perguntas.completar(pergunta, filtro(**campos), HOJE)

    def test_pedido_ou_estoque(self):
        self.assertEqual(self.completar("quais são de estoque?"), filtro(destino="Estoque"))
        self.assertEqual(
            self.completar("tira o que é estoque e mostra os pedidos"), filtro(destino="Pedido"))
        self.assertEqual(
            self.completar("como está o pedido 700123?", texto="700123"),
            filtro(destino="Pedido", pedido="700123"))
        # sem a palavra pedido, o numero e da ordem
        self.assertEqual(
            self.completar("como está a ordem 900015?", texto="900015"), filtro(texto="900015"))

    def test_motivo(self):
        casos = {
            "parados por falta de chassi": ["Falta de chassi"],
            "quais estão SEM RODÍZIOS?": ["Falta de rodízio ou sapata"],
            "falta espuma ou tecido?": ["Falta de tecido", "Falta de espuma"],
            "atrasou por falta de material": acoes.FALTAS,
            "a máquina de tecido quebrou": ["Máquina parada"],
            "como anda a espuma?": [],
            "o que falta cravar?": [],
            "qual o salário do pessoal da costura?": []}
        for pergunta, motivos in casos.items():
            with self.subTest(pergunta):
                self.assertEqual(self.completar(pergunta)["motivos"], motivos)

    def test_caminhao(self):
        self.assertEqual(
            self.completar("o que vai no próximo caminhão?"),
            filtro(destino="Pedido", caminhao=datetime.date(2026, 12, 22)))
        self.assertEqual(
            self.completar("o que ficou fora do último caminhão?")["caminhao"],
            datetime.date(2026, 12, 16))

    def test_tira_o_que_o_modelo_inventou(self):
        # erros reais do qwen2.5:1.5b na medicao de 24/12/2026
        casos = [
            ("quais pedidos estão atrasados?", {"atraso_minimo": 3},
             filtro(destino="Pedido", situacoes=["Atrasada"])),
            ("como está o pedido 700123?", {"etapas": ["Colagem", "Costura"]},
             filtro(destino="Pedido", pedido="700123")),
            ("tem pedido parado na costura?", {"etapas": ["Costura"], "situacoes": ["No prazo"]},
             filtro(destino="Pedido", etapas=["Costura"])),
            ("quais eu marquei como excluída?",
             {"acoes": ["Excluída"], "situacoes": ["Atrasada"]}, filtro(acoes=["Excluída"])),
            ("o que vence hoje?", {"vence_em_ate": 1}, filtro(situacoes=["Vence hoje"])),
            ("o que está no prazo na colagem?", {"etapas": ["Colagem"]},
             filtro(etapas=["Colagem"], situacoes=["No prazo"]))]
        for pergunta, do_modelo, esperado in casos:
            with self.subTest(pergunta):
                self.assertEqual(self.completar(pergunta, **do_modelo), esperado)

    def test_montagem_e_o_produto_final(self):
        self.assertEqual(
            self.completar("o que falta na montagem?")["etapas"], ["Produto final"])

    def test_atrasada_que_o_modelo_esqueceu(self):
        self.assertEqual(self.completar("corte atrasados")["situacoes"], ["Atrasada"])
        self.assertEqual(self.completar("atrasado 2 dias", atraso_minimo=2)["situacoes"], [])
        self.assertEqual(
            self.completar("quais não estão atrasadas?")["situacoes"],
            ["Vence hoje", "Vence logo", "No prazo"])

    def test_erro_de_digitacao(self):
        casos = {
            "pedidos atrazados ": "pedidos atrasados",
            "tem PEDDO na costrura?": "tem pedido na costura",
            "falta chasi": "falta chassi",
            "o que está pronto": "o que esta pronto",
            "produto ZZA-BBB-10": "produto zza-bbb-10"}
        for pergunta, esperado in casos.items():
            with self.subTest(pergunta):
                self.assertEqual(perguntas.corrigir(pergunta), esperado)

    def test_numero_de_dias(self):
        casos = {
            "mais de 3 dias de atraso": filtro(atraso_minimo=4),
            "atrasado 2 dias ou mais": filtro(atraso_minimo=2),
            "vence em até 5 dias": filtro(vence_em_ate=5),
            "as 5 mais atrasadas": filtro(limite=5),
            "pedido mais atrasado": filtro(destino="Pedido", limite=1),
            "atrasadas sem motivo": filtro(sem_motivo=True)}
        for pergunta, esperado in casos.items():
            with self.subTest(pergunta):
                recebido = {**self.completar(pergunta), "situacoes": []}
                self.assertEqual(recebido, esperado)

    def test_limite_mostra_as_piores(self):
        ops = [{"numero": str(d), "situacao": "Atrasada", "dias": -d} for d in (1, 9, 4, 7)]
        achadas = perguntas.aplicar(ops, self.completar("as 2 mais atrasadas"))
        self.assertEqual([op["numero"] for op in achadas], ["9", "7"])

    def test_texto_ao_acaso_nunca_quebra(self):
        sorteio = random.Random(1)
        letras = "abc pedido atrasado 700123 %'\"<>*_[]()\\\n\tçãé🚚0123456789-/?"
        for _ in range(3000):
            pergunta = "".join(sorteio.choices(letras, k=sorteio.randint(0, 60)))
            recebido = self.completar(pergunta)
            perguntas.descrever(recebido)
            perguntas.aplicar([], recebido)

    def test_aplicar_e_descrever(self):
        def op(numero, pedido, dias):
            return {"numero": numero, "pedido": pedido, "produto": "A", "etapa": "Corte",
                    "entrega": HOJE + datetime.timedelta(days=dias)}
        ops = [op("1", "700101", -2), op("2", "700102", 9), op("3", "Estoque", 0), op("4", "", 0)]

        def numeros(pergunta):
            return [o["numero"] for o in perguntas.aplicar(ops, self.completar(pergunta))]
        self.assertEqual(numeros("os pedidos"), ["1", "2"])
        self.assertEqual(numeros("estoque"), ["3"])
        self.assertEqual(numeros("pedido 700102"), ["2"])
        self.assertEqual(numeros("próximo caminhão"), ["1"])
        self.assertEqual(
            perguntas.descrever(self.completar("próximo caminhão")),
            "só pedidos; entrega até o caminhão de terça, 22/12")
        self.assertEqual(
            perguntas.descrever(self.completar("pedidos por falta de material")),
            "só pedidos; motivo: falta de qualquer material")


class TestOllama(unittest.TestCase):

    def setUp(self):
        self.original = perguntas.ENDERECO

    def tearDown(self):
        perguntas.ENDERECO = self.original

    def test_envia_so_a_pergunta_e_le_a_resposta(self):
        recebidos = []

        class Falso(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = self.rfile.read(int(self.headers["Content-Length"]))
                recebidos.append((self.path, json.loads(corpo)))
                resposta = json.dumps({"message": {"content": json.dumps({"etapas": ["Corte"]})}})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(resposta.encode())

            def log_message(self, *args):
                pass

        servidor = http.server.HTTPServer(("127.0.0.1", 0), Falso)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        perguntas.ENDERECO = f"http://127.0.0.1:{servidor.server_port}"
        texto = perguntas.perguntar_ao_modelo("tudo do corte")
        servidor.shutdown()
        servidor.server_close()

        self.assertEqual(perguntas.validar(texto), filtro(etapas=["Corte"]))
        caminho, pedido = recebidos[0]
        self.assertEqual(caminho, "/api/chat")
        self.assertEqual(pedido["messages"][-1]["content"], "tudo do corte")
        self.assertEqual(pedido["format"], perguntas.FORMATO)

    def test_ollama_desligado_avisa(self):
        perguntas.ENDERECO = "http://127.0.0.1:9"
        with self.assertRaises(ConnectionError):
            perguntas.perguntar_ao_modelo("oi")


class TestAvaliar(unittest.TestCase):

    def test_casos_usam_valores_que_existem(self):
        # com a resposta certa do modelo, todos os casos tem que passar
        for pergunta, esperado in avaliar.CASOS + avaliar.CASOS_PCP:
            completo = filtro(**esperado)
            do_modelo = {c: completo[c] for c in perguntas.FORMATO["required"]}
            recebido = perguntas.completar(
                pergunta, perguntas.validar(json.dumps(do_modelo)), avaliar.HOJE)
            self.assertTrue(avaliar.igual(recebido, esperado), pergunta)

    def test_casos_nao_estao_nos_exemplos(self):
        exemplos = {pergunta for pergunta, _ in perguntas.EXEMPLOS}
        casos = avaliar.CASOS + avaliar.CASOS_PCP
        self.assertFalse(exemplos & {pergunta for pergunta, _ in casos})

    def test_jeitos_diferentes_de_dizer_atrasada(self):
        self.assertTrue(avaliar.igual(filtro(atraso_minimo=1), {"situacoes": ["Atrasada"]}))
        self.assertFalse(avaliar.igual(filtro(), {"situacoes": ["Atrasada"]}))


class TestDadosInventados(unittest.TestCase):

    def test_tem_um_exemplo_de_cada_problema(self):
        agora = datetime.datetime(2026, 12, 17, 8, 0)
        conteudo = gerar_dados.gerar(agora)
        ops = regras.ler_planilha(io.BytesIO(conteudo))
        self.assertEqual(regras.ler_data_planilha(io.BytesIO(conteudo)), agora)
        numeros = [op["numero"] for op in ops]
        self.assertEqual(len(numeros), len(set(numeros)))
        situacoes = {op["situacao"] for op in regras.verificar_prazos(ops, HOJE, 3)}
        self.assertEqual(situacoes, set(regras.SITUACOES))
        self.assertTrue(any(regras.eh_pedido(op) for op in ops))
        self.assertTrue(any(op["pedido"] == "Estoque" for op in ops))
        self.assertTrue(regras.apontamentos_esquecidos(ops))
        self.assertTrue(any(par["aberta"] for par in regras.possiveis_duplicadas(ops)))
        self.assertTrue(regras.filhas_faltando(ops))


class TestSemModelo(unittest.TestCase):
    # sem o LLM, um prazo ou numero ignorado daria uma resposta errada sem avisar

    def entender(self, pergunta):
        return perguntas.so_pelas_palavras(pergunta, datetime.date(2026, 7, 1))

    def test_prazo_escrito_em_palavras(self):
        for texto, dias in (("OPs de colagem que vencem amanhã", 1),
                            ("o que vence depois de amanhã?", 2),
                            ("o que vence esta semana?", 7),
                            ("entregas desta semana", 7)):
            with self.subTest(texto):
                self.assertEqual(self.entender(texto)["vence_em_ate"], dias)
        self.assertEqual(self.entender("OPs de colagem que vencem amanhã")["etapas"], ["Colagem"])

    def test_passado_nao_vira_prazo_futuro(self):
        for texto in ("o que venceu semana passada?", "o que venceu esta semana?",
                      "OPs vencidas esta semana", "atrasadas desta semana"):
            with self.subTest(texto):
                self.assertIsNone(self.entender(texto)["vence_em_ate"])

    def test_numero_da_op_e_codigo_do_produto(self):
        self.assertEqual(self.entender("como está a OP 90000801002?")["texto"], "90000801002")
        self.assertEqual(self.entender("90000801002")["texto"], "90000801002")
        self.assertEqual(self.entender("OPs do produto ZZB-BBB-99")["texto"].upper(), "ZZB-BBB-99")
        self.assertEqual(self.entender("como está o pedido 700108?")["texto"], "")


if __name__ == "__main__":
    unittest.main()
