# Consultas de referência

Execute uma instrução por vez no SQL Studio. Cada consulta em [reference.sql](reference.sql) traz o grão e a interpretação do resultado. A conciliação espera 260 pedidos e zero diferenças. A consulta de completude espera 2.602 registros e quatro células sem região. Receita, rankings e percentis dependem dos dados sintéticos da seed 42017.

O motor aceita CTEs não recursivas. Para comparar meses, use apenas meses observados e trate o primeiro `LAG` como ausente.

`PYTHONPATH=backend uv run python scripts/evaluate.py` executa os casos de referência e a política SQL com resultados esperados independentes.
