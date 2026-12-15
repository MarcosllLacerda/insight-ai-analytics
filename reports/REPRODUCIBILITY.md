# Reprodutibilidade

A seed 42017 é compartilhada por aplicativo, gerador, testes e benchmark. Use `scripts/generate_demo.py` com `PYTHONPATH=backend` e compare as contagens e somas do manifesto. O setup usa `uv.lock` e `package-lock.json`. As capturas são exportadas a partir do build real pelo teste opt-in `capture.spec.ts`.
