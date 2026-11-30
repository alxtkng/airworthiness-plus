# ADR-0016: The Test Site on Alex King's Own Computer

Status: **Proposed, 29 November 2026.** Alex King accepts it by merging the pull request that carries it. It replaces ADR-0003 once accepted.

Date: 29 November 2026

## Context

- ADR-0003 put the test site on Render's free plan. Render deletes a free database 30 days after it is made, and on 29 November 2026 it wrote that `airworthiness-plus-test-database` would be suspended on 20 December 2026 unless a paid plan was taken. Each remake brings the same warning 30 days later.
- Alex King asked on 29 November 2026 that the test site move from Render to Docker. It is a prototype for the MVP: it does not have to stay up while his computer is off. There is still no budget, and he wants no other company to hold it if that can be avoided.
- Docker Desktop is installed on his Mac and its engine is running. It is free for him under Docker's Personal plan. The Docker engine, its command line and Docker Compose are open source under the Apache 2.0 licence.
- Everything ADR-0003 asked of a test site still stands: the image the pipeline builds, unchanged; a PostgreSQL database with its two roles and an owner that is not a superuser; real HTTPS; no secret in the repository, none typed and none given to an assistant; the sample alone, never a real record.
- The server of ADR-0001 is still not rented. `operations/deployment.md` is unchanged.

## Options

### Option A. Stay on Render and Remake the Database Every 30 Days

- For: an address that anyone can open at any time. Nothing runs on his computer.
- Against: the database is lost each month and remade by hand. The site sleeps and takes a minute to wake. A second company holds the application and the sample, in Germany. The only way to stop the monthly remake is a paid plan.

### Option B. Pay for Render's Database

- Against: there is no budget. It does not answer what was asked.

### Option C. Docker Compose on His Own Computer

The image built from the `Dockerfile`, PostgreSQL 18 and a proxy that ends HTTPS, all started with `docker compose up` from `compose.yaml`. A public link for a demo is made only when asked for, by a Cloudflare quick tunnel.

- For: free, with no account at any host. The database is kept until he removes it. The image, the start and the two roles are those of the test site on Render, unchanged. The database and the service publish no port, so they are as closed as Render's were, and the proxy answers this computer alone. Every secret is generated on the computer that uses it, as rule 1 of `operations/keys-and-secrets.md` asks.
- Against: the test site is there only while his computer is on and Docker is running. The proxy's certificate is made on his computer, so a browser warns at first unless he trusts it. A public link changes each time it is made, and while it is open Cloudflare carries the traffic.

### Option D. A Self-Hosted Platform (Coolify, Dokploy) on a Rented Server

- Against: it needs a server, and there is no budget. It is what ADR-0001 expects for the live service once there is one, not the test site.

## Decision

Option C.

| Part | Choice | Reason |
|---|---|---|
| Where | Alex King's Mac, under Docker Desktop | Free, and already installed. Colima or Podman run the same file if Docker Desktop's terms ever stop suiting |
| Set-up | `compose.yaml` at the root of the repository | One file, reviewed like any other change, in place of `render.yaml` |
| Database | PostgreSQL 18.7, the image and digest the pipeline tests against. Its owner is not a superuser and may create roles (`operations/local-test-site/make-owner.sh`) | As on a hosted database; no port published |
| Start | `python -m airworthiness_plus.sample.test_site`, then the `Dockerfile`'s own command, unchanged | As on Render. A test fails the build if the two commands drift apart |
| Proxy | Caddy 2.11.9, pinned by digest, at https://localhost:8443 on this computer only (`operations/local-test-site/Caddyfile`) | Ends HTTPS, sets `X-Forwarded-Proto` and `X-Forwarded-For` itself, limits a request to 2 megabytes. Render's proxy did this before |
| Demo link | `docker compose --profile share up`: a Cloudflare quick tunnel, pinned by digest, with no account | Off unless asked for. Closed by stopping it |
| Secrets | Generated into `.env` by `scripts/local_test_site_env.py`, readable by his user alone, ignored by Git | None in the repository, none typed, none seen by an assistant |
| Deploys | By hand: `git pull`, then `docker compose up --build` | Nothing reaches the test site that he did not start |

## Consequences

- The database is no longer deleted every 30 days. Issue 100's monthly remake ends. A remake is still possible, and is the same two commands (`operations/test-site.md`).
- Render holds nothing once its service, database and Blueprint are deleted by Alex King, by the steps in `operations/test-site.md`. Nothing in the repository depends on Render after this change.
- The sample and the application no longer sit with a second company, and no network address of a visitor is logged outside the United Kingdom, except while a demo link is open (`operations/data-protection/record-of-processing.md`).
- Whoever can sign in to his Mac as him can read `.env`. That takes the place of whoever could sign in to the Render account.
- A change merged to `main` no longer reaches the test site by itself. That is a step he takes, and it is in `operations/test-site.md`.
- Anyone given the demo link can reach the sign-in page while it is open. Five failed sign-ins lock a user name for 15 minutes, as before.
- `src/airworthiness_plus/sample/test_site.py` no longer reads Render's host name. `tests/test_test_site.py` reads `compose.yaml` in place of `render.yaml`.

## What It Does Not Show

As ADR-0003: none of the 17 checks of the server and its reverse proxy, no backup and restore on the server, and no exit item of `assurance/readiness-review.md`. The proxy is Caddy on his computer, not the server's.

## Costs

| Item | Cost |
|---|---|
| Docker Desktop, Personal plan | Free while the business has fewer than 250 employees and less than $10 million in annual revenue |
| PostgreSQL, Caddy, Docker Compose | Free and open source |
| Cloudflare quick tunnel | Free, with no account. Cloudflare gives no promise that it stays up |
| Render | None once its resources are deleted |

## Open Before First Use

1. The first start on his Mac, an Apple silicon machine: the image builds for that machine, and the sign-in page appears at https://localhost:8443. Rehearsed on Linux, below; not yet seen on a Mac.
2. Whether a quick tunnel passes the visitor's host name on, so that the sign-in page appears at the `.trycloudflare.com` address and a form is accepted. Its entry in the proxy was tried from inside Docker's network; the tunnel itself was not opened from the build session.

## Rehearsal, 29 November 2026

Run in the build environment under Docker Engine 29.9.3 and Compose 5.7.1, from `compose.yaml` as committed, with a `.env` made by the script and thrown away after. The image was built from the `Dockerfile` with only the build environment's network certificate added to its first stage; the stage that runs is unchanged.

| Step | Result |
|---|---|
| `docker compose config` | No error. With `.env` absent it stops and names the script |
| First start, empty database | Owner made, not a superuser, may create roles. Database marked; migrations applied; Service Role Made; both sample organisations set up |
| First start with `REVOKE ALL … FROM PUBLIC` added to the owner's script | The service was refused by the database. The line was taken out: a hosted database does not do it |
| Second start | Service Role Password Set Again; both organisations Already Set Up |
| `docker compose down --volumes`, then up | The same as a first start: the remake works |
| The running Gunicorn process, read from `/proc` | Database user `airworthiness_service`; no `AIRWORTHINESS_TEST_SITE_` value and no owner-work flag |
| Ports published | 127.0.0.1:8443 alone. The database and the service publish none |
| https://localhost:8443/health/ | 200 |
| A page | 302 to the sign-in page; HSTS and `__Host-` cookies set, as on the server |
| Sign-in as the Administrator with the first password from `.env` | Accepted; the set-up page followed |
| A request sent with forged `X-Forwarded-Proto: http` and `X-Forwarded-For` | Answered over HTTPS without a redirect: the proxy set both itself |
| The tunnel's entry, `proxy:8080`, with a `.trycloudflare.com` host | 200. With any other host, 400 |
| `tests/test_test_site.py` | 32 pass. With three faults put into `compose.yaml` (a port open to the network, a changed start command, a typed secret), the three tests that read it failed |
