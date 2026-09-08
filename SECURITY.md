# VIRALINMAS — SECURITY.md

## Security Objective

VIRALINMAS contains production Telegram bots, web applications, payment integrations, SaaS systems, social accounts, VPS infrastructure, and AI Agents.

Security must be designed so that:

```text
AI failure
≠
credential leak
≠
production takeover
≠
irreversible deployment
```

---

# 1. Secret Classification

Treat these as HIGHLY SENSITIVE:

- Telegram bot tokens
- Payment gateway API keys/secrets
- Database passwords
- JWT/session signing secrets
- OAuth client secrets
- Social-media access tokens
- Cloud/API credentials
- SSH private keys
- VPS credentials
- Webhook signing secrets

Never commit or paste them into AI chat.

---

# 2. Repository Rules

Forbidden:

```text
.env
.env.production
.env.local
*.pem
*.key
secret files
database dumps
credential exports
```

Allowed:

```text
.env.example
```

with fake/empty values only.

---

# 3. AI Agent Rules

AI Agents may inspect configuration structure, but must not expose secret values.

Never run commands whose purpose is dumping secrets, such as:

```text
cat .env
env
printenv
echo "$TOKEN"
```

Never include secrets in:

```text
commit messages
PR descriptions
issues
README
screenshots
logs
test fixtures
AI prompts
```

If a secret is accidentally exposed:

1. Stop using it.
2. Rotate/revoke it.
3. Remove it from the repository and relevant history where necessary.
4. Inspect for other copies.
5. Review access logs if applicable.

Do not assume deleting the file from the latest commit makes the secret safe.

---

# 4. GitHub Security

Enable the strongest secret protection available for the repository.

GitHub push protection is designed to block supported secrets before they reach the repository. Secret scanning can detect exposed credentials in repository history. Use these protections where available.

Also consider:

- Dependabot
- dependency/security alerts
- code scanning
- branch protection/rulesets
- required status checks
- restricted Actions permissions

---

# 5. Branch Protection

Production branch:

```text
main
```

should be protected.

Recommended:

```text
No force push
No direct AI deployment
Required CI checks
Human review for risky changes
```

Feature branches:

```text
feature/*
fix/*
```

are where AI Agents should normally work.

---

# 6. GitHub Actions

Use minimum required permissions.

Prefer:

```yaml
permissions:
  contents: read
```

and grant additional permissions only when needed.

Do not use broad permissions simply because a workflow fails.

Review third-party Actions before trusting them.

Pin or otherwise control action versions according to the repository's security policy.

---

# 7. CI/CD Separation

Recommended pipeline:

```text
Feature Branch
     |
     v
CI
     |
     +--> lint
     +--> tests
     +--> build
     +--> security checks
     |
     v
Pull Request
     |
     v
Human review
     |
     v
main
     |
     v
Staging
     |
     v
Production approval
     |
     v
Production
```

---

# 8. Production Protection

Production must have a separate deployment boundary.

At minimum:

```text
production environment
+
restricted deployment branch
+
approval gate
+
production-only secrets
```

Do not let arbitrary pull requests access production credentials.

GitHub Environments support deployment protection and can control branch access and secret availability.

---

# 9. VPS Security

Do not deploy as root for normal application operations.

Prefer:

```text
deploy user
+
SSH key authentication
+
minimal sudo
+
application service user
```

Disable or tightly restrict password-based administrative access according to the VPS hardening policy.

Do not give AI Agents permanent unrestricted root access.

---

# 10. Deployment Key

Use a dedicated deployment key.

The key should:

- be used only for deployment,
- be stored as a secret,
- not be committed,
- not be reused as a personal SSH key,
- be rotated if compromised.

Where practical, restrict the key and deployment account to the smallest required scope.

---

# 11. Runtime Secret Storage

Production application secrets should exist only where required at runtime.

Example:

```text
VPS
|
+-- application code
+-- restricted production environment/config
+-- service
```

The source repository should contain only placeholders.

---

# 12. Database

Before production database changes:

```text
backup verified
migration reviewed
rollback considered
compatibility checked
```

Never let an AI Agent casually execute:

```text
DROP DATABASE
DROP TABLE
TRUNCATE
mass DELETE
```

without explicit authorization and a safe rollback/backup plan.

---

# 13. Logs

Logs may contain:

```text
tokens
authorization headers
user data
payment identifiers
emails
session information
```

Before sending logs to an AI Agent:

```text
redact sensitive fields
limit time range
limit line count
filter to relevant errors
```

---

# 14. Payment Systems

Payment credentials must never be exposed to frontend code.

Use:

```text
Frontend
   |
   v
Backend
   |
   v
Payment Provider
```

Server-side secrets stay server-side.

Validate payment webhooks and signatures according to the provider's documented mechanism.

Never trust client-provided payment success values.

---

# 15. Telegram Bots

Telegram Bot API credentials must remain server-side.

Do not expose them in:

```text
frontend
public repository
documentation
screenshots
logs
```

Webhook endpoints should be validated according to the bot architecture.

---

# 16. AI + Production Access

Default:

```text
AI can prepare
Human approves
Production changes execute through controlled automation
```

The AI Agent should not have unnecessary:

```text
root
database superuser
payment provider admin
domain registrar owner
full cloud administrator
```

access.

Use service-specific credentials with minimum privileges.

---

# 17. Incident Rule

If you suspect:

```text
token leak
credential leak
unauthorized login
unexpected production deployment
malicious commit
compromised AI Agent
```

stop normal automation and switch to incident response.

First priorities:

```text
contain
rotate credentials
preserve evidence/logs
identify affected systems
restore trusted state
```

---

# 18. Security Principle

> **Never make an AI Agent the only thing standing between a coding mistake and a production compromise.**

Use layers:

```text
least privilege
+
secret separation
+
branch protection
+
automated checks
+
deployment approval
+
backups
+
monitoring
```
