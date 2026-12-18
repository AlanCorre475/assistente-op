# Testes das perguntas. Nao precisam do Ollama: um servidor de mentira responde no lugar.

import datetime
import http.server
import io
import json
import threading
import unittest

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
            self.op("3", "Corte", 0, motivo_anotado="Falta de material"),
            self.op("4", "Corte", 1), self.op("5", "Montagem", 8)]

    def numeros(self, **campos):
        return [op["numero"] for op in perguntas.aplicar(self.ops, filtro(**campos))]

    def test_filtros(self):
        self.assertEqual(self.numeros(etapas=["Costura"], situacoes=["Atrasada"]), ["1", "2"])
        self.assertEqual(self.numeros(atraso_minimo=3), ["1"])
        self.assertEqual(self.numeros(atraso_minimo=0), ["1", "2"])
        self.assertEqual(self.numeros(vence_em_ate=1), ["3", "4"])
        self.assertEqual(self.numeros(acoes=["Excluída"]), ["2"])
        self.assertEqual(self.numeros(motivos=["Falta de material"]), ["3"])
        self.assertEqual(self.numeros(texto="zza-aaa"), ["1", "2", "3", "4", "5"])

    def test_descrever(self):
        self.assertEqual(
            perguntas.descrever(filtro(etapas=["Corte"], atraso_minimo=3)),
            "etapa: Corte; atraso de 3 dia(s) ou mais")
        self.assertEqual(perguntas.descrever(filtro()), "")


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
        for pergunta, esperado in avaliar.CASOS:
            completo = filtro(**esperado)
            self.assertEqual(perguntas.validar(json.dumps(completo)), completo, pergunta)

    def test_casos_nao_estao_nos_exemplos(self):
        exemplos = {pergunta for pergunta, _ in perguntas.EXEMPLOS}
        self.assertFalse(exemplos & {pergunta for pergunta, _ in avaliar.CASOS})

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
        self.assertTrue(regras.apontamentos_esquecidos(ops))
        self.assertTrue(any(par["aberta"] for par in regras.possiveis_duplicadas(ops)))
        self.assertTrue(regras.filhas_faltando(ops))


if __name__ == "__main__":
    unittest.main()
