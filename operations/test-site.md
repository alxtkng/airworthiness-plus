# The Test Site

Date: 29 November 2026. Decision: `architecture/decisions/ADR-0016-local-test-site.md`, which replaces ADR-0003 (Render).

## Status

Rehearsed in the build environment on 29 November 2026 (ADR-0016, Rehearsal). Not yet started on Alex King's Mac. What could not be tried is under Not Yet Shown.

Until 29 November 2026 the test site ran on Render's free plan. Render is taken down by the steps under Removing the Render Test Site. Nothing in the repository depends on it.

## What It Is

The service as the image builds it, run by Docker on Alex King's own computer, with the sample organisation of `design-system/SampleData.md` and no other record. It is for trying the service before the server exists. **No real record is ever entered on it.**

It is there while the computer is on and Docker is running, and not otherwise. It is not the server. `deployment.md` describes the server and is unchanged.

## What Runs

All of it is in `compose.yaml` at the root of the repository.

| Part | What It Is | Notes |
|---|---|---|
| The service | The image built from `Dockerfile`, unchanged | Publishes no port. Reached only through the proxy |
| The database | PostgreSQL 18.7, the image and digest the pipeline tests against | Publishes no port. Kept in the Docker volume `test-site-database` until it is removed. Its owner, `airworthiness_owner`, is not a superuser and may create roles (`local-test-site/make-owner.sh`) |
| The proxy | Caddy 2.11.9 (`local-test-site/Caddyfile`) | https://localhost:8443, on this computer only. Ends HTTPS and sends plain HTTP to port 8000 of the service. Sets `X-Forwarded-Proto` and `X-Forwarded-For` itself. Refuses a request over 2 megabytes |
| The demo link | A Cloudflare quick tunnel, only with `--profile share` | Off unless asked for. Its address ends `.trycloudflare.com` and changes each time |

Every image is pinned by digest (threat TH-061). A test fails the build if one is not.

## How It Starts

Nothing is typed into the container. So each time the service's container starts, `airworthiness_plus.sample.test_site` does the owner's work and then becomes the service:

1. `manage.py prepare_test_site` runs as the owner of the tables:
   - It refuses any database it did not find empty and mark as the test site's own.
   - It brings the tables up to date.
   - It makes the role the service signs in as, a member of `airworthiness_application` and nothing more, or sets that role's password again. An existing role that is anything else is refused.
   - It sets up the sample organisation, if it is not there, and the second sample organisation, if it is not there.
2. The service is started by the `Dockerfile`'s own command, in place of the program, with every `AIRWORTHINESS_TEST_SITE_` value removed from its environment. The running service holds its own role's credentials and no others (ADR-0002).

If step 1 fails, the service is not started: `docker compose up` shows the service's container as exited, and its log says why.

## Secrets

None is in the repository, none is typed by anyone, and none is given to an assistant. `scripts/local_test_site_env.py` generates each into `.env` at the root of the repository, on the computer that uses it. Git ignores `.env`. The file is readable by its user alone. The script never replaces a `.env` that is there, because the database keeps the passwords it was first given.

| Value | What It Is For | Who Can Read It |
|---|---|---|
| `AIRWORTHINESS_SECRET_KEY` | The application's signing key. 48 random bytes, 64 characters: the server's rule of 50 is kept | Whoever can sign in to the computer as Alex King |
| `AIRWORTHINESS_TEST_SITE_SUPERUSER_PASSWORD` | The database's own superuser. Used once, at the database's first start, to make the owner. Given to the database's container alone | As above |
| `AIRWORTHINESS_TEST_SITE_OWNER_PASSWORD` | The owner of the tables | As above. Never in the running service |
| `AIRWORTHINESS_DATABASE_PASSWORD` | The service's role | As above |
| `AIRWORTHINESS_TEST_SITE_ADMINISTRATOR_PASSWORD` | The sample Administrator's first password | As above. Never in the running service. It is the password at the first sign-in only, and must be used within 7 days of the database being made. The Administrator chooses a new one at that sign-in. Changing it in `.env` after the sample organisation is set up changes nothing for that organisation |
| `AIRWORTHINESS_TEST_SITE_SECOND_ADMINISTRATOR_PASSWORD` | The first password of the second sample organisation's Administrator. Its own value, never the one above | As above. Read at the start that sets the second organisation up, and not after. If it is not set, or is the same as the value above, the second organisation is not set up: the start says so in its log and carries on |

Anyone who can run `docker inspect` on the computer can also read the values given to a container. That is the same person.

## Making It

Done once by Alex King, in Terminal, in his copy of the repository. Docker Desktop must be running.

1. Merge the pull request, then `git pull`, so that `compose.yaml` is in his copy.
2. `python3 scripts/local_test_site_env.py`. It says `.env made`.
3. `docker compose up --build --detach`. The first build takes several minutes.
4. `docker compose logs service`. Wait for Sample Organisation Set Up and Second Sample Organisation Set Up, then Gunicorn's Listening At.
5. Open https://localhost:8443. The browser warns that it does not know the certificate, because Caddy made it on this computer. Go on to the site, or trust the certificate once as below. The sign-in page appears.

To trust the certificate, so that the browser stops warning: `docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt ~/Desktop/airworthiness-test-site.crt`, open the file, add it to the login keychain in Keychain Access, open it there and set Trust to Always Trust. It is trusted for certificates Caddy makes on this computer and for nothing else. Remove it from Keychain Access to undo this.

The site sends HSTS, as the server will. A browser may then insist on HTTPS for anything else run at `localhost`. That is cleared in the browser's settings for the site.

## Starting and Stopping

| To | Run |
|---|---|
| Start it | `docker compose up --detach` |
| Stop it, keeping the database | `docker compose stop` |
| See what is running | `docker compose ps` |
| Read the service's log | `docker compose logs service` |

Stopping, a restart of the computer or quitting Docker Desktop keeps the database. Nothing restarts by itself.

The service and the proxy are locked down: neither can write to its own image, neither holds a Linux capability except the one Caddy needs to start, and neither can gain a privilege. The service is limited to 512 megabytes, as on Render's free plan. The proxy starts only once the service answers its health check (REQ-440, REQ-441).

## Signing In

1. Open `.env` in a text editor and read `AIRWORTHINESS_TEST_SITE_ADMINISTRATOR_PASSWORD`. Close it without saving.
2. Sign in as `accountable.manager@your-organisation.example` with that value.
3. Set up an authenticator application when asked. Every user has two factors, here as on the server.
4. Choose a new password when asked. The value in `.env` no longer works after this.
5. The other sample users have no password. The Administrator gives each a first password on the Users page (`user-administration.md`).
6. For the second organisation, sign in as `accountable.manager@second-organisation.example` with the value of `AIRWORTHINESS_TEST_SITE_SECOND_ADMINISTRATOR_PASSWORD`, and do the same.

Do this within 7 days of the database being made. After 7 days the first password is refused, as every first password is, and the database has to be made again (see Remaking the Database).

Five failed sign-ins lock a user name for 15 minutes. It passes on its own.

## A Demo Link

For someone who is not at this computer.

1. `docker compose --profile share up --detach`.
2. `docker compose logs tunnel`. Find the address ending `.trycloudflare.com`. Send it.
3. When the demo is over: `docker compose stop tunnel`. The link stops working at once, and the next one is different.

While the link is open, anyone who has it can reach the sign-in page, and Cloudflare carries every request. The sample alone is there, as always. Requests logged by the service while it is open show the proxy's own address, not the visitor's.

## When Something Changes

- A change merged to `main` reaches the test site when Alex King runs `git pull` and then `docker compose up --build --detach`, and not before.
- A change to `compose.yaml` takes effect at the same step.
- A migration is applied at the next start, by step 1 of How It Starts.

## Remaking the Database

The database is no longer deleted every 30 days. It is remade only when wanted: after the first passwords have run out, or to start the sample afresh. Everything in it is lost; nothing else was ever there.

1. `docker compose down --volumes`. The database and the proxy's certificate are removed.
2. `docker compose up --build --detach`. The start makes the tables, the role and the sample afresh.
3. Sign in as under Signing In, within 7 days. Authenticators are set up again.

`.env` is kept. To change its values too, remove `.env` after step 1 and run `python3 scripts/local_test_site_env.py` before step 2.

## Removing It

`docker compose down --volumes --rmi local`, then remove `.env`. Nothing is left, and nothing on the server or in the repository depends on it.

## Removing the Render Test Site

Done once by Alex King, after this change is merged. Render held the sample only, so nothing is exported first.

1. At dashboard.render.com, open the service `airworthiness-plus-test`. Settings, then Delete Web Service.
2. Open the database `airworthiness-plus-test-database`. Delete it.
3. Open Blueprints. Delete the Blueprint for `airworthiness-plus`.
4. Optional: in GitHub, Settings, Applications, remove Render's access to the repository.

The address https://airworthiness-plus-test.onrender.com then stops answering. Render's email of 29 November 2026 about the database's suspension on 20 December 2026 needs no other answer.

## What a Start Says

What a start writes to its log, one line each: Service Role Made or Service Role Password Set Again; Sample Organisation Set Up or Already Set Up; People of the Sample Brought Up to Date, with how many were added, when any were; for each part of the Phase 1 sample that is added, its name and how many records, as Components of the Sample Added, 7 Records, or its name and Not Added with the kind of fault; Second Sample Organisation Set Up or Already Set Up, or Second Sample Organisation Not Set Up with the reason. The reasons are that its first password is not set, that it is the first Administrator's, or that one of its three user names is already taken. None of them stops the start. No password is written.

The people of the sample are added once. A record says that they have been, and after that a start adds and changes nobody, whatever has been renamed or edited since. Nobody is found by name. A sign-in joined to the wrong person before 27 November 2026 cannot be unlinked on a page: make that sign-in inactive on the Users page and add a new one, choosing the right person or a new one.

The Phase 1 sample is added the same way, from 27 November 2026 (REQ-294): defects, contracts, components, modifications and weighings, departures and the annual review, the sources of directives, and G-HKLM's transfer and configuration. Each part is added once, only where the organisation holds no record of its kind, and a record says that it has been dealt with. Nothing that is there is changed, nobody is looked up by name, and a part that fails is undone whole and said in the log without stopping the start. Left out of a top-up, because they name a member of certifying staff: the two defects deferred by certifying staff and the two certificates of release to service of WP-2026-043. A remade database has them. It was rehearsed on 27 November 2026 on a database seeded from `main` as it stood before Phase 1, with an owner of the tables that is not a superuser.

The Suppliers board adds its five example suppliers to the marked primary sample database. A matching supplier name is left as recorded. A successful top-up is marked once, and a failed top-up rolls back and is logged for the next start.

## What It Shows, and What It Does Not

| Shown | Not Shown |
|---|---|
| The image runs outside the build environment | Any of the 17 checks of the server and its proxy (`deployment.md`) |
| The two database roles work on a database whose owner is not a superuser | Backup and restore (REQ-150 to REQ-153): the test site has none |
| Sign-in, the second factor and the pages over HTTPS | Rate limiting by our own proxy |
| The sample as a user sees it | Any exit item of `assurance/readiness-review.md` |

## Rehearsal

29 November 2026, in the build environment, from `compose.yaml` as committed: ADR-0016, Rehearsal. The rehearsal of 20 November 2026 for Render is in ADR-0003 and the history of this file.

### Locked Down and the Forwarded Address, 29 November 2026

Run in the build environment from `compose.yaml` with the lock-down added. All three started; both sample organisations were set up; the first Administrator signed in and reached the authenticator set-up page. Inside the service, writing to `/app` was refused (read-only file system), its process held no capability and could gain none. Memory: service about 146 megabytes of 512, database 60, proxy 14.

A failed sign-in sent with a forged `X-Forwarded-For: 203.0.113.9` was recorded against 172.18.0.1, the address the proxy saw, and not the forged one nor the proxy's own (172.18.0.4). This closes the point ADR-0003 left open. On a Mac every visitor arrives from Docker's own gateway, so that is the address recorded; a visitor's own address would be seen only on a Linux server.

## Not Yet Shown

| Expected | How It Is Shown |
|---|---|
| The image builds and runs on Alex King's Mac, an Apple silicon machine | Making It, step 4: the log reads Sample Organisation Set Up |
| The sign-in page appears at https://localhost:8443 | Making It, step 5 |
| A quick tunnel passes the visitor's host name on, so that the page appears at the `.trycloudflare.com` address and a form is accepted | A Demo Link, step 2, then a sign-in through the link |
