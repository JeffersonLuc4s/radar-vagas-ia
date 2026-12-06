# Radar de Vagas de IA

> Coleta diária de vagas de tecnologia com extração por LLM e painel do que o mercado de dados/IA está pedindo.

🚧 **Projeto em construção.**

## Objetivo

Automatizar uma pesquisa que fiz manualmente com 4.228 vagas: coletar vagas de tecnologia todos os dias de fontes que permitem coleta (APIs públicas e RSS), usar um LLM para extrair dados estruturados de cada vaga (habilidades, nível, modalidade, salário, inglês exigido) e mostrar num painel o que o mercado está pedindo.

## Estrutura

```
backend/    API (FastAPI), coletores, extração com LLM
  app/      código da aplicação
  sql/      scripts SQL (schema e consultas)
  tests/    testes com pytest
frontend/   painel (Next.js)
data/       dados locais (não versionados)
docs/       decisões e diagramas
```

## Como rodar (até aqui)

Pré-requisito: Docker com Docker Compose.

```bash
cp .env.example .env        # preencha POSTGRES_PASSWORD
docker compose up -d        # sobe o Postgres e cria as tabelas na primeira vez
docker compose exec db psql -U radar -d radar -c '\dt'   # lista as tabelas
```

Coletar vagas (Python 3.12+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m app.collect        # baixa as vagas da Remotive e salva as novas
python -m app.extract --limit 20   # envia ao Claude Haiku só as vagas ainda não processadas
pytest                       # testes (os de banco rodam se DATABASE_URL estiver definido)
```

Os scripts em `backend/sql/init/` rodam só quando o volume do banco é criado. Para recriar do zero: `docker compose down -v && docker compose up -d`.

## Extração com LLM

Cada vaga é enviada ao Claude Haiku 5.5, que responde num JSON validado com Pydantic (nível, modalidade, inglês, salário, habilidades). O resultado fica na tabela `extractions`, cuja chave é o hash do conteúdo: uma vaga já processada nunca é enviada de novo, nem se reaparecer em outra fonte. Precisa de `ANTHROPIC_API_KEY` no `.env`.

## Fontes de dados

- [Remotive](https://remotive.com): API pública. Cada vaga aponta para a página original na Remotive, que é citada como fonte, como pedem os [termos da API](https://github.com/remotive-com/remote-jobs-api). No máximo uma coleta por dia.

## Licença

MIT
