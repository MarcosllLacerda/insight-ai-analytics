# Trabalho no Insight

Use o checkout existente, a menos que a tarefa solicite outro. O código usa nomes técnicos em inglês e a interface usa português brasileiro. Preserve a licença MIT.

- Backend em `backend/insight` e interface em `frontend/src`.
- Execute `uv sync --locked` e `npm --prefix frontend ci`.
- Verifique ingestão, isolamento, SQL e evidências com `uv run --locked pytest -q`.
- Verifique a interface com `npm --prefix frontend run build` e os testes Playwright contra a aplicação iniciada.
- Projete consultas de usuário e de IA para passar pela política central em `sql.py`. Nunca registre valores de credenciais.
- Ao alterar dados ou métricas de demonstração, atualize os contratos em `demo.py` e nos benchmarks e registre a evidência da execução.
