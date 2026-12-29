# Assistente de OP

Ferramenta de PCP (planejamento e controle da produção) que lê a planilha de ordens de
produção exportada do sistema, encontra problemas e responde perguntas em português usando
um LLM que roda no próprio computador.

Python, Streamlit, FastAPI, SQLite, openpyxl e Ollama.

**[Abrir a demonstração](https://assistente-op-gyrltcmhrcwodwvwybw2av.streamlit.app)**: roda no navegador, com dados inventados e
sem o LLM. Se o app estiver dormindo, clique para acordar e espere um pouco.

> Todos os dados deste repositório são inventados. Nenhuma planilha, produto ou ordem real
> foi publicada.

![Aba Prioridades com dados inventados](tela.png)

## O problema

Todo dia o PCP precisa descobrir quais ordens (OPs) estão atrasadas, quais a produção
esqueceu de apontar e quais foram abertas em duplicidade. Na planilha, isso é feito linha
por linha.

## O que faz

- Separa as OPs em atrasada, vence hoje, vence logo e no prazo.
- Lê na descrição se a OP é de um pedido ou do estoque, e mostra os pedidos primeiro.
- Mostra quais pedidos precisam ficar prontos para o próximo caminhão (terça e quarta).
- Guarda o motivo do atraso: falta de chassi, tecido ou espuma, máquina parada e outros.
- Aponta possíveis apontamentos esquecidos, ordens duplicadas e etapas que faltam.
- Guarda o que foi feito em cada OP e, **na planilha seguinte, confere se o sistema mudou mesmo**.
- Recusa data no passado e não deixa esconder uma OP atrasada trocando a situação na mão.
- Filtra por situação e gera um Excel formatado para imprimir.
- Gera um Excel por etapa para a produção informar o motivo do atraso e a nova previsão.
- **Aba Prioridades:** mostra o que olhar primeiro. Por exemplo, "Falta de chassi: 3 pedidos. 2 já
  estão atrasados e 1 pode perder o caminhão".
- Guarda as perguntas mais usadas, para repetir com um clique.
- Responde perguntas como "quais OPs de costura estão atrasadas há mais de 2 dias?".
- Tem uma API para outros programas consultarem as ordens.

## Como o LLM é usado

```
pergunta -> LLM -> filtro em JSON -> validação -> o código filtra as OPs -> tabela
```

- O LLM **não vê a planilha e não calcula nada**: só transforma a pergunta em filtro.
- O que tem palavra certa (pedido, estoque, caminhão, chassi) é código comum: não depende do LLM.
- O LLM às vezes inventa um filtro. O código tira o que não tem relação com a pergunta.
- Erro de digitação ("atrazados") é corrigido antes, por semelhança com as palavras conhecidas.
- As prioridades são conta, não LLM. Com o Ollama desligado, a tela ainda responde o que dá para
  entender pelas palavras.
- A resposta segue um formato fixo (JSON Schema) e o código descarta valor que não existe.
- A tela mostra "Entendi assim: ...", para a pessoa conferir antes de confiar.
- As datas e as regras são código comum, com testes. O LLM fica só onde há linguagem.

### Quanto ele acerta

O `avaliar.py` mede os acertos com o modelo de verdade (`qwen2.5:1.5b`), em 33 perguntas. Medição de 24/12/2026, antes dos
últimos ajustes.

| Versão | 14 primeiras | 19 do dia a dia |
|---|---|---|
| Só o LLM, com valores conferidos | 8 | - |
| Pedido, motivo e caminhão no código | 8 | 10 |
| Código tira o que o LLM inventa | 12 | 18 |

As correções foram feitas olhando estes erros, então o acerto com perguntas novas deve ser menor.
Por isso a tela sempre mostra "Entendi assim", e o `avaliar.py` mostra também a nota sem o LLM.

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

## Demonstração na internet

```
streamlit run demo.py
```

É a mesma tela, só com dados inventados e com as anotações separadas por visitante. O `app.py` é
para uma pessoa só, no próprio computador. O passo a passo para publicar está no
[PUBLICAR.md](PUBLICAR.md).

## API

```
uvicorn pagina:app
```

A página de testes fica em `http://localhost:8000/docs`.

| Pedido | O que devolve |
|---|---|
| `GET /saude` | Se a API está ligada |
| `GET /ordens` | Ordens em aberto, com filtro por `situacao`, `etapa` e `destino` |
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
| `demo.py` | Demonstração para a internet |
| `visitante.py` | Separa o banco de cada visitante na demonstração |
| `estilo.py` | Cores e visual da tela |
| `prioridades.py` | O que olhar primeiro |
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
