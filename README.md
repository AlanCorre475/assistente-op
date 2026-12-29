# Assistente de OP

Ferramenta de PCP (planejamento e controle da produção) que lê a planilha de ordens de
produção exportada do sistema, encontra problemas e responde perguntas em português usando
um LLM que roda no próprio computador.

Python, Streamlit, FastAPI, SQLite, openpyxl e Ollama.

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

O `perguntas_novas.py` tem 40 perguntas escritas antes de olhar as regras do `perguntas.py`, e o
código não foi ajustado depois de ver os erros. Medição de 29/12/2026, em 4 núcleos e sem placa de
vídeo:

| Perguntas novas | Só o código | `qwen2.5:1.5b` (atual) | `qwen2.5:7b` |
|---|---|---|---|
| Etapa e prazo (14) | 6 | 8 | 11 |
| Pedido e caminhão (9) | 8 | 8 | 8 |
| Motivo e ação (11) | 6 | 7 | 6 |
| Busca e fora do assunto (6) | 3 | 6 | 6 |
| **Total (40)** | **23** | **29** | **31** |
| Segundos por pergunta | menos de 0,1 | 2,5 | 8,8 |

- O LLM ajuda: são 6 acertos a mais com o modelo atual, principalmente para achar produto e OP pelo
  número.
- O modelo maior acertou só 2 a mais e demorou mais de 3 vezes o tempo. Com 40 perguntas, essa
  diferença é pequena para dizer que ele é melhor.
- Os motivos são reconhecidos só pelo código, então trocar o modelo não corrige frases como "o
  rodízio não chegou".

As 33 perguntas do `avaliar.py` serviram para ajustar o código. Nelas, o mesmo `qwen2.5:1.5b` acerta
33 de 33, e só o código acerta 28. A nota que vale é a das perguntas novas.

Como o assistente erra, a tela sempre mostra "Entendi assim". Para repetir a comparação:

```
ollama pull qwen2.5:7b
python avaliar.py --comparar
```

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
| `estilo.py` | Cores e visual da tela |
| `prioridades.py` | O que olhar primeiro |
| `api.py` | API |
| `pagina.py` | Página da API para uma pessoa ler |
| `regras.py` | Leitura da planilha e verificações |
| `acoes.py` | Anotações e conferência com a planilha seguinte |
| `validacao.py` | Confere datas e situações antes de salvar |
| `imprimir.py` | Excel da tabela, pronto para imprimir |
| `perguntas.py` | Pergunta, filtro e validação |
| `avaliar.py` | Mede os acertos e compara modelos |
| `perguntas_novas.py` | Perguntas de avaliação que não serviram para ajustar o código |
| `questionario.py` | Excel para a produção |
| `gerar_dados.py` | Cria as OPs inventadas |
