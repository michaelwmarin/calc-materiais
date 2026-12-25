# Como Contribuir

1. Faça um *fork* e crie uma branch a partir de `main`.
2. Preserve `require_admin`, validação Pydantic (incluindo `fields.py`), criptografia de segredos (`crypto.py`), `_ceil_clean()` em `calculator.py`/`aggregator.py`, `formatting.py` e os helpers `withBasePath()` e `frontend/src/lib/api.ts`.
3. Antes de abrir um *Pull Request*, rode os testes do backend (`docker build --target test -t calc-materiais-backend-test backend && docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend-test python -m pytest -v -p no:cacheprovider`), as verificações do frontend (`cd frontend && npm run typecheck && npm run lint && npm run build`) e confirme que `.env`, chaves, certificados e dumps não entram no diff.
