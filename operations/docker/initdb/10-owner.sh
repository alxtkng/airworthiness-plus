#!/bin/sh
# Run once by the PostgreSQL image, when its volume is empty. operations/docker.md.
#
# Makes the database as a hosted one is made (operations/test-site.md,
# Rehearsal): owned by airworthiness_owner, a role that may sign in and create
# roles and is not a superuser, so row-level security applies to it as it
# does on Render (ADR-0002). The superuser made by the image is used for this
# and for nothing after.

set -eu

psql --set=ON_ERROR_STOP=1 --username="$POSTGRES_USER" --dbname=postgres \
    --set=password="$AIRWORTHINESS_OWNER_PASSWORD" <<'SQL'
CREATE ROLE airworthiness_owner LOGIN CREATEROLE NOSUPERUSER NOCREATEDB NOREPLICATION NOBYPASSRLS PASSWORD :'password';
CREATE DATABASE airworthiness OWNER airworthiness_owner;
SQL

psql --set=ON_ERROR_STOP=1 --username="$POSTGRES_USER" --dbname=airworthiness <<'SQL'
ALTER SCHEMA public OWNER TO airworthiness_owner;
SQL
