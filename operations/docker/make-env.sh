#!/bin/sh
# Generates .env at the root of the repository: the test site's secrets, made
# on this computer and read by compose.yaml. operations/docker.md.
#
# Nothing is typed and nothing is printed. The file is readable by its owner
# alone and is never committed (.gitignore). An existing .env is never
# replaced: the database was made with the passwords in it.
#
# Usage: sh operations/docker/make-env.sh [host name]
#   host name  The name the site is reached at. Default: localhost.

set -eu

root=$(cd "$(dirname "$0")/../.." && pwd)
file="$root/.env"
host=${1:-localhost}

if [ -e "$file" ]; then
    echo "$file already exists and is kept. The database was made with its passwords." >&2
    exit 1
fi

if ! command -v openssl >/dev/null 2>&1; then
    echo "openssl is needed to generate the secrets and was not found." >&2
    exit 1
fi

# 256 random bits each, as hexadecimal, so no value needs quoting.
random() { openssl rand -hex 32; }

administrator=$(random)
second=$(random)
while [ "$second" = "$administrator" ]; do second=$(random); done

umask 077
cat >"$file" <<EOF
# The test site's secrets, generated $(date -u +%Y-%m-%dT%H:%M:%SZ). Never commit, never share.
AIRWORTHINESS_HOST=$host
AIRWORTHINESS_SECRET_KEY=$(random)$(openssl rand -hex 8)
AIRWORTHINESS_DATABASE_PASSWORD=$(random)
AIRWORTHINESS_OWNER_PASSWORD=$(random)
AIRWORTHINESS_DATABASE_SUPERUSER_PASSWORD=$(random)
AIRWORTHINESS_TEST_SITE_ADMINISTRATOR_PASSWORD=$administrator
AIRWORTHINESS_TEST_SITE_SECOND_ADMINISTRATOR_PASSWORD=$second
EOF
chmod 600 "$file"
echo "Made $file for $host. Next: docker compose up --build --detach"
