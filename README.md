# LLM Gateway

A self-hosted LLM gateway built on [LiteLLM](https://github.com/BerriAI/litellm), fronting OpenAI and DeepSeek behind a single OpenAI-compatible API. Built as a hands-on learning project — every piece below was configured *and* verified with a real test, not just written into a config file and trusted.

## What it does

- **OpenAI-compatible API** — any OpenAI SDK client works against this gateway just by pointing `base_url` at it. No custom client library.
- **Model aliasing** — apps call logical names (`fast-model`, `cheap-model`, `balanced-model`), never a raw provider/model string. The alias is what stays stable; the real backend behind it can change.
- **Multi-provider routing** — aliases resolve across two providers (OpenAI direct, DeepSeek) via LiteLLM's Router.
- **Load balancing** — `balanced-model` maps to two deployments; the Router splits traffic between them (`simple-shuffle`), verified with 200 real requests read back from response headers.
- **Reliability chain** — bounded retries → fallback to a different deployment → per-deployment timeout, tested by deliberately forcing a timeout and watching the full chain fire in the debug logs.
- **Postgres-backed authentication** — a master key for admin operations (minting/revoking keys), individually revocable virtual keys for clients. All five states tested for real: valid, missing, invalid, freshly-issued, revoked.
- **Cost tracking** — per-request spend logged automatically to Postgres via LiteLLM's built-in pricing map.

## Not yet implemented

- **Rate limiting** — `rpm_limit`/`tpm_limit` exist on every virtual key but are unset. Would need Redis for a multi-instance deployment.
- **Cost tracking for DeepSeek** — `deepseek/deepseek-v4-flash` isn't in LiteLLM's built-in pricing map, so its requests log at `$0`. Fix is supplying `input_cost_per_token`/`output_cost_per_token` manually in `model_info`.
- Containerized deployment (Docker) — currently runs as a local process.

## Stack

- [LiteLLM Proxy](https://docs.litellm.ai/) — the gateway itself
- [uv](https://docs.astral.sh/uv/) — Python environment/dependency management
- PostgreSQL — virtual keys, spend logs (local instance; see note below)
- OpenAI + DeepSeek — the two providers currently configured

## Setup

1. **Install dependencies**
   ```bash
   uv sync
   uv run prisma generate --schema=.venv/Lib/site-packages/litellm/proxy/schema.prisma
   ```

2. **Configure environment** — copy `.env_example` to `.env` and fill in:
   ```
   OPENAI_API_KEY=       # your OpenAI key
   DEEPSEEK_API_KEY=     # your DeepSeek key
   DATABASE_URL=         # postgresql://user:password@host:port/dbname
   LITELLM_MASTER_KEY=   # a long random string — your admin credential, never share it
   ```
   A local PostgreSQL instance is what this was built and tested against — a cloud Postgres provider (e.g. Neon) is also supported by the config, but see the note below before choosing that path.

3. **Run the proxy**
   ```bash
   uv run litellm --config litellm_config.yaml --detailed_debug
   ```
   First run applies the Prisma schema migration automatically. Should end with:
   ```
   Application startup complete.
   Uvicorn running on http://0.0.0.0:4000
   ```

4. **Generate a virtual key** (requires the master key)
   ```bash
   curl -X POST http://localhost:4000/key/generate \
     -H "Authorization: Bearer <LITELLM_MASTER_KEY>" \
     -H "Content-Type: application/json" \
     -d '{"key_alias": "my-app"}'
   ```

5. **Call it**
   ```bash
   curl http://localhost:4000/chat/completions \
     -H "Authorization: Bearer <virtual-key-from-step-4>" \
     -H "Content-Type: application/json" \
     -d '{"model": "fast-model", "messages": [{"role": "user", "content": "Hello"}]}'
   ```

## Project structure

```
litellm_config.yaml   # model list, routing, retry/fallback/timeout, auth, DB
.env                  # secrets (gitignored) — see .env_example for the shape
client.py             # test client: basic calls, streaming, error handling,
                       # load-balance distribution test, latency percentiles
main.py               # unused uv scaffold stub — safe to delete
```

## A real note on cloud Postgres

This project originally targeted a cloud Postgres provider (Neon). It was abandoned after diagnosing a network-layer issue: the TCP handshake to Neon succeeded instantly, but the actual Postgres protocol/TLS exchange silently hung — confirmed by bypassing the ORM entirely and testing with raw `asyncpg`, on two different networks. Moved to a local Postgres instance instead, which sidesteps the network dependency entirely. Worth knowing if you hit the same symptom: a successful TCP connect does **not** mean the database connection actually works.

## License

Personal learning project — no license specified.
