# PostgreSQL Healthcheck

[![GitHub](https://img.shields.io/badge/GitHub-salatielborges%2Fpghealthcheck-blue?logo=github)](https://github.com/salatielborges/pghealthcheck)

Sistema completo de auditoria do PostgreSQL com interface web (Vue 3 + FastAPI).

Compatível com **PostgreSQL 13, 14, 15, 16 e 17**.

---

## O que faz

- Coleta ~30 métricas via `pg_catalog` e `pg_stat_*` (Fase 1 — rápida)
- Analisa bloat real de índices com `pgstatindex()` (Fase 2)
- Analisa dead tuples com `pgstattuple()` (Fase 3)
- Gera diagnóstico automático de saúde (crítico / atenção / saudável)
- Gera scripts prontos: `reindex.sql`, `vacuum.sql`, `analyze.sql`
- Exporta relatório HTML offline e CSV

Todos os scripts de coleta são **somente leitura** — nenhum DDL ou DML é executado automaticamente.

---

## Início rápido — Docker Compose

```bash
# 1. Clonar
git clone https://github.com/salatielborges/pghealthcheck.git
cd pghealthcheck

# 2. Configurar
cp .env.example .env
# Edite .env com suas credenciais de acesso ao sistema

# 3. Criar pasta de dados
mkdir -p data

# 4. Subir
docker compose up --build -d

# 5. Acessar
# http://localhost:3000
```

---

## Configuração (.env)

```env
# Chave secreta JWT — gere com:
# python3 -c "import secrets; print(secrets.token_urlsafe(32))"
SECRET_KEY=troque-isso-por-uma-chave-segura

# Login no frontend
ADMIN_USER=admin
ADMIN_PASSWORD=troque-essa-senha

# Tempo de expiração do token (horas)
JWT_EXPIRE_HOURS=8

# CORS — domínio onde o frontend é acessado
# Em produção: https://pgaudit.suaempresa.com
ALLOWED_ORIGIN=http://localhost:3000

# Thresholds (ajustáveis também pela UI)
PGSTATINDEX_MIN_SIZE_MB=512
PGSTATTUPLE_TOP_N=50
BLOAT_THRESHOLD_PCT=30
DEAD_TUPLE_THRESHOLD=10000
UNUSED_INDEX_MIN_SIZE_MB=10
TOP_N=50
```

---

## Exposição via nginx (produção)

O backend **não expõe porta** externamente — só o frontend na porta 3000 é acessível. Aponte seu nginx externo para ele:

```nginx
server {
    listen 80;
    server_name pgaudit.suaempresa.com;

    location / {
        proxy_pass http://localhost:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Com HTTPS, use Certbot/Let's Encrypt e defina `ALLOWED_ORIGIN=https://pgaudit.suaempresa.com` no `.env`.

---

## Fases da auditoria

| Fase | Scripts | Descrição | Tempo estimado |
|------|---------|-----------|----------------|
| 1 | 01–06, 09–29, 30 | Catálogo e estatísticas do pg_catalog | 2–5 min |
| 2 | 07 | `pgstatindex()` em índices > threshold (padrão 512 MB) | ~12s por índice |
| 3 | 08 | `pgstattuple()` nas top N tabelas por dead tuples | Varia |

---

## Thresholds configuráveis

| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `pgstatindex_min_size_mb` | 512 | Tamanho mínimo para rodar pgstatindex |
| `pgstattuple_top_n` | 50 | Top N tabelas para pgstattuple |
| `bloat_threshold_pct` | 30 | % de bloat para incluir no reindex.sql |
| `dead_tuple_threshold` | 10000 | Dead tuples mínimo para incluir no vacuum.sql |
| `unused_index_min_size_mb` | 10 | Tamanho mínimo para reportar índice não usado |
| `top_n` | 50 | Tamanho dos rankings nas tabelas |

---

## Extensões do PostgreSQL necessárias

| Extensão | Obrigatória | Uso |
|----------|-------------|-----|
| `pgstattuple` | Não | Fase 2 (pgstatindex) e Fase 3 (pgstattuple) |
| `pg_stat_statements` | Não | Script 13 — top queries por tempo de execução |

Sem as extensões, as fases correspondentes são puladas automaticamente.

---

## Segurança

### Implante SEMPRE dentro da rede interna

> **Esta ferramenta acessa diretamente os bancos de dados PostgreSQL de produção.**
> Execute-a somente em uma máquina que já está na mesma rede privada dos bancos (mesma VPC, VLAN ou subnet interna).
> **Nunca exponha o servidor diretamente à internet sem proteção adequada.**

Checklist mínimo antes de expor o frontend via DNS público:

- [ ] A VM/container roda **dentro da rede interna** que enxerga os bancos de dados
- [ ] O acesso externo ao frontend passa por **HTTPS** (Certbot/Let's Encrypt ou certificado corporativo)
- [ ] `ALLOWED_ORIGIN` no `.env` aponta para o domínio HTTPS correto
- [ ] A porta 8000 do backend **não está aberta** no firewall da VM — somente a 3000 (nginx)
- [ ] Acesso ao frontend é restrito por **VPN** ou IP allowlist no nginx/firewall externo sempre que possível
- [ ] `SECRET_KEY` e `ADMIN_PASSWORD` no `.env` são únicos e gerados aleatoriamente — nunca os padrões do exemplo

### Controles implementados

- **Senha do banco nunca é armazenada** — informada a cada auditoria, trafega apenas em memória
- Autenticação JWT para acesso ao frontend (usuário/senha configurados no `.env`)
- Rate limiting no login: 10 tentativas por IP em 5 minutos
- Backend sem porta exposta — acessível apenas pelo nginx interno

### Scripts de manutenção gerados — leia antes de executar

A ferramenta gera três arquivos prontos para download ao final de cada auditoria:

| Arquivo | Operação | Observação |
|---------|----------|------------|
| `reindex.sql` | `REINDEX INDEX CONCURRENTLY` | Não trava leituras, mas consome CPU e I/O. Pode demorar horas em índices grandes. |
| `vacuum.sql` | `VACUUM (ANALYZE)` | Leve, mas em tabelas muito grandes pode impactar I/O por tempo prolongado. |
| `analyze.sql` | `ANALYZE` | Rápido e seguro na maioria dos casos. |

**Antes de executar qualquer script:**

1. **Revise linha a linha** — confirme que os objetos listados pertencem ao banco correto e fazem sentido no contexto atual.
2. **Execute fora do horário de pico** — REINDEX CONCURRENTLY e VACUUM em tabelas grandes consomem recursos significativos.
3. **Nunca execute direto em produção sem homologar** — teste em ambiente de desenvolvimento ou staging quando possível.
4. **Monitore enquanto executa** — acompanhe CPU, I/O e locks ativos. Cancele com `SELECT pg_cancel_backend(pid)` se necessário.

> A geração dos scripts é automática e baseada em heurísticas. O julgamento final sobre o que executar, quando e em qual ordem é **sempre do DBA responsável**.

---

## Desenvolvimento local (sem Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate   # Windows (Git Bash)
# ou: source .venv/bin/activate  # Linux/macOS

pip install -r requirements.txt

export SECRET_KEY="dev-key"
export DATA_DIR="./data"
export ALLOWED_ORIGIN="http://localhost:5173"

uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# http://localhost:5173
# O Vite proxeia /api -> http://localhost:8000 automaticamente
```

---

## Estrutura do projeto

```
.
├── backend/
│   ├── app/
│   │   ├── routers/     audit, auth, connections, report, health
│   │   ├── services/    phase1, phase2, phase3, generator, runner
│   │   ├── main.py      FastAPI app
│   │   ├── storage.py   SQLite (histórico de auditorias)
│   │   └── auth.py      JWT
│   └── sql/             30 scripts SQL (somente leitura)
├── frontend/
│   └── src/
│       ├── views/       Dashboard, Nova Auditoria, Auditoria, Relatório, Conexões, Login
│       ├── stores/      Pinia (audit, connections, auth)
│       └── components/  SummaryCard, DataTable, ChartBar, ChartDonut
├── data/                SQLite + relatórios gerados (criado em runtime, no .gitignore)
└── docker-compose.yml
```

---

## Pipeline de versionamento

O projeto usa duas pipelines GitHub Actions:

### CI (`ci.yml`) — roda em PRs para `main` e pushes em `dev`

| Job | O que faz |
|-----|-----------|
| **Semgrep SAST** | Análise estática de segurança (Python, FastAPI, JS, secrets, OWASP Top 10) |
| **Frontend Build** | Instala dependências e executa `npm run build` |
| **Backend Lint** | Executa `ruff check` no código Python |

PRs só podem ser mergeados em `main` após todos os jobs passarem.

### Release (`release.yml`) — roda em pushes para `main`

Ao fazer merge de um PR (ou push direto) em `main`, a pipeline:

1. Lê a versão atual do arquivo `VERSION` (formato `MAJOR.MINOR.PATCH`)
2. Incrementa o **patch** automaticamente
3. Escreve a nova versão em `VERSION` e faz commit com a mensagem `chore: bump version to vX.Y.Z`
4. Cria uma **tag Git** `vX.Y.Z` no repositório

> Commits com a mensagem `chore: bump version` são ignorados pela pipeline para evitar loop infinito.

### Fluxo recomendado

```
dev  ──(push)──▶  CI (lint + build + SAST)
                         │ aprovado
                         ▼
main ──(merge)──▶  Release (bump patch + tag)
```

---

## Licença

MIT — veja [LICENSE](LICENSE).
