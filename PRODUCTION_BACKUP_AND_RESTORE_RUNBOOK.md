# Production database and Storage backup / test-restore runbook

**Project:** `ai-study-app 2` (confirm the project reference first)
**Status:** preparation only. Nothing in this file has run against production.
No production connection was made. No production SQL was run. No data was changed.
No credentials are included here.

This guide is for a person who uses a web browser and a normal terminal, not an
editor such as VS Code. Use **Windows PowerShell** on Windows or **Terminal** on
macOS/Linux. Pick the matching command block in each section. Do not mix shells.

---

## 1. What is possible on the Free plan

Supabase automatic daily backups and point-in-time recovery (PITR) are paid-plan
features. A Free-plan project has no scheduled database backup and no Dashboard
restore point.

The safe manual method is:

1. Export the database with the official **Supabase CLI `db dump`** command.
2. Download every Storage object separately with the Supabase CLI.
3. Test the application part of the export in a disposable local PostgreSQL 17
   container.
4. Keep at least two encrypted copies of the backup, away from the production
   project.

Do **not** use a raw `pg_dump` of the whole Supabase database as the main backup.
It includes Supabase-managed schemas and internal objects. Supabase documents that
such a dump causes permission errors during restore. The CLI applies Supabase's
supported filters instead.

Official references (checked 20 December 2026):

- Database backups on Free plan: <https://supabase.com/docs/guides/platform/backups>
- CLI backup and restore: <https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore>
- `supabase db dump` reference: <https://supabase.com/docs/reference/cli/supabase-db-dump>
- Storage download: <https://supabase.com/docs/guides/storage/management/download-objects>
- Storage CLI reference: <https://supabase.com/docs/reference/cli/supabase-storage>

### What the backup contains

| Item | Full backup files | Public-only test files |
| --- | --- | --- |
| Tables, columns, defaults, primary keys, unique/check/foreign keys | `schema.sql` | `public-schema.sql` |
| Indexes, triggers, views, functions/procedures | `schema.sql` | `public-schema.sql` |
| Row-level security (RLS) policies and table grants | `schema.sql` | `public-schema.sql` |
| Cluster roles (no passwords) | `roles.sql` | not included |
| Rows in your schemas, plus Supabase Auth/Storage metadata rows | `data.sql` | `public-data.sql` only |
| Actual uploaded files | separate Storage copy | not included |
| Supabase-managed schema definitions (`auth`, `storage`, extensions) | not included | not included |
| Supabase project settings, Auth settings, Edge Functions, API keys, JWT secret | not included | not included |
| Database role passwords | not included | not included |

The official CLI data export skips two internal vector tables
(`storage.buckets_vectors` and `storage.vector_indexes`). This application does
not use them.

"Complete database backup" here means all user-owned databases objects and all
rows exported by Supabase's official procedure. It is a logical backup, not a
physical disk image. A new Supabase project provides its own managed `auth` and
`storage` schemas. The actual Storage files must always be copied separately.

The test restore uses the **public schema only**. The 13 legacy tables live in
`public`. A plain PostgreSQL database does not have Supabase-managed schemas, so
restoring `data.sql` there would produce errors for `auth` and `storage` rows.

---

## 2. Exact tools, permissions and owner actions

### Tools

| Tool | Where | Purpose |
| --- | --- | --- |
| Supabase CLI v3 (latest; v3.4 or later recommended) | Operator computer | Export roles, schema, data and Storage files |
| Docker Desktop | Operator computer | Runs Supabase CLI's `pg_dump` container and the throwaway test PostgreSQL 17 server |
| Web browser | Operator computer | Supabase Dashboard for read-only checks and login |
| Normal terminal | Operator computer | Runs the commands below |
| Encrypted external drive or encrypted cloud folder | Separate from computer | Second backup copy |

You do not need to install PostgreSQL or pgAdmin on the computer. The disposable
PostgreSQL container supplies `psql`, `pg_dump` and the test server.

### Who can do what

| Action | Required permission or person |
| --- | --- |
| Confirm the intended production project and project reference | Supabase project owner or member, plus Render dashboard access to compare `SUPABASE_URL` |
| Sign in to Supabase CLI | Supabase account that can access the project; owner or permitted member |
| Export the database | Supabase CLI uses a temporary database login role minted through the Management API when no database password is set |
| Download Storage files | Supabase CLI fetches the project's service-role key internally; the operator never types or sees it |
| Run the restore test | Local administrator on the operator computer (to install and run Docker) |
| Approve a short write freeze | Application owner; recommended for exact row comparison |
| Keep an off-site copy | Owner or operator with access to encrypted storage |

### Supabase account-owner actions

The Supabase account owner must:

1. Sign in to the correct organization and project.
2. Copy the project reference from the browser address:
   `https://supabase.com/dashboard/project/<PROJECT_REF>`.
   The reference is 20 lowercase letters. The display name alone is not enough.
3. Confirm the same reference appears in Render's `SUPABASE_URL` as
   `https://<PROJECT_REF>.supabase.co`. Do not read or copy the key.
4. Approve the browser login request from `supabase login`.
5. Approve the short hold on application writes during the backup, if exact row
   comparison is required. Do not run any schema migration during the backup.
6. Confirm the bucket list and that plan egress/storage limits allow the download.
7. Confirm the backup copy is stored encrypted and off-site.

**No production SQL is needed for this backup.** Do not create roles, change the
database password, rotate keys, change RLS, or change project settings for it.

The CLI's passwordless login creates a short-lived database login role with the
`postgres` identity. That role is not read-only, although the dump commands only
read. If organization policy forbids a temporary full-privilege role, stop and
use an owner-approved read-only process instead. Do not improvise on production.

If the owner chooses a scoped personal access token instead of browser login,
grant it for this project:

- **Database:** Read and write (lets the CLI mint its temporary login role)
- **API keys:** Read only
- **API key secrets:** Read only (lets Storage CLI fetch the key internally)

Use a short expiry and revoke it after the backup. Never put a token in a
command, file, chat message, screenshot or Git commit.

### Secrets and data handling

- Never paste a database password, personal access token, `service_role` key,
  `anon` key, JWT secret, connection string or backup file contents into chat.
- Do not put secrets in a command line or a URL. Shell history keeps command
  arguments.
- The backup contains personal data, bcrypt password hashes and reset-token
  hashes. Treat every backup file as production data.
- Keep the backup folder outside this repository and outside public cloud links.
- Run `supabase logout` when the backup is complete.

---

## 3. Install and start the tools

### 3a. Docker Desktop

Install Docker Desktop from <https://www.docker.com/products/docker-desktop/>.
Open Docker Desktop and wait until it says the engine is running.

### 3b. Supabase CLI

Use the current CLI v3. The commands in this guide use `--remote=<project-ref>`.
If `supabase db dump --help` does not show `--remote`, update the CLI.

**Windows PowerShell** (install Scoop, then the CLI):

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
irm get.scoop.sh | iex
scoop bucket add supabase https://github.com/supabase/scoop-bucket.git
scoop install supabase
```

Close and reopen PowerShell after installation.

**macOS Terminal** (Homebrew):

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install supabase/tap/supabase
```

Check both tools in a new terminal:

```powershell
docker --version
docker info --format '{{.ServerVersion}}'
supabase --version
```

Expected: Docker prints a server version; Supabase prints a v3 version. If
`docker info` fails, start Docker Desktop, wait, then retry.

---

## 4. Open the backup folder and sign in

Do this only after the owner confirms the project reference and the write hold.

### Windows PowerShell

```powershell
$PROJECT_REF = "paste-the-20-letter-project-ref-here"
$STAMP = Get-Date -Format "yyyyMMdd-HHmmss"
$BACKUP_DIR = (Join-Path $HOME "Documents\study-app-backups\$STAMP").Replace('\','/')
New-Item -ItemType Directory -Force -Path "$BACKUP_DIR/storage" | Out-Null
Set-Location $BACKUP_DIR
$BACKUP_DIR
supabase login
```

### macOS / Linux Terminal

```bash
export PROJECT_REF="paste-the-20-letter-project-ref-here"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="$HOME/Documents/study-app-backups/$STAMP"
mkdir -p "$BACKUP_DIR/storage"
cd "$BACKUP_DIR"
printf '%s\n' "$BACKUP_DIR"
supabase login
```

`supabase login` opens a browser page. Sign in to the Supabase account that owns
or can access the project. Approve the request. The token is stored in the
operating-system keyring when available.

Check the project reference. In the commands below, every CLI call prints a
`Target:` line on stderr. Read it before you trust the result.

Confirm PostgreSQL major version in **Project Settings → General** or run this
read-only query in **SQL Editor**:

```sql
select version();
```

Expected: PostgreSQL 17.x. The throwaway test container must use the same major
version. If production is not 17, replace `postgres:17` in section 7 with the
matching major image.

While you are in the Dashboard, open **Storage → Files** and write down every
bucket name. The application's default bucket is `documents`, but back up every
bucket that exists, including empty ones. Buckets are not limited to the app
default.

---

## 5. Record a read-only source manifest

Do this after writes are paused, or record the start and end time if a write hold
is not possible. Run these in **SQL Editor**. Use the results panel's **Download
CSV** button and save each file in `$BACKUP_DIR`.

### 5a. Legacy rows: counts and fingerprints

This is a read-only query. It counts every row and builds an MD5-based fingerprint
of all row contents under fixed session formats. The fingerprint detects missing
or changed rows; it is not a security hash. It outputs only hashes and counts,
not row contents.

```sql
set time zone 'UTC';
set datestyle = 'ISO, MDY';

select 'users' as table_name, count(*) as row_count,
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), '')) as content_hash
  from public.users t
union all
select 'documents', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.documents t
union all
select 'summaries', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.summaries t
union all
select 'quizzes', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.quizzes t
union all
select 'flashcard_sets', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.flashcard_sets t
union all
select 'study_plans', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.study_plans t
union all
select 'streaks', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.streaks t
union all
select 'notes', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.notes t
union all
select 'library_qualifications', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.library_qualifications t
union all
select 'library_subjects', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.library_subjects t
union all
select 'library_topics', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.library_topics t
union all
select 'library_resources', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.library_resources t
union all
select 'password_reset_tokens', count(*),
       md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), ''))
  from public.password_reset_tokens t
order by table_name;
```

Expected: **13 rows**, in this order:
`documents`, `flashcard_sets`, `library_qualifications`, `library_resources`,
`library_subjects`, `library_topics`, `notes`, `password_reset_tokens`, `quizzes`,
`streaks`, `study_plans`, `summaries`, `users`.

Save the CSV as `source-db-fingerprint.csv`. If the table list or count differs,
stop. The pre-migration starting point must have exactly these 13 tables. The guide
does not cover a post-migration backup (24 tables).

### 5b. Objects: tables, indexes, constraints, functions and policies

This read-only query records the schema objects the backup must preserve. Save
the result as `source-db-objects.csv`.

```sql
select 'tables' as item, count(*)::text as value
  from pg_tables where schemaname = 'public'
union all
select 'table names',
       string_agg(tablename, ', ' order by tablename)
  from pg_tables where schemaname = 'public'
union all
select 'rls enabled tables', count(*)::text
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relkind = 'r' and c.relrowsecurity
union all
select 'indexes', count(*)::text
  from pg_indexes where schemaname = 'public'
union all
select 'constraints', count(*)::text
  from pg_constraint where connamespace = 'public'::regnamespace
union all
select 'functions', count(*)::text
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
union all
select 'function names',
       coalesce(string_agg(p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
                           ', ' order by p.proname, pg_get_function_identity_arguments(p.oid)), '(none)')
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public'
union all
select 'policies', count(*)::text
  from pg_policies where schemaname = 'public'
union all
select 'policy names',
       coalesce(string_agg(tablename || '.' || policyname, ', ' order by tablename, policyname), '(none)')
  from pg_policies where schemaname = 'public'
order by item;
```

Expected before migration: `tables = 13`, `rls enabled tables = 13`,
`policies = 0`. Indexes, constraints and functions depend on the existing schema;
the restored test database must match the source values. Do not assume a count.

### 5c. Storage object counts

Run this read-only query and save the result as `source-storage-objects.csv`:

```sql
select bucket_id,
       count(*) as object_count,
       coalesce(sum((metadata->>'size')::bigint), 0) as total_bytes
  from storage.objects
 group by bucket_id
 order by bucket_id;
```

Expected: one row per bucket with objects. A bucket that is absent from this
result has 0 objects. Compare each row with the downloaded local files later. If a
bucket has rows in `storage.objects` but no file in the backup, stop: the backup
is incomplete.

---

## 6. Export the database

Make sure no writes or schema changes happen during these commands. The four dumps
are separate snapshots. The safest window is a short pause of the backend.

The variable `$BACKUP_DIR` and `$PROJECT_REF` must still be set in the same
terminal. Check with `Set-Location $BACKUP_DIR` (or `cd "$BACKUP_DIR"`).

### Windows PowerShell

```powershell
supabase db dump --remote="$PROJECT_REF" --role-only --keep-comments -f roles.sql
supabase db dump --remote="$PROJECT_REF" --keep-comments -f schema.sql
supabase db dump --remote="$PROJECT_REF" --data-only --use-copy --keep-comments -x "storage.buckets_vectors" -x "storage.vector_indexes" -f data.sql
supabase db dump --remote="$PROJECT_REF" --schema public --keep-comments -f public-schema.sql
supabase db dump --remote="$PROJECT_REF" --schema public --data-only --use-copy --keep-comments -f public-data.sql
```

### macOS / Linux Terminal

```bash
supabase db dump --remote="$PROJECT_REF" --role-only --keep-comments -f roles.sql
supabase db dump --remote="$PROJECT_REF" --keep-comments -f schema.sql
supabase db dump --remote="$PROJECT_REF" --data-only --use-copy --keep-comments -x "storage.buckets_vectors" -x "storage.vector_indexes" -f data.sql
supabase db dump --remote="$PROJECT_REF" --schema public --keep-comments -f public-schema.sql
supabase db dump --remote="$PROJECT_REF" --schema public --data-only --use-copy --keep-comments -f public-data.sql
```

What each file is:

| File | Contents |
| --- | --- |
| `roles.sql` | Database roles; never passwords |
| `schema.sql` | Full user-schema definitions: tables, functions, indexes, constraints, triggers, policies, grants |
| `data.sql` | All exported rows, including Auth and Storage metadata, except the two excluded vector tables |
| `public-schema.sql` | The `public` schema definition, for the plain PostgreSQL test restore |
| `public-data.sql` | Rows from `public` tables only, for the plain PostgreSQL test restore |

Checks after export:

```powershell
Get-ChildItem -File "$BACKUP_DIR/*.sql" | Select-Object Name, Length
Select-String -Path "$BACKUP_DIR/data.sql","$BACKUP_DIR/public-data.sql" -SimpleMatch "PostgreSQL database dump complete"
```

macOS/Linux:

```bash
ls -lh "$BACKUP_DIR"/*.sql
grep -H "PostgreSQL database dump complete" "$BACKUP_DIR/data.sql" "$BACKUP_DIR/public-data.sql"
```

Requirements:

- Every command prints `Target:` with the correct project reference and exits 0.
- Every file is larger than 0 bytes. `public-schema.sql` and `public-data.sql` must
  exist even if the public schema is small.
- The two data files each end with `PostgreSQL database dump complete`. If the
  marker is missing, the file may be cut off. Do not use it.
- If a command asks for a database password, stop. Do not type the password on the
  command line. See section 10.

The exported files contain production data. Leave them in the protected backup
folder.

---

## 7. Export all Supabase Storage files separately

Run this while the same write hold is active, so Storage metadata and files are
close to the same point in time.

1. In **Storage → Files**, read the exact bucket names.
2. Put every bucket name in the list below. Replace the example list, but keep
   every real bucket, including empty ones.
3. Use a trailing `/` after the bucket name. This prevents the CLI from matching
   other buckets whose names start with the same letters.
4. The destination folder `$BACKUP_DIR/storage` already exists. The CLI creates a
   folder named after the bucket inside it.

### Windows PowerShell

```powershell
$BUCKETS = @("documents")   # replace with every real bucket name
foreach ($bucket in $BUCKETS) {
  supabase storage ls "ss:///$bucket/" -r --remote="$PROJECT_REF" --experimental |
    Out-File -Encoding utf8 "$BACKUP_DIR/storage/${bucket}.remote-list.txt"
  supabase storage cp -r "ss:///$bucket/" "$BACKUP_DIR/storage" --remote="$PROJECT_REF" --experimental
}
```

### macOS / Linux Terminal

```bash
BUCKETS=("documents")   # replace with every real bucket name
for bucket in "${BUCKETS[@]}"; do
  supabase storage ls "ss:///$bucket/" -r --remote="$PROJECT_REF" --experimental \
    > "$BACKUP_DIR/storage/${bucket}.remote-list.txt"
  supabase storage cp -r "ss:///$bucket/" "$BACKUP_DIR/storage" --remote="$PROJECT_REF" --experimental
done
```

Notes:

- Every `storage` subcommand needs `--experimental` in the current CLI.
- `Target:` must show the correct project reference.
- The CLI uses the project's service-role key internally. Never pass
  `SUPABASE_AUTH_SERVICE_ROLE_KEY` or any key on the command line.
- A recursive download overwrites existing local files. Use a fresh backup folder
  for a retry; do not download into an old incomplete folder.
- If the CLI reports `Bucket not found`, check the exact bucket name. If a bucket
  is empty, `ls` has no object lines and the count query in section 5c has no row
  for it. Record it as `0 objects, 0 bytes`.

Verify downloaded file count and bytes for each bucket:

### Windows PowerShell

```powershell
foreach ($bucket in $BUCKETS) {
  $dir = "$BACKUP_DIR/storage/$bucket"
  $files = @()
  if (Test-Path -LiteralPath $dir) {
    $files = @(Get-ChildItem -LiteralPath $dir -File -Recurse)
  }
  $bytes = ($files | Measure-Object -Property Length -Sum).Sum
  if ($null -eq $bytes) { $bytes = 0 }
  "{0}: {1} files, {2} bytes" -f $bucket, $files.Count, $bytes
}
```

### macOS / Linux Terminal

Linux (GNU `stat`):

```bash
for bucket in "${BUCKETS[@]}"; do
  dir="$BACKUP_DIR/storage/$bucket"
  if [ -d "$dir" ]; then
    count="$(find "$dir" -type f | wc -l)"
    bytes="$(find "$dir" -type f -exec stat -c '%s' {} + | awk '{s+=$1} END {print s+0}')"
    printf '%s: %s files, %s bytes\n' "$bucket" "$count" "$bytes"
  else
    printf '%s: 0 files, 0 bytes\n' "$bucket"
  fi
done
```

macOS (BSD `stat` uses `-f '%z'`):

```bash
for bucket in "${BUCKETS[@]}"; do
  dir="$BACKUP_DIR/storage/$bucket"
  if [ -d "$dir" ]; then
    count="$(find "$dir" -type f | wc -l | tr -d ' ')"
    bytes="$(find "$dir" -type f -exec stat -f '%z' {} + | awk '{s+=$1} END {print s+0}')"
    printf '%s: %s files, %s bytes\n' "$bucket" "$count" "$bytes"
  else
    printf '%s: 0 files, 0 bytes\n' "$bucket"
  fi
done
```


Compare **object count** and **total bytes** for each bucket with
`source-storage-objects.csv`. They must match. If they do not, stop. Do not treat
a partial Storage copy as a backup.

Do not use a public URL as a backup method. Keep the bucket private.

---

## 8. Create the manifest, checksums and second copy

Create a small `BACKUP_INFO.txt` beside the backup files. Record:

- Backup date and time (UTC) and the confirmed project reference
- PostgreSQL version
- Whether writes were paused, and the pause start/end time
- Supabase CLI and Docker versions
- Row counts and fingerprints from `source-db-fingerprint.csv`
- Object counts from `source-db-objects.csv`
- Bucket file counts and bytes from section 7
- Any command that failed and how it was resolved

Create SHA-256 checksums for every backup file. Run from the backup folder:

### Windows PowerShell

```powershell
Set-Location $BACKUP_DIR
Get-ChildItem -Recurse -File |
  Where-Object { $_.Name -ne "SHA256SUMS.txt" } |
  ForEach-Object {
    $rel = $_.FullName.Substring($BACKUP_DIR.Length + 1).Replace('\','/')
    "{0}  {1}" -f (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower(), $rel
  } | Set-Content -Encoding ascii "$BACKUP_DIR/SHA256SUMS.txt"
Get-Content "$BACKUP_DIR/SHA256SUMS.txt"
```

### macOS / Linux Terminal

```bash
cd "$BACKUP_DIR"
find . -type f ! -name SHA256SUMS.txt -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS.txt
cat SHA256SUMS.txt
```

Keep `SHA256SUMS.txt` with the backup. Copy the **whole folder** to an encrypted
external drive or an encrypted, access-controlled cloud folder. Verify the copy
before you rely on it.

On Windows, run `Get-FileHash` on the copied files and compare. On macOS/Linux, run:

```bash
shasum -a 256 -c SHA256SUMS.txt
```

Expected: every file reports `OK`. A checksum mismatch means a corrupt copy. Do
not restore it.

Finish the production session:

```powershell
supabase logout
```

```bash
supabase logout
```

You may now ask the owner to resume application writes. Keep the backup unchanged.

---

## 9. Restore into a separate test PostgreSQL database

This section uses a throwaway PostgreSQL container on the operator computer. No
port is published, so it is reachable only through `docker exec`. It never connects
to production. Use the same PostgreSQL major version as production: the examples
use `postgres:17`.

The restore uses `public-schema.sql` and `public-data.sql`. Those files contain all
13 legacy tables, their rows, and the public schema objects. Do not load the full
`data.sql` into plain PostgreSQL; it contains Supabase Auth and Storage rows whose
tables exist only in a Supabase project.

Sections 9b to 9h use forward slashes in local paths. The Docker commands work in
both Windows PowerShell and macOS/Linux Terminal. On macOS/Linux, use `cat` in
place of `Get-Content` when shown, and use `echo $?` to check an exit code instead
of `$LASTEXITCODE`.

### 9a. Prepare local-only helper files

The following stub file exists **only in the throwaway test database**. It creates
the role names used by policies and grants, a stub for `auth.uid()`, and the common
extension schema/functions. It does not change production.

**Windows PowerShell** (the SQL file is ASCII, with no byte-order mark):

```powershell
@'
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create function auth.uid() returns uuid
language sql stable
as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;
create extension if not exists "uuid-ossp" with schema extensions;
'@ | Set-Content -Encoding ascii "$BACKUP_DIR/test-restore-stubs.sql"
```

**macOS / Linux Terminal**:

```bash
cat > "$BACKUP_DIR/test-restore-stubs.sql" <<'SQL'
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create function auth.uid() returns uuid
language sql stable
as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;
create extension if not exists "uuid-ossp" with schema extensions;
SQL
```

Also save the complete fingerprint query from section 5a as a local file named
`legacy-fingerprint.sql` in `$BACKUP_DIR`. This file is needed for the test
restore. For a non-VS Code user, the easiest way is:

1. Open Notepad (Windows) or TextEdit (macOS) in plain-text mode.
2. Copy the **whole** SQL block from section 5a, starting at
   `set time zone 'UTC';` and ending at `order by table_name;`.
3. Paste it and save the file as `legacy-fingerprint.sql` in `$BACKUP_DIR` with
   UTF-8 encoding. On Windows, choose **Save as type: All files** so Notepad does
   not add `.txt`.

Do not change table names or omit any branch. All 13 tables must be present.

### 9b. Start the disposable PostgreSQL 17 database

```powershell
docker pull postgres:17
docker run --name aid-restore-test -d -e POSTGRES_PASSWORD=local-test-only postgres:17
docker exec aid-restore-test pg_isready -U postgres
```

Expected: `accepting connections`. If the container name already exists from an
earlier attempt, use a new name such as `aid-restore-test-2` in every command
below, or remove only the old local test container with
`docker rm -f aid-restore-test`.

The password `local-test-only` is a throwaway local password. Never reuse a
production password. No port is opened.

Create the test database and local stubs:

```powershell
docker exec aid-restore-test mkdir -p /backup
docker cp "$BACKUP_DIR/public-schema.sql" aid-restore-test:/backup/public-schema.sql
docker cp "$BACKUP_DIR/public-data.sql" aid-restore-test:/backup/public-data.sql
docker cp "$BACKUP_DIR/test-restore-stubs.sql" aid-restore-test:/backup/test-restore-stubs.sql
docker cp "$BACKUP_DIR/legacy-fingerprint.sql" aid-restore-test:/backup/legacy-fingerprint.sql
docker exec aid-restore-test createdb -U postgres restore_test
docker exec aid-restore-test psql -U postgres -d restore_test -v ON_ERROR_STOP=1 -f /backup/test-restore-stubs.sql
```

Expected: role/schema/function/extension creation succeeds. If an extension is not
available in the image, stop and report it; do not skip errors.

### 9c. Restore schema and rows in one transaction

Run this one-line command:

```powershell
docker exec aid-restore-test psql -U postgres -d restore_test --single-transaction --set ON_ERROR_STOP=1 --file /backup/public-schema.sql --command "SET LOCAL session_replication_role = replica" --file /backup/public-data.sql
```

`--single-transaction` makes the whole load one transaction.
`ON_ERROR_STOP=1` makes any SQL error stop and roll back. `session_replication_role
= replica` disables triggers and foreign-key checks during the load, as the
official Supabase restore guide does. The test database is disposable.

Expected result: the command prints no SQL error and exits 0. `psql` does not
always print a `COMMIT` line when it reads files, so use the exit code as proof.
Check it immediately after the command:

- Windows PowerShell: `$LASTEXITCODE` must print `0`.
- macOS/Linux Terminal: `echo $?` must print `0`.

If any error appears, the transaction rolls back and the exit code is not 0. Do
not ignore the error or remove `ON_ERROR_STOP`. Fix the cause, then recreate the
disposable test database or container and try again. Do not use the backup until
the restore succeeds without errors and the exit code is 0.

### 9d. Verify the target is the local test database

```powershell
docker exec aid-restore-test psql -U postgres -d restore_test -c "select current_database(), current_user, inet_server_addr(), version();"
```

Expected: database `restore_test`, user `postgres`, empty `inet_server_addr`
(local socket only), PostgreSQL 17.x. If anything mentions the production host,
stop.

### 9e. Verify exactly 13 tables and legacy key types

```powershell
docker exec aid-restore-test psql -U postgres -d restore_test -c "select tablename from pg_tables where schemaname = 'public' order by tablename;"
docker exec aid-restore-test psql -U postgres -d restore_test -c "select table_name, column_name, data_type from information_schema.columns where table_schema = 'public' and column_name = 'id' and table_name in ('users','documents') order by table_name;"
```

Expected table list, **13 rows**:

`documents`, `flashcard_sets`, `library_qualifications`, `library_resources`,
`library_subjects`, `library_topics`, `notes`, `password_reset_tokens`, `quizzes`,
`streaks`, `study_plans`, `summaries`, `users`.

Expected key types: `documents.id = text`, `users.id = text`.

### 9f. Verify legacy records match the source

```powershell
docker exec aid-restore-test psql -U postgres -d restore_test --csv --quiet --file /backup/legacy-fingerprint.sql --output /backup/restored-db-fingerprint.csv
docker cp aid-restore-test:/backup/restored-db-fingerprint.csv "$BACKUP_DIR/restored-db-fingerprint.csv"
Get-Content "$BACKUP_DIR/restored-db-fingerprint.csv"
```

Compare all 13 rows with `source-db-fingerprint.csv`:

- `table_name` must be identical for all 13 tables.
- `row_count` must be identical for every table.
- `content_hash` must be identical for every table.

Every value must match. A differing hash with the same count means row contents
changed or the wrong backup was used. A differing count can mean writes occurred
during backup. If writes were not paused, stop and retake the backup during a
write hold before relying on it. Do not edit the CSV or ignore a mismatch.

### 9g. Optional extra check: schema objects

If you saved `source-db-objects.csv`, run the same section 5b query against the
restored database and compare. You can copy the complete query into a local file
`object-inventory.sql`, copy it into the container, and run:

```powershell
docker cp "$BACKUP_DIR/object-inventory.sql" aid-restore-test:/backup/object-inventory.sql
docker exec aid-restore-test psql -U postgres -d restore_test --csv --quiet --file /backup/object-inventory.sql --output /backup/restored-db-objects.csv
docker cp aid-restore-test:/backup/restored-db-objects.csv "$BACKUP_DIR/restored-db-objects.csv"
```

Compare with source. Requirements for this pre-migration state:

- `tables = 13`, `rls enabled tables = 13`, `policies = 0`
- `table names` matches the 13 names exactly
- index, constraint and function counts and names match the source

If the optional check is skipped, the required section 9e and 9f checks still
prove the 13 tables and legacy records.

### 9h. Finish and clean up

Save `restored-db-fingerprint.csv` (and the optional `restored-db-objects.csv`) in
the backup folder, then update `SHA256SUMS.txt` if you want the new test-output
files included. Remove only the disposable local container when done:

```powershell
docker rm -f aid-restore-test
```

Keep the backup files and the source manifest. The test container is not a backup.

---

## 10. Troubleshooting and stop conditions

| Symptom | Meaning and action |
| --- | --- |
| CLI asks for a database password | Stop. Do not put the password on the command line. Check that `PROJECT_REF` is correct and that you are logged in with the owner account. If the passwordless role is unavailable, ask the project owner for an approved read-only process. |
| `Cannot find project ref` or CLI treats a command as local | Use `--remote="$PROJECT_REF"` exactly as written. Do not run `db dump` without a target. Check `supabase --version`; update to current v3. If the CLI still asks for local project setup, run `supabase init` once in the backup folder (local config only), then retry with `--remote="$PROJECT_REF"`. Do not run `supabase link`. |
| `must set --experimental` | Add `--experimental` to the Storage command. |
| Storage `401`/`403` or `Authorization failed ... project ref pair` | The login is wrong, expired, or lacks API-key read permission. Run `supabase logout`, then `supabase login` with the owner account. For a scoped token, grant the scopes in section 2. Do not paste keys into commands. |
| `role "... " does not exist` during the **test restore** | The plain PostgreSQL image lacks a role used by the policy/grant. This is a local test-only problem. Check that `test-restore-stubs.sql` ran. Add a `NOLOGIN` stub role only in the test database after finding which role is missing. Never create or change roles in production for the test. |
| Test restore error about a function, type or extension | Stop. The public schema uses an object not provided by the plain image. Do not disable checks. Record the exact error. Use an approved matching PostgreSQL image or resolve the missing test dependency first. |
| Fingerprint or object count mismatch | Do not use the backup. Retake it during a write hold into a new folder. If the mismatch remains with writes paused, the export is incomplete or corrupt. |
| Storage file count/bytes mismatch | Do not use the Storage copy. Download the affected bucket again into a new clean folder named after the new backup. Check that every bucket was included. |
| SHA-256 mismatch | The copy is corrupt. Copy the file again and recheck. Do not restore a file with a checksum mismatch. |
| `psql` error during restore | The single transaction rolled back. Read the first error. Recreate the disposable test database/container and retry after fixing the cause. Do not remove `ON_ERROR_STOP` or use a partial restore. |
| Test restore says `schema "public" already exists` | Do not ignore it. Check that `public-schema.sql` came from the current Supabase CLI `db dump --schema public`; the CLI writes idempotent `CREATE ... IF NOT EXISTS` statements. Retry only in a fresh test database or container. |
| Need to restore the complete database | Do not load full `data.sql` into plain PostgreSQL. The owner must restore it to a new Supabase project with the official procedure, including roles/schema/data, and then restore Storage objects separately. Never restore over production without a separate approved plan. |

---

## 11. Final checklist before production migration

Stop unless every box is checked.

- [ ] Correct production project reference confirmed in the Dashboard and Render
      `SUPABASE_URL`.
- [ ] Free-plan backup limitation recorded; no automatic restore assumed.
- [ ] Writes paused during backup, or mismatch risk accepted and resolved by a
      repeat backup with a write hold.
- [ ] `roles.sql`, `schema.sql`, `data.sql`, `public-schema.sql`,
      `public-data.sql` exist, are non-empty, and data files have the dump-complete
      marker.
- [ ] Every bucket was downloaded. Source object counts and bytes match local
      files.
- [ ] `SHA256SUMS.txt` was generated and verified on a second encrypted copy.
- [ ] Separate disposable PostgreSQL test restore ran with no SQL error and exit
      code 0.
- [ ] Test restore has exactly 13 tables. Key types are `text`.
- [ ] All 13 legacy table row counts and content hashes match the source.
- [ ] Public objects (indexes, constraints, functions, policies) match the source;
      `policies = 0` in this pre-migration state.
- [ ] Test container removed. Backup kept outside the repository.
- [ ] `supabase logout` completed. No tokens or keys were printed, committed or
      shared.
- [ ] Owner approved continuing to the production migration runbook.

This backup and test restore do not replace the deployment blockers listed in
`PRODUCTION_DEPLOYMENT_RUNBOOK.md`. They only establish a tested logical backup of
the pre-migration database and Storage files.

---

## 12. What this preparation did and did not verify

- The commands and limits above were checked against current Supabase
  documentation on 20 December 2026.
- No Supabase production connection, export, SQL query, migration or data change
  was run.
- No production Storage file was listed or downloaded.
- No credential or secret was requested, read or printed.
- Supabase CLI and Docker were not installed in this environment. The export
  and Storage commands were checked against current documentation, not executed.
- The SQL, test-only stubs and single-transaction restore steps were checked only
  against a synthetic local PostgreSQL 17 database, not against the hosted
  project.
- The actual 13-table schema, row counts, object lists and Storage buckets remain
  unverified until the owner runs these read-only steps.
