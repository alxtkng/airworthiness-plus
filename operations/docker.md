# The Test Site in Docker

Date: 29 November 2026. Decision: `architecture/decisions/ADR-0016-test-site-in-docker.md` (Issue 190).

The test site of `test-site.md`, run with Docker on any computer or server in place of Render. It is the same image, the same start and the same sample organisation. **No real record is ever entered on it.** It is not the server.

## Status

Built and rehearsed in the build environment on 29 November 2026 (see Rehearsal). Not yet run on Alex King's computer. The Render test site is unchanged and still runs.

## What Runs

| Part | What It Is | Reached From |
|---|---|---|
| `proxy` | Caddy 2.11.9. Ends HTTPS; sends plain HTTP on to HTTPS | The browser, on ports 443 and 80 |
| `web` | The image built from `Dockerfile`, unchanged, started by the test site program (`test-site.md`, How It Starts) | The proxy only |
| `db` | PostgreSQL 18.7. Its owner of the tables, `airworthiness_owner`, is not a superuser, as on Render | The service only. No port is published |

| File | What It Is |
|---|---|
| `compose.yaml` | The whole set-up, as `render.yaml` is for Render. A test fails the build if the start command or the values it gives differ from `render.yaml` |
| `operations/docker/Caddyfile` | The proxy |
| `operations/docker/initdb/10-owner.sh` | Makes the owner of the tables and the database, once, when the database is first made |
| `operations/docker/make-env.sh` | Generates `.env`: the secrets |
| `.env` | The secrets. On the computer that runs the stack only. Never committed |

## Secrets

Made by `make-env.sh` on the computer that will use them, from the operating system's random source, 32 bytes each (`keys-and-secrets.md`, rule 1). None is typed, none is printed, and none is given to an assistant.

| Value in `.env` | What It Is For | Read By |
|---|---|---|
| `AIRWORTHINESS_SECRET_KEY` | The application's signing key, 80 characters | The service |
| `AIRWORTHINESS_DATABASE_PASSWORD` | The service's role | The service; set on the role by the owner's work |
| `AIRWORTHINESS_OWNER_PASSWORD` | The owner of the tables | The start, never the running service; the database, once, when it is made |
| `AIRWORTHINESS_DATABASE_SUPERUSER_PASSWORD` | The database's own superuser, used only to make the owner | The database, once, when it is made |
| `AIRWORTHINESS_TEST_SITE_ADMINISTRATOR_PASSWORD` | The sample Administrator's first password | The start, never the running service. Read by Alex King at the first sign-in |
| `AIRWORTHINESS_TEST_SITE_SECOND_ADMINISTRATOR_PASSWORD` | The second sample organisation's Administrator's first password. Always its own value | As above |

`.env` is readable by its owner only. `make-env.sh` refuses to replace one that exists, because the database was made with the passwords in it.

## Making It

Done once by Alex King, on the computer that will run it.

1. Install Docker Desktop from docker.com and start it.
2. Get the repository: `git clone https://github.com/alxtkng/airworthiness-plus.git`, then `cd airworthiness-plus`.
3. Generate `.env` by running `sh operations/docker/make-env.sh`. For a real name pointed at the computer, give it: `sh operations/docker/make-env.sh test.example.org`.
4. Build and start: `docker compose up --build --detach`. The first build takes several minutes.
5. See that all three are running: `docker compose ps`. `web` and `db` show as healthy.
6. Open `https://localhost`.

If something else on the computer uses port 443 or 80, set others before step 4: add `AIRWORTHINESS_HTTPS_PORT=8443` and `AIRWORTHINESS_HTTP_PORT=8080` to `.env`, and open `https://localhost:8443`. With other ports, the plain HTTP address sends the browser to port 443, so use the HTTPS address directly.

## The Certificate

For `localhost`, Caddy makes its own certificate authority. Until the computer trusts it, the browser shows a warning before the sign-in page. Either continue past the warning, or trust it once on a Mac:

1. `docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt caddy-root.crt`
2. Open `caddy-root.crt`. Keychain Access adds it. Open it there, choose Trust, and set When Using This Certificate to Always Trust. macOS asks for the computer's password.

The authority is made for this stack only and kept in its `proxy-data` volume. For a real name, Let's Encrypt is used and there is no warning.

## Signing In

As in `test-site.md`, Signing In, except that each first password is read from `.env` and not from Render:

1. `grep ADMINISTRATOR_PASSWORD .env` shows both first passwords. Use the first for `accountable.manager@your-organisation.example` and the second for `accountable.manager@second-organisation.example`.
2. Set up an authenticator application, then choose a new password, when asked.

Do this within 7 days of the database being made. After that the first password is refused, as every first password is.

## Everyday Use

| To | Run |
|---|---|
| See what is running | `docker compose ps` |
| Read the service's log | `docker compose logs web` |
| Stop it, keeping the database | `docker compose down` |
| Start it again | `docker compose up --detach` |
| Take the latest code from `main` | `git pull`, then `docker compose up --build --detach`. Migrations are applied at the start |

A start on a database that is already set up says Sample Organisation Already Set Up and changes nothing that is there.

## Making the Database Again

This deletes the sample database and everything entered on it, including authenticators set up and passwords chosen. It cannot be undone. Never run it as a way of restarting.

1. `docker compose down --volumes`. This deletes the database, and the proxy's certificate authority with it.
2. Move `.env` aside, then run step 3 of Making It again for new secrets.
3. `docker compose up --detach`.

## Removing It

`docker compose down --volumes`, then delete the folder. Nothing else depends on it.

## Moving From Render

There is nothing to move. The Render database holds the sample only, every start makes the sample from the code, and Render's database is closed to every address outside Render. The Docker test site is a new database with its own secrets and its own authenticators.

The Render test site keeps running until Alex King removes it (`test-site.md`, Removing It). Removing it deletes the Render database and cannot be undone. `render.yaml` stays in the repository until he says otherwise.

## Rehearsal, 29 November 2026

Run in the build environment with Docker Engine 29.9.3 and Compose, on ports 8443 and 8080. The image was built from the repository's `Dockerfile`, with one layer added in that environment only so the build could pass through its network proxy. That layer is in the build stage, not in the image that runs.

| Step | Result |
|---|---|
| `docker compose config` | No error |
| First start, empty database | All three healthy. Migrations applied; Service Role Made; Sample Organisation Set Up; Second Sample Organisation Set Up |
| The roles, read from the catalogue | `airworthiness_owner` owns the database, may create roles, is not a superuser and does not bypass row-level security. `airworthiness_service` has no power of its own |
| The running Gunicorn process, read from the operating system | No `AIRWORTHINESS_TEST_SITE_` value in its environment. User 10001 |
| Stop and start again, keeping the volume | No migrations to apply; Sample Organisation Already Set Up; Second Sample Organisation Already Set Up |
| A page over plain HTTP | 308 to HTTPS |
| A page over HTTPS | 302 to the sign-in page, with the security headers, HSTS and the content security policy |
| Sign-in as each Administrator with the generated first password | Accepted; the authenticator set-up page followed. Cookies `__Host-sessionid` and `__Host-csrftoken`, both secure |
| Sign-in with a wrong password | Refused |
| `/health/` | 200 |
| Another host name | Refused by the proxy; the service never sees it |
| The database's port, from outside | Not published |
| The address recorded for a sign-in | 172.19.0.1, the address the proxy saw, and not the proxy's own (172.19.0.4). The service takes the last entry of `X-Forwarded-For`, which Caddy set. In the build environment, as on Docker Desktop, a visitor from the same computer arrives from the Docker network's gateway, so that is the address the proxy sees. On a Linux server, a visitor's own address reaches the proxy |
| Memory | Service about 116 megabytes of 512; database about 59; proxy about 13 |
| The tests | 34 pass in `tests/test_test_site.py`, 5 of them new. Three faults planted one at a time (a changed start command, a password written into `compose.yaml`, the database's port published); each was caught |

The first build made `airworthiness_owner` the image's superuser. Seen in the catalogue, and changed before the rehearsal above, so that the owner is as Render's is.

## Not Yet Shown

| Expected | How It Is Shown |
|---|---|
| It runs on Alex King's computer with Docker Desktop | Making It, steps 1 to 6 |
| The address recorded for a visitor from another computer is that computer's own, now that the proxy is ours (ADR-0003 left this open) | On a Linux server only: Docker Desktop shows every visitor from its own gateway |
| A real name with a Let's Encrypt certificate | Only on a computer that the name points at, with ports 80 and 443 open to the internet |
