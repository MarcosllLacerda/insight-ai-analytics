# Trilha de aprendizado

## Do arquivo ao catálogo

Abra os notebooks 01 e 02. A inferência preserva zeros à esquerda nos identificadores. Polars aplica expressões colunares, Arrow representa dados em memória e Parquet os guarda no disco. Refaça a ingestão de um CSV com delimitador diferente e compare o esquema, o resultado e o SHA-256. Pergunta de entrevista: qual é a vantagem da projeção colunar? Resposta: consultas que precisam de poucas colunas podem ler e descompactar menos dados.

## Qualidade, profiling e estatística

Execute os notebooks 03 a 06. Calcule completude com `100 × (1 − ausentes / células)` e verifique que quatro regiões ausentes não equivalem a quatro linhas duplicadas. Crie uma regra de preenchimento e uma de unicidade. Compare o IQR com o Z-score após aumentar os extremos. Pergunta de entrevista: correlação alta indica causa? Resposta: uma associação pode refletir fatores de confusão, dependência temporal ou seleção amostral.

## SQL, reconciliação e lineage

Use o notebook 07 e [reference.sql](../sql/reference.sql). Some itens no grão de pedido antes de relacionar pagamentos. Compare a contagem antes e depois de um JOIN e verifique unicidade em cada lado. Em Meus dados, remova duplicatas como derivação e compare versão, hash e origem. Pergunta de entrevista: quando SUM após um JOIN duplica receita? Resposta: quando o lado relacionado tem várias linhas por chave e a métrica já estava agregada à chave do outro lado.

## Contexto, tokens e avaliação

Nos notebooks 08 a 10, modele a saída JSON com Pydantic, varie a pergunta e verifique a AST. Tokens são unidades do modelo para medir entrada e saída. A janela de contexto limita o tamanho aceito. A aplicação envia esquema e definições, reserva orçamento, valida SQL e exibe valores calculados. Crie um caso ambíguo e outro que peça uma ação administrativa. Defina o resultado esperado antes de tentar uma chamada com Groq.

## API, React e operação

Abra o OpenAPI em `/api/docs` e compare a consulta no navegador com o registro em Histórico. React Query gerencia revalidação do catálogo e Vite serve o frontend em desenvolvimento. Compare o p95 do benchmark em processo com uma consulta via API, que também paga o custo de iniciar o worker. Rode o Compose e confirme que o volume retém os dados após reiniciar o contêiner.
