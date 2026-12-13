#!/bin/sh
set -e

BASE_URL="https://entra-local:8443/admin/api"

# 1. Create mock group
curl -k -s -X POST "$BASE_URL/groups" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "22222222-2222-2222-2222-222222222222",
    "displayName": "Engineering"
  }' || true

# 2. Create mock user
curl -k -s -X POST "$BASE_URL/users" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "33333333-3333-3333-3333-333333333333",
    "displayName": "Ada Lovelace",
    "userPrincipalName": "ada@contoso.local",
    "password": "DevPassword123!"
  }' || true

# 3. Assign user to Engineering group
curl -k -s -X POST "$BASE_URL/groups/22222222-2222-2222-2222-222222222222/members" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "33333333-3333-3333-3333-333333333333"
  }' || true

# 4. Register Spring Boot API (Resource Server)
curl -k -s -X POST "$BASE_URL/applications" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "55555555-5555-5555-5555-555555555555",
    "displayName": "Spring Boot API",
    "identifierUris": ["api://55555555-5555-5555-5555-555555555555"]
  }' || true

# 5. Register React SPA (Public Client)
curl -k -s -X POST "$BASE_URL/applications" \
  -H "Content-Type: application/json" \
  -d '{
    "appId": "44444444-4444-4444-4444-444444444444",
    "displayName": "React Frontend",
    "redirectUris": ["http://localhost:5173"],
    "isPublicClient": true
  }' || true
