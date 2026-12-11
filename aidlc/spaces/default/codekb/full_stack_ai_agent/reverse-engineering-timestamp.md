# Reverse Engineering Timestamp

## Run Record

- Date: 2026-12-11
- Commit: 343d3dabd95401cb56a83703f1149d1afe77a892

## Scope of Analysis

```yaml
scope_version: 1
kind: full
intent: module-boundary-refactor
fingerprint: 7c98198fe9fda30a4da90e2001917cea72322854
analyzed:
  paths:
    - ./
  components:
    - module-auth
    - module-users
    - module-workspaces
    - module-organizations
    - module-members
    - module-authorization
    - module-conversations
    - module-folders
    - module-files
    - module-shares
    - module-llm
    - module-ai
    - backend-common
    - backend-config-database
    - backend-entrypoint
    - backend-tools
    - frontend-app-routes
    - feature-admin
    - feature-auth
    - feature-chat
    - feature-organizations
    - feature-shares
    - feature-workspaces
    - frontend-shared
    - frontend-generated-client
    - backend-tests
    - frontend-tests
    - db-schema-migrations
    - deploy-ci-docs
shallow:
  paths:
    - docs/
    - db/
    - deploy/
    - backend/src/app/tools/
    - backend/src/app/database/generated_tables.py
    - frontend/src/components/ui/
    - frontend/src/components/ai-elements/
    - frontend/src/generated/
    - frontend/e2e/
```
