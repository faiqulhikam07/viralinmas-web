# Development Environment Policy

Owner decision for all local development, coding, automated tests, migration rehearsal, and fresh-PC/warnet setup.

## Default rule

During development, do not make the owner repeatedly create or manage ad-hoc passwords, databases, services, or test identities when the executor can safely detect or provision a dedicated development resource.

Before asking the owner to configure anything, inspect the local development environment first.

1. If the required DEV resource already exists and is healthy, reuse it.
2. If it does not exist, provision a dedicated local/disposable DEV resource with safe defaults.
3. Never reuse or imitate production credentials for development.
4. Never store real passwords, tokens, cookies, private keys, or other secrets in Git, docs, logs, prompts, or reports.
5. Report only non-secret identifiers such as service name, host, port, role name, database name, and whether the resource was reused or created.

This rule applies equally on the owner's normal PC, a fresh PC, or a warnet/borrowed machine.

## PostgreSQL development

For PostgreSQL-related development and tests:

- First check whether an existing local PostgreSQL service is available and healthy.
- Reuse the existing dedicated DEV server/role/database when safe.
- Never touch `viralinmas_dev` destructively for disposable tests.
- For isolated test gates, create a dedicated disposable database on the existing DEV PostgreSQL server when possible instead of spawning another PostgreSQL postmaster.
- Use a clearly development-only/test-only database name.
- Drop only the disposable database created for the test after evidence is captured.
- Do not edit `pg_hba.conf`, service configuration, or restart PostgreSQL unless there is actual evidence the existing DEV service is broken and the change is necessary.

## Fresh PC / warnet behavior

On a new machine:

- Inspect first: installed tools, service status, repo state, runtime versions, existing DEV database/service/role, and required local directories.
- Reuse anything already valid.
- Install/provision only missing development dependencies.
- Prefer development-only resources that can be recreated safely.
- Do not turn routine DEV bootstrap into repeated owner credential administration.

## Owner interaction

Ask the owner only when a decision or permission is genuinely required, for example:

- production credentials or production access;
- destructive action outside a disposable DEV resource;
- external paid/provider account setup;
- a security-sensitive choice that cannot be inferred safely.

Routine DEV setup should be handled by the executor as part of the task whenever technically possible.
