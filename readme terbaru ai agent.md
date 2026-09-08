# VIRALINMAS

> **AI-Assisted Digital Product Ecosystem**
>
> A personal software ecosystem for building, operating, monitoring, marketing, and distributing Telegram Bots, SaaS products, and other digital products from one integrated control platform.

---

## 1. Project Overview

**VIRALINMAS** is not a single Telegram bot and not only an admin dashboard.

It is an ecosystem designed to become the central operating system for a growing portfolio of software products.

The ecosystem currently includes or is planned to include:

- Telegram Payment Bot
- Telegram Media/File Sharing Bot
- Telegram Menfess Bot
- Other Telegram Bots
- VIRALINMAS Control Center
- Product Marketplace / Product Store
- Subscription and License Management
- Customer Management
- Payment Management
- Infrastructure and Production Monitoring
- Social Media / Promotion Monitoring
- Promotion and Content Automation
- POS SaaS
- Other future SaaS products
- Personal Portfolio / Professional Website
- VIRALINMAS AI Agent Operating System

The long-term goal is to make VIRALINMAS a system where software products can be:

1. Built
2. Deployed
3. Monitored
4. Maintained
5. Sold or rented
6. Supported
7. Promoted
8. Analyzed
9. Improved

with **AI Agents assisting throughout the entire lifecycle**.

---

# 2. Core Vision

VIRALINMAS should be treated as a **Digital Product & Automation Ecosystem**.

The core concept:

```text
                        VIRALINMAS
                DIGITAL PRODUCT ECOSYSTEM
                             |
        +--------------------+--------------------+
        |                    |                    |
     PRODUCTS             CONTROL              GROWTH
        |                  CENTER                |
        |                    |                    |
   Telegram Bots       Operations            Social Media
   SaaS Products       Monitoring            Campaigns
   Future Products     Analytics             Content
   Custom Products     Customers             Promotion
                        Billing              Analytics
                             |
                             |
                    VIRALINMAS AI AGENT OS
                             |
             +---------------+---------------+
             |               |               |
          BUILD           OPERATE          GROW
             |               |               |
        Dev Agents       DevOps Agent      Growth Agent
        QA Agent         Security Agent   Content Agent
        Architect        Monitoring        Marketing
        Agent            Agent             Analyst
```

### Primary objective

Build a scalable personal software business infrastructure where new products can be added without rebuilding the whole ecosystem from scratch.

---

# 3. Important Terminology

### VIRALINMAS Ecosystem

The entire collection of products, infrastructure, control systems, automation, and AI-agent systems.

### VIRALINMAS Control Center

The internal central management platform.

It is the **control plane / operations center**, not the product itself.

### Product

A software product offered through the VIRALINMAS ecosystem.

Examples:

- Payment Bot
- Media Bot
- Menfess Bot
- POS SaaS
- Future SaaS products

### Product Marketplace / Store

The customer-facing system where products can be discovered, evaluated, purchased, rented, or subscribed to.

### AI Agent OS

The AI layer responsible for assisting development, QA, operations, security, product management, growth, support, and automation.

---

# 4. Architecture Principles

The architecture must follow these principles.

## 4.1 Products should remain modular

Do NOT turn all bots and SaaS products into one giant codebase unless there is a clear technical reason.

Preferred concept:

```text
VIRALINMAS
|
+-- Control Center
+-- Product Store
+-- Portfolio
+-- Automation
+-- AI Agent OS
|
+-- bot-payment
+-- bot-media
+-- bot-menfess
+-- bot-support
+-- pos-saas
+-- future-products
```

Each product should be independently maintainable and deployable.

---

## 4.2 Central control, independent products

The Control Center should manage or observe products through well-defined interfaces such as:

- APIs
- Webhooks
- Shared schemas
- Authentication
- Monitoring
- Service registration
- Deployment metadata
- Product metadata

The Control Center should not contain all product business logic.

---

## 4.3 Design for future products

The system must allow new products to be registered without redesigning the whole platform.

A future product should ideally be able to define:

```text
Product
├── identity
├── description
├── category
├── pricing
├── plans
├── features
├── subscription rules
├── license rules
├── deployment
├── monitoring
├── customer access
└── integrations
```

---

# 5. Product Business Model

VIRALINMAS may support multiple product models.

## Managed SaaS / Managed Bot

VIRALINMAS hosts and operates the product.

Customer pays recurring subscription.

Typical plans:

```text
Starter
Pro
Business
Enterprise
```

Exact pricing and limits are product-specific.

---

## Self-Hosted License

Customer receives software/license and deploys it independently.

Possible model:

```text
One-time license
+
Optional maintenance/support
```

---

## Custom Development

Customer requests a customized version or completely new system.

This should be handled separately from standard product subscriptions.

---

# 6. Planned Product Layer

## Telegram Products

Current / planned examples:

- Payment Bot
- Media Bot
- Menfess Bot
- Support/Ticket Bot
- Other Telegram automation products

## SaaS Products

Planned examples:

- POS SaaS
- Booking SaaS
- Other business SaaS products

## Custom Software

Potential:

- Internal dashboards
- Automation systems
- Business tools
- API integrations
- Custom bots

---

# 7. VIRALINMAS Control Center

The Control Center is the central internal dashboard for operating the ecosystem.

Expected areas:

```text
Dashboard
Products
Bots
Customers
Orders
Subscriptions
Licenses
Payments
Monitoring
Analytics
Infrastructure
Servers
Domains
API / Integrations
Logs
Notifications
Automation
AI Command Center
Settings
```

---

# 8. Control Center Responsibilities

The Control Center should eventually provide:

### Product Management

- Register products
- Product status
- Product version
- Product environment
- Product configuration
- Product documentation metadata
- Feature availability

### Bot Management

- Bot registry
- Bot status
- Bot health
- Bot configuration
- Logs
- Runtime information
- Deployment information

### Customer Management

- Users
- Organizations/customers
- Active subscriptions
- Expired subscriptions
- Product ownership
- Access status

### Commerce

- Orders
- Payments
- Subscriptions
- Plans
- Licenses
- Renewals
- Expiration
- Invoices/receipts where applicable

### Infrastructure

- VPS/server status
- CPU
- RAM
- Disk
- Services
- Application health
- Database health
- Error/log monitoring

---

# 9. Product Marketplace / Store

The customer-facing product system should eventually contain:

```text
Home
Products
Product Details
Pricing
Features
FAQ
Documentation
Checkout
Payment
Customer Dashboard
Subscriptions
Licenses
Support
```

Product pages should make it clear:

- What the product does
- Who it is for
- Available plans
- Feature limits
- Pricing
- Hosting model
- Support model
- Requirements
- Demo/screenshots where available

---

# 10. Subscription and License Architecture

Do not hardcode subscription rules throughout application code.

Prefer database/configuration driven design.

Example:

```text
products
product_plans
features
plan_features
subscriptions
licenses
orders
payments
customers
```

The application should read the active plan and permissions from the database/service layer.

Example conceptual flow:

```text
Customer
    |
    v
Subscription
    |
    v
Product Plan
    |
    v
Feature Permissions
    |
    v
Application Access
```

This makes plans easier to maintain and change.

---

# 11. Growth / Promotion System

VIRALINMAS also manages several social-media assets used to promote products.

Potential platforms:

- X
- Telegram
- Future platforms as needed

The goal is to monitor and improve promotion consistency.

Expected capabilities:

```text
Social Accounts
Campaigns
Content
Posting Schedule
Activity
Reach
Engagement
Clicks
Conversions
Performance
Account Health
```

---

# 12. Promotion Automation

The long-term system should support a controlled workflow:

```text
Campaign
   |
   v
Content Planning
   |
   v
Content Generation
   |
   v
Approval
   |
   v
Scheduling
   |
   v
Publication
   |
   v
Tracking
   |
   v
Analytics
   |
   v
Optimization
```

Automation must respect the rules and APIs of the relevant platforms.

Do not design around bypassing platform protections, rate limits, or account restrictions.

---

# 13. AI Agent Operating System

AI is a first-class component of VIRALINMAS.

The goal is NOT merely to use an AI chatbot for coding.

The goal is to create an **AI-assisted operating system for software development and business operations**.

Concept:

```text
                       HUMAN OWNER
                            |
                            v
                   AI ORCHESTRATOR
                            |
          +-----------------+------------------+
          |                 |                  |
        BUILD             OPERATE            GROW
          |                 |                  |
      CTO Agent          DevOps Agent       Growth Agent
      Dev Agent          Security Agent     Content Agent
      FE Agent           Monitoring Agent   Marketing Agent
      BE Agent           Support Agent      Analyst Agent
      QA Agent
```

---

# 14. Recommended AI Agent Roles

## CTO / Architect Agent

Responsibilities:

- Understand project requirements
- Produce architecture
- Break features into tasks
- Recommend technical approaches
- Review architectural consistency
- Maintain technical decisions

---

## Backend Agent

Responsibilities:

- Backend code
- APIs
- Database logic
- Integrations
- Telegram business logic
- Payment integrations
- Authentication/authorization

---

## Frontend Agent

Responsibilities:

- Dashboard UI
- Customer UI
- Landing pages
- Responsive interfaces
- UX implementation
- Component structure

---

## QA Agent

Responsibilities:

- Unit tests
- Integration tests
- Regression tests
- Edge cases
- Bug reproduction
- Bug detection
- Release verification

---

## Security Agent

Responsibilities:

- Secrets review
- Authentication
- Authorization
- Input validation
- Dependency security
- API security
- Webhook security
- Permission review

Never expose:

- Bot tokens
- API keys
- Database passwords
- Private keys
- Service credentials
- Other secrets

---

## DevOps Agent

Responsibilities:

- Docker
- VPS
- Deployment
- CI/CD
- Service health
- Logs
- Monitoring
- Backup checks
- Rollback preparation

---

## Product Agent

Responsibilities:

- PRD
- Feature specifications
- Product positioning
- Pricing structure
- Package design
- Documentation
- Release notes

---

## Growth Agent

Responsibilities:

- Promotion strategy
- Campaign planning
- Content planning
- Performance analysis
- Conversion analysis
- Schedule recommendations

---

## Content Agent

Responsibilities:

- Social copy
- Product announcements
- Educational content
- Campaign variations
- Product descriptions
- Landing-page copy

---

## Support Agent

Responsibilities:

- Documentation-based support
- FAQ
- Ticket triage
- Common troubleshooting
- Escalation to human owner

---

# 15. AI Agent Workflow

Preferred workflow:

```text
Human Request
      |
      v
AI Orchestrator
      |
      v
Task Breakdown
      |
      +----> Architect Agent
      |
      +----> Developer Agent
      |
      +----> QA Agent
      |
      +----> Security Agent
      |
      +----> DevOps Agent
      |
      v
Review / Approval
      |
      v
Production
      |
      v
Monitoring
```

Agents must not blindly overwrite unrelated project code.

---

# 16. Development Rules for AI Agents

Every AI Agent working on VIRALINMAS should follow these rules.

### Rule 1 — Understand before editing

Before modifying code:

1. Inspect the repository
2. Identify relevant files
3. Understand current architecture
4. Identify dependencies
5. Identify existing patterns

Do not assume the implementation.

---

### Rule 2 — Make focused changes

Prefer:

```text
small feature slice
or
2–5 related files
```

rather than rewriting the entire repository.

Avoid unrelated refactoring.

---

### Rule 3 — Preserve working functionality

Before changing existing features, identify:

- Existing behavior
- Existing API contracts
- Existing database schema
- Existing environment variables
- Existing integrations

Do not remove functionality without a reason.

---

### Rule 4 — Test after changes

Every meaningful code change should be followed by appropriate checks.

Examples:

```text
Lint
Type checking
Unit tests
Integration tests
Application startup
API checks
Manual smoke test
```

---

### Rule 5 — Report exactly what changed

Every completed agent task should summarize:

```text
Changed
Files
Reason
Tests
Known issues
Next recommended task
```

---

### Rule 6 — Do not fabricate completion

An AI Agent must never claim:

- "tested" when it did not test
- "deployed" when it did not deploy
- "fixed" when the bug was not verified
- "secure" without appropriate review

State uncertainty clearly.

---

# 17. Git / Branching Principles

Use GitHub as the source of truth for source code.

Preferred workflow:

```text
main
 |
 +-- feature/...
 +-- fix/...
 +-- refactor/...
 +-- chore/...
```

AI Agents should avoid directly making risky changes to `main`.

For major changes:

```text
Issue
   |
   v
Branch
   |
   v
Implementation
   |
   v
Tests
   |
   v
Review
   |
   v
Merge
```

---

# 18. Environment Separation

Use clear environments where practical:

```text
Development
Staging
Production
```

Production credentials and secrets must not be committed to Git.

Use:

```text
.env
secret manager
environment variables
deployment secrets
```

and maintain:

```text
.env.example
```

without real secrets.

---

# 19. Security Rules

Never commit secrets.

Examples of forbidden repository content:

```text
Telegram Bot Token
API Keys
Payment Gateway Secret
Database Password
SSH Private Key
JWT Secret
OAuth Secret
Private credentials
```

Use environment variables or appropriate secret management.

Security-sensitive changes require explicit verification.

---

# 20. Database Principles

Database design should prioritize:

- Clear ownership
- Explicit relationships
- Referential integrity where appropriate
- Migration-based changes
- Backward compatibility when practical
- Avoiding duplicated source-of-truth data

Business rules that frequently change should prefer configuration/database-driven design instead of hardcoding.

---

# 21. Monitoring Principles

Production services should eventually expose or report:

```text
Service Status
Health
CPU
Memory
Disk
Error Rate
Latency
Database Status
Queue/Worker Status
Restart Count
Last Deployment
Last Error
```

Monitoring should distinguish between:

```text
Healthy
Warning
Critical
Unknown
```

---

# 22. Personal Portfolio

The personal website is separate from the Control Center.

Purpose:

- Personal branding
- Showcase projects
- Showcase products
- Case studies
- Services
- Technologies
- Contact

Concept:

```text
Personal Portfolio
|
+-- Home
+-- About
+-- Projects
+-- Products
+-- Case Studies
+-- Services
+-- Technologies
+-- Contact
```

The portfolio represents the **person and work**.

VIRALINMAS represents the **product ecosystem/business system**.

---

# 23. Recommended Repository Ecosystem

Possible long-term repository structure:

```text
VIRALINMAS
|
+-- viralinmas-control
|   +-- Internal Control Center
|
+-- viralinmas-store
|   +-- Product Marketplace
|
+-- viralinmas-portfolio
|   +-- Personal Website
|
+-- viralinmas-automation
|   +-- Automation workflows
|
+-- viralinmas-agent-os
|   +-- Agent instructions
|   +-- Agent skills
|   +-- Agent tools
|   +-- Agent workflows
|
+-- bot-payment
|
+-- bot-media
|
+-- bot-menfess
|
+-- bot-support
|
+-- pos-saas
|
+-- future-products
```

This is a target architecture, not a requirement to create every repository immediately.

---

# 24. AI Agent Context: How to Read This Repository

Any AI Agent joining this project should treat this README as the **high-level source of project context**.

Before beginning significant work, the Agent should identify:

```text
1. What repository am I in?
2. What product does this repository represent?
3. How does this repository connect to VIRALINMAS?
4. What stack is currently used?
5. What is already implemented?
6. What is currently being developed?
7. What APIs/services does it depend on?
8. What database does it use?
9. What production environment does it use?
10. What files should not be changed?
```

Do not assume the target architecture is already fully implemented.

The repository's actual code and configuration are the source of truth for implementation details.

This README describes the ecosystem vision and architectural direction.

---

# 25. Current State

> **IMPORTANT:** This section should be updated whenever the project reaches a meaningful milestone.

Current known ecosystem:

```text
[ACTIVE / IN DEVELOPMENT]

Telegram Payment Bot
Telegram Media Bot
Telegram Menfess Bot
VIRALINMAS Control Center
```

Planned:

```text
Product Marketplace
Customer Dashboard
Subscription System
License System
Growth Center
Social Media Monitoring
Promotion Automation
POS SaaS
Personal Portfolio
VIRALINMAS AI Agent OS
```

Use the actual repository status as the final authority.

---

# 26. Project Status Format

When updating this README, use a simple status format:

```text
DONE
IN PROGRESS
PLANNED
BLOCKED
EXPERIMENTAL
DEPRECATED
```

Example:

```text
Control Center
Status: IN PROGRESS

Product Registry
Status: DONE

Subscription System
Status: PLANNED
```

---

# 27. AI Agent Task Format

When assigning a task to an AI Agent, prefer:

```text
Objective:
What needs to be achieved?

Context:
Why is this needed?

Scope:
Which part of the system should change?

Constraints:
What must not be changed?

Acceptance Criteria:
How do we know it is complete?

Validation:
What tests/checks must pass?
```

Example:

```text
Objective:
Add product-plan management to the Control Center.

Scope:
Backend + database + admin UI.

Constraints:
Do not change existing authentication.

Acceptance Criteria:
- Admin can create a plan
- Admin can edit a plan
- Plan can be activated/deactivated
- Existing products continue working

Validation:
- Application starts successfully
- Database migration succeeds
- CRUD tests pass
```

---

# 28. AI Agent Handoff Format

After completing a task, an Agent should report:

```text
## Task Completed

### Summary
<what was implemented>

### Files Changed
- path/to/file
- path/to/file

### Database Changes
<details or none>

### API Changes
<details or none>

### Tests
<tests executed and results>

### Remaining Issues
<issues or none>

### Next Recommended Task
<next logical task>
```

---

# 29. Definition of Done

A feature should not be considered complete only because code was written.

A meaningful feature should satisfy:

```text
Requirements understood
        +
Implementation completed
        +
Existing functionality preserved
        +
Tests/checks completed
        +
Error handling considered
        +
Security considered
        +
Documentation updated where needed
        +
Git changes reviewable
```

---

# 30. Long-Term Goal

The desired end state is:

```text
                         VIRALINMAS
                              |
             +----------------+----------------+
             |                |                |
          PRODUCTS          OPERATIONS       GROWTH
             |                |                |
        Bots + SaaS      Control Center    Marketing
             |                |                |
             +----------------+----------------+
                              |
                       AI AGENT OS
                              |
                  +-----------+-----------+
                  |           |           |
                BUILD       OPERATE      GROW
                  |           |           |
               Coding       DevOps       Growth
               QA           Security     Content
               Product      Monitoring   Analytics
                              |
                              v
                       HUMAN OWNER
```

The long-term vision is a **highly automated software product operation** where the human owner makes strategic decisions while AI Agents help execute repetitive technical, operational, analytical, and growth tasks.

---

# 31. Important Instruction for Future AI Agents

**Do not treat this README as permission to redesign the entire project.**

The README defines:

- Vision
- Architecture direction
- Roles
- Principles
- Long-term goals

It does NOT authorize:

- Full rewrites
- Unrelated refactoring
- Database destruction
- Secret exposure
- Breaking production behavior
- Replacing working architecture without justification

Always inspect the current repository before making changes.

Prefer incremental, testable, reversible improvements.

---

# 32. First-Priority Development Direction

When there is no more specific task, prioritize the ecosystem in approximately this order:

```text
1. Stabilize existing production bots
2. Stabilize VIRALINMAS Control Center
3. Build centralized product registry
4. Build customer / order / subscription foundations
5. Build Product Marketplace
6. Build monitoring and infrastructure visibility
7. Build Growth Center
8. Build AI Agent OS
9. Increase automation
10. Add future SaaS/products
```

Do not work on a lower-priority layer if it would destabilize production.

---

# 33. Guiding Principle

> **Build the system so that adding the next product is easier than adding the previous product.**

VIRALINMAS should become increasingly reusable, modular, observable, and AI-assisted over time.

---

## Final Project Definition

**VIRALINMAS is an AI-assisted digital product ecosystem for building, operating, monitoring, marketing, and distributing Telegram Bots, SaaS products, and future digital products through a centralized control platform.**

Its ultimate goal is to become the operating system for a personal software business.
