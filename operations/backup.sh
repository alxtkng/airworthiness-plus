#!/usr/bin/env bash
# Take one encrypted backup of the database.
#
#   backup.sh <database> <age recipient> <directory>
#
# The connection comes from the usual PostgreSQL environment values (PGHOST,
# PGPORT, PGUSER) and the password file; no password is given on the command
# line. Run as the backup role, which can read every record and write nothing.
#
# The backup is encrypted to the recipient before it touches the disk, so the
# server never holds a readable backup and cannot read its own backups back:
# the matching identity is kept off the server (threat TH-040).
#
# Prints the path of the backup. Fails, leaving nothing behind, if any step fails.
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "usage: backup.sh <database> <age recipient> <directory>" >&2
    exit 2
fi
database="$1"
recipient="$2"
directory="$3"

umask 077
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
name="airworthiness-${stamp}.dump.age"
checksum="${name}.sha256"
staging="$(mktemp -d "${directory}/.${name}.XXXXXX")"

cleanup() {
    # A failed archive link can leave our checksum beside another run's archive.
    if [[ "$staging/$checksum" -ef "$directory/$checksum" && ! "$staging/$name" -ef "$directory/$name" ]]; then
        rm -f -- "$directory/$checksum"
    fi
    rm -rf -- "$staging"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

pg_dump --format=custom --no-password "$database" | age --recipient "$recipient" --output "$staging/$name"
(cd -- "$staging" && sha256sum "$name" > "$checksum")

# Publish the archive last. Hard links fail if another backup already owns the name.
ln -- "$staging/$checksum" "$directory/"
ln -- "$staging/$name" "$directory/"
echo "${directory}/${name}"
