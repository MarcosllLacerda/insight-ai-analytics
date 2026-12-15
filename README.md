# Insight AI Analytics

Workspace analítico local para importar, consultar, transformar e visualizar dados. Inclui três conjuntos sintéticos reproduzíveis e uma integração opcional com Groq para gerar SQL a partir de perguntas.

## Executar

Pré-requisitos: Python 3.11–3.13, uv e Node.js 22.12+.

```sh
uv sync --locked
npm --prefix frontend ci
uv run --locked python scripts/dev.py
```

Abra `http://127.0.0.1:3000` no computador que executa a aplicação. A API de desenvolvimento usa a porta 8004. Em Windows e Linux, o script Python inicia e encerra os processos. Use `npm --prefix frontend run build` e `uv run --locked python scripts/dev.py --api-only --api-port 3000` para servir o frontend compilado com FastAPI.

### Modos

| Modo | Como usar |
| --- | --- |
| Demonstração | Abra o Workspace Demo. Os indicadores vêm das tabelas sintéticas persistidas no primeiro início. |
| Local | Crie um workspace em Preferências e importe seus próprios arquivos. |
| Com IA | Configure `GROQ_API_KEY` no processo ou nas configurações seguras da nuvem. Defina `GROQ_MODEL` se necessário e autorize o contexto na interface. |

Consulte [.env.example](.env.example) para as variáveis aceitas. Para execução direta, exporte as variáveis no shell ou use `uv run --env-file` com um arquivo local. O Compose lê o arquivo local `.env` para interpolação. O volume local fica em `.insight/` por padrão. Faça backup de todo o diretório de dados. O histórico em Meus dados acompanha os lotes depois de recarregar a página. Use a opção de conservar originais durante a importação para permitir o download posterior pelo catálogo.

Para Docker, execute `docker compose up --build`. O Compose publica a porta somente na interface local. Em um ambiente com proxy TLS corporativo, o build direto aceita a CA gerenciada com `docker build --secret id=insight_ca,src="$SSL_CERT_FILE" -t insight-local .` em Bash. O arquivo permanece fora da imagem. O aplicativo é de usuário único. Consulte o [modelo de ameaças](docs/THREAT_MODEL.md) antes de expor o serviço.

## Validar

```sh
uv run --locked ruff check backend scripts
uv run --locked pytest -q
npm --prefix frontend run build
```

Com o aplicativo iniciado, execute `npx playwright install chromium` no diretório `frontend` e `npm --prefix frontend test` na raiz. Use `PLAYWRIGHT_BASE_URL` para outra porta. Para os notebooks, execute `uv sync --locked --group notebooks` e `uv run --locked --group notebooks python scripts/run_notebooks.py`.

Para o gerador e a avaliação, configure `PYTHONPATH=backend` no shell. Em PowerShell, use `$env:PYTHONPATH = 'backend'`. Em Bash, use `export PYTHONPATH=backend`.

```sh
uv run --locked python scripts/generate_demo.py
uv run --locked python scripts/evaluate.py
```

## Projeto

- [Arquitetura e decisões](ARCHITECTURE.md)
- [Especificação e estado da implementação](SPECIFICATION.md)
- [Dados demonstrativos e dicionário](docs/DATA_SOURCES.md)
- [Segurança e privacidade](docs/SECURITY.md)
- [Avaliação de SQL e IA](docs/EVALUATION.md)
- [Trilha de aprendizado](learning/README.md)
- [Relatório de entrega](docs/DELIVERY.md)

Licenciado sob [MIT](LICENSE).
