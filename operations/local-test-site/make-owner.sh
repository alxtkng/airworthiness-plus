#!/bin/sh
# Make the owner of the tables and its empty database, at the database's first start.
#
# Run once by the PostgreSQL image, as its superuser, when the data folder is new
# (compose.yaml, operations/test-site.md). The owner is not a superuser and may
# create roles, as a hosted database's owner is: it then makes the service's role
# itself (prepare_test_site). The password is passed to psql as a variable, so it
# is never part of the text of a command or written to a log.
set -eu

psql --variable ON_ERROR_STOP=1 --username postgres --dbname postgres \
    --set owner="$AIRWORTHINESS_TEST_SITE_OWNER_USER" \
    --set owner_password="$AIRWORTHINESS_TEST_SITE_OWNER_PASSWORD" <<'SQL'
CREATE ROLE :"owner" LOGIN CREATEROLE NOSUPERUSER NOCREATEDB PASSWORD :'owner_password';
CREATE DATABASE airworthiness OWNER :"owner";
SQL
