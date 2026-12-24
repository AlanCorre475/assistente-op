# Assistente de OP

Ferramenta de PCP (planejamento e controle da produção) que lê a planilha de ordens de
produção exportada do sistema, encontra problemas e responde perguntas em português usando
um LLM que roda no próprio computador.

Python, Streamlit, FastAPI, SQLite, openpyxl e Ollama.

> Todos os dados deste repositório são inventados. Nenhuma planilha, produto ou ordem real
> foi publicada.

## O problema

Todo dia o PCP precisa descobrir quais ordens (OPs) estão atrasadas, quais a produção
esqueceu de apontar e quais foram abertas em duplicidade. Na planilha, isso é feito linha
por linha.

## O que faz

- Separa as OPs em atrasada, vence hoje, vence logo e no prazo.
- Aponta possíveis apontamentos esquecidos, ordens duplicadas e etapas que faltam.
- Guarda o que foi feito em cada OP e, **na planilha seguinte, confere se o sistema mudou mesmo**.
- Recusa data no passado e não deixa esconder uma OP atrasada trocando a situação na mão.
- Filtra por situação e gera um Excel formatado para imprimir.
- Gera um Excel por etapa para a produção informar o motivo do atraso e a nova previsão.
- Responde perguntas como "quais OPs de costura estão atrasadas há mais de 2 dias?".
- Tem uma API para outros programas consultarem as ordens.

## Como o LLM é usado

```
pergunta -> LLM -> filtro em JSON -> validação -> o código filtra as OPs -> tabela
```

- O LLM **não vê a planilha e não calcula nada**: só transforma a pergunta em filtro.
- A resposta segue um formato fixo (JSON Schema) e o código descarta valor que não existe.
- A tela mostra "Entendi assim: ...", para a pessoa conferir antes de confiar.
- As datas e as regras são código comum, com testes. O LLM fica só onde há linguagem.

O modelo ainda pode entender errado uma pergunta. Por isso existe o `avaliar.py`, que mede
os acertos em 14 perguntas que não estão nos exemplos mostrados ao modelo.

No teste com o `qwen2.5:1.5b`, o modelo acertou 8 das 14 perguntas. Por isso a resposta sempre
mostra o que foi entendido.

## Como rodar

```
pip install -r requirements.txt
streamlit run app.py
```

Na primeira tela, clique em **Usar dados inventados**.

Para a aba **Perguntar**, instale o [Ollama](https://ollama.com) e baixe o modelo:

```
ollama pull qwen2.5:1.5b
python avaliar.py
```

No Windows, o `preparar.bat` faz essas etapas com dois cliques.

Para usar outro modelo, defina a variável de ambiente `OLLAMA_MODELO`.

## API

```
uvicorn pagina:app
```

A página de testes fica em `http://localhost:8000/docs`.

| Pedido | O que devolve |
|---|---|
| `GET /saude` | Se a API está ligada |
| `GET /ordens` | Ordens em aberto, com filtro por `situacao` e `etapa` |
| `GET /ordens/{numero}` | Uma ordem |
| `POST /perguntas` | Ordens de uma pergunta em português, com o que foi entendido |
| `GET /ver` | As mesmas ordens em uma página, para uma pessoa ler |

Exemplo: `GET /ordens?situacao=Atrasada&etapa=Costura`

| Erro | Quando acontece |
|---|---|
| 404 | A ordem não existe ou já foi encerrada |
| 422 | O pedido está errado: número fora do formato, etapa que não existe, pergunta não entendida |
| 503 | O Ollama está desligado |

A API só consulta, sem alterar nada, e usa apenas os dados inventados do `gerar_dados.py`.
Ela não tem login: foi feita para rodar no próprio computador.

## Testes

```
python -m unittest
```

Os testes não precisam do Ollama.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `app.py` | Tela |
| `api.py` | API |
| `pagina.py` | Página da API para uma pessoa ler |
| `regras.py` | Leitura da planilha e verificações |
| `acoes.py` | Anotações e conferência com a planilha seguinte |
| `validacao.py` | Confere datas e situações antes de salvar |
| `imprimir.py` | Excel da tabela, pronto para imprimir |
| `perguntas.py` | Pergunta, filtro e validação |
| `avaliar.py` | Mede os acertos do modelo |
| `questionario.py` | Excel para a produção |
| `gerar_dados.py` | Cria as OPs inventadas |
