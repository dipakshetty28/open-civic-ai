# ADR 0001: Monorepo and service boundaries

Status: accepted.

Use one contract-first monorepo with independently containerized web, API, worker, and sandbox services plus shared typed packages. This preserves atomic contract changes while retaining runtime isolation and separate IAM/scaling.
