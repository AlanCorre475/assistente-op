# Como publicar a demonstração

A demonstração é o arquivo `demo.py`: a mesma tela do `app.py`, com três diferenças.

- Abre direto nos dados inventados e não aceita envio de planilha.
- Cada visitante tem um banco só dele, em uma pasta temporária. Ninguém vê a anotação do outro,
  e a pasta é apagada depois que ele sai (uns 2 minutos ou mais, quando chega outro visitante).
- Sem o Ollama, a aba **Perguntar** responde pelas palavras que o código conhece e avisa disso.

**Publique sempre o `demo.py`, nunca o `app.py`.** O `app.py` foi feito para uma pessoa só: na
internet, todos veriam e apagariam as anotações uns dos outros.

## Testar antes no computador

```
pip install -r requirements.txt
streamlit run demo.py
```

Abra o endereço também em uma janela anônima, anote uma OP em uma delas e confira que a outra
não mudou.

## Onde hospedar

Recomendação: **Streamlit Community Cloud**, que é gratuito e não precisa de configuração extra.
Valores conferidos na documentação em 29/12/2026. Eles mudam: confira de novo antes de publicar.

| Opção | Custo | Memória | Quando ninguém usa | LLM |
|---|---|---|---|---|
| [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) | Grátis | De 690 MB a 2,7 GB, aproximado | Dorme após 12 horas; o visitante clica para acordar | Não recomendado: memória sem garantia |
| [Render, plano grátis](https://render.com/docs/free) | Grátis, 750 horas por mês | [512 MB](https://render.com/pricing) | Dorme após 15 minutos; leva cerca de 1 minuto para voltar | Não cabe |
| [Hugging Face Spaces com Docker](https://huggingface.co/docs/hub/spaces-overview) | [Plano PRO, US$ 9 por mês](https://huggingface.co/pricing) | 16 GB, 2 vCPU | Dorme depois de um tempo sem uso | Deve caber, mas não foi testado |

O modelo `qwen2.5:1.5b` ocupa cerca de 1 GB só para baixar. Em um teste neste repositório, a
demonstração sem o LLM usou perto de 200 MB com 10 visitantes ao mesmo tempo.

## Passo a passo no Streamlit Community Cloud

1. Junte o pull request na branch `main`.
2. Entre em [share.streamlit.io](https://share.streamlit.io) com a sua conta do GitHub e autorize o
   acesso aos repositórios públicos. Não precisa liberar os privados.
3. Clique em **Create app** e depois em **Yup, I have an app**.
4. Preencha:
   - Repository: `AlanCorre475/assistente-op`
   - Branch: `main`
   - Main file path: `demo.py` (o site pode sugerir outro nome: troque)
   - App URL: o endereço que quiser, por exemplo `assistente-op`, se estiver livre
5. Em **Advanced settings**, escolha o Python **3.13**, o mesmo dos testes. O padrão do site é 3.12.
   Deixe **Secrets** vazio.
6. Clique em **Deploy** e espere alguns minutos.

## Depois de publicar

- Confira a faixa azul "Demonstração com dados inventados". Se aparecer um campo para enviar
  planilha, o arquivo escolhido foi o `app.py`: apague o app e crie de novo com o `demo.py`.
- Repita o teste da janela anônima no endereço publicado.
- Coloque o endereço no README e no currículo.
- Antes de uma entrevista, abra o endereço para o app não estar dormindo.
- Cada push na `main` atualiza a demonstração sozinho.

## Se quiser o LLM na demonstração

Em um servidor que tenha o Ollama e o modelo, defina `OLLAMA_ENDERECO` (e `OLLAMA_MODELO`, se for
outro). O `demo.py` passa a usar o modelo. Não exponha o Ollama direto na internet: ele deve ficar
acessível só para o app.
