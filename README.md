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

## Licença

MIT
