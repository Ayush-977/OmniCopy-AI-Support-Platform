# Deploy OmniCopy 2.1

This release targets one Linux server. The hosted preview uses scripted data. Accounts, team sharing, PostgreSQL, live chat and background processing run on your server. The local desktop launcher uses its own SQLite database.

## First installation

Use an empty installation or restore into a new deployment. Back up any existing database before upgrading. The production Compose project uses separate volumes from the development stack. Keep the server behind your access controls while testing.

1. Point a DNS hostname at the server. Allow inbound TCP 80 and 443 for Caddy. Restrict administrative access. Keep Docker, database, Redis and Chroma ports private. The API trusts forwarding headers from the isolated Compose network. Do not publish its port or attach untrusted containers.
2. Install Docker Engine with Compose v2 supporting the wait option, Python 3 and Git. Place the extracted project in /srv/omnicopy. For automated delivery, use a private Git checkout with the contents of the omnicopy folder at the repository root.
3. In the project root, substitute your hostname below. Enter the Groq key at the hidden prompt. This creates private files for this installation and refuses to overwrite them. Keep both files outside source control and back them up separately.

```sh
cd /srv/omnicopy
python3 ops/setup.py support.example.org
sh ops/deploy.sh
docker compose --env-file .env.production -f compose.production.yml exec api python -m ops.provision
```

4. Sign in over HTTPS. Registration is closed by default. Run the provisioning command once per new user. Create a team, invite a provisioned agent and send the single-use invitation through a private channel. A member can belong to one team at a time. Creating a team grants administration of that team only.
5. Generate a test report and a queued report, verify chat and check AI operations. On first use, the embedding model downloads to the shared model cache. Allow the download in staging or prepopulate the cache. Test with synthetic tickets before enabling real data.

## Configuration

Edit .env.production on the host and rerun the deployment script. Use URL-safe database passwords. Changing a PostgreSQL environment variable alone does not rotate the password of an existing volume.

| Setting | Behaviour |
| --- | --- |
| ALLOW_SIGNUP | Defaults to false in production. Account creation through the public API is disabled. |
| RETRIEVAL_MODE | auto uses MiniLM for natural language and blends BM25 for error codes. hybrid forces rank fusion. cross enables an additional FlashRank TinyBERT model download. |
| OMNICOPY_MODEL and EVALUATOR_MODEL | Use compatible Groq model identifiers. The evaluator defaults to the generation model. |
| MODEL_PRICES_JSON | Optional JSON mapping of full model names to two numbers, input and output USD per million tokens. Use current contract rates. Missing prices or usage leave the estimate blank. |
| OTEL_EXPORTER_OTLP_ENDPOINT | Optional trusted OTLP gRPC receiver. Spans contain stage and token metadata. Configure transport and retention for the destination. |
| METRICS_TOKEN | Must match ops/metrics.key. Rotate both together. The reverse proxy blocks the metrics route. |

The API limits login and registration attempts to 20 per IP per minute in server mode. Authenticated access is capped at 300 requests and 12 AI requests per account per minute. Redis failure closes access to limited routes. Report creation allows one active job per ticket. Abandoned jobs expire after 15 minutes when the owner checks operations or starts another report. Generation has a six-minute application deadline. Evaluation retries one transient failure with jitter. Each process pauses calls after six transient failures within 45 seconds. Streaming output is never automatically replayed.

## Monitoring

```sh
docker compose --env-file .env.production -f compose.production.yml --profile monitoring up -d
docker compose --env-file .env.production -f compose.production.yml ps
docker compose --env-file .env.production -f compose.production.yml logs --tail=60 api worker backup
```

Check /health/live for process availability and /health/ready for PostgreSQL, Redis and Chroma. Check worker health independently. Grafana listens on server loopback port 3000. Use an authenticated SSH tunnel and the generated admin password. The OmniCopy Prometheus source is provisioned for Explore. The following queries show request timing and errors for foreground model stages. Background calls are tracked in the owner's database history. Prometheus scrapes only the API process.

```promql
histogram_quantile(0.95, sum by (le, stage) (rate(omnicopy_model_seconds_bucket[5m])))
sum by (stage) (rate(omnicopy_model_seconds_count{status="error"}[5m]))
sum by (direction) (rate(omnicopy_model_tokens_total[5m]))
```

## Backups and recovery

A backup container writes a PostgreSQL custom archive at startup and every 24 hours. It checks the table of contents before renaming the temporary file and expires archives older than 14 days. Keep an encrypted off-host copy. The archive contains private support data. Ensure adequate disk space and monitor backup age. Rehearse the following restore test after your first migration and periodically afterward. Replace the example filename with an actual dump. The test creates a temporary database and drops only that temporary database.

```sh
docker compose --env-file .env.production -f compose.production.yml exec backup sh /backup.sh
docker compose --env-file .env.production -f compose.production.yml exec -T backup sh -s /backups/omni-TIMESTAMP.dump < ops/restore-check.sh
```

For full recovery, prepare a **fresh** host with empty Compose volumes, the appropriate secrets and the application revision matching the archive. Copy a trusted backup there. Start only PostgreSQL. Restore into the empty database before launching the API. Start the new services and rebuild the vector index. Keep the old host isolated until data and permissions have been verified. Redis jobs in flight must be resubmitted.

```sh
docker compose --env-file .env.production -f compose.production.yml up -d --wait postgres
docker compose --env-file .env.production -f compose.production.yml exec -T postgres pg_restore --exit-on-error --no-owner --no-acl -U omnicopy -d omnicopy < backups/omni-TIMESTAMP.dump
sh ops/deploy.sh
docker compose --env-file .env.production -f compose.production.yml exec api python reindex_tickets.py
```

## Continuous integration and release

Pushes and pull requests run tests, browser smoke checks, local retrieval and Compose validation. The manual deployment workflow requires a protected main branch, a configured production environment and three secrets. DEPLOY_TARGET contains user@host, DEPLOY_KEY is a dedicated SSH key, and SSH_KNOWN_HOSTS contains the independently verified host key. The host must already have a clean checkout at /srv/omnicopy, read access to its origin, Docker permissions and initialized production settings. The job fast-forwards only to the tested revision. The deployment script takes a fresh backup when the backup service is running.

For rollback, deploy a reviewed revert commit if the schema remains compatible. Otherwise recover the matching backup into an isolated stack and verify it before switching traffic. Avoid deleting persistent volumes during rollback.

## Release gate

Run the browser suite and reproduce the synthetic benchmark. Verify real model access, completed background jobs, access revocation, domain TLS, a restore drill and expected peak load on the target host. Set provider spending limits, data retention, incident alerts and off-host backups. Review dependency and image versions before exposing the service. This single-host configuration has no automatic failover.
