# ADR-0003: Restrict Internet Egress Strictly to M5 Tool Layer via NetworkPolicy

- **Status:** Accepted
- **Context:** Scout agents (M4) fetch external pages from Hacker News, GitHub, YC, and Reddit. Untrusted external text can contain prompt-injection directives, and unrestricted pod egress creates SSRF/exfiltration risk.
- **Options:**
  1. Allow each agent pod to call external APIs directly
  2. Route all external HTTP calls through M5 Tool Layer (`POST /fetch`) and enforce a Kubernetes `NetworkPolicy`
- **Decision:** Option 2 — `default-deny-egress` in `idea-validator` namespace, allowing DNS (`UDP/TCP 53`), internal pod-to-pod traffic, and external `0.0.0.0/0` egress **only** for pods with label `app: tools`.
- **Why:** Centralizes domain allow-listing, `robots.txt` compliance, per-domain rate limiting, response caching, and prompt-injection sanitization in one auditable service.
- **Cost:** Requires a CNI plugin that enforces `NetworkPolicy` (Calico or Cilium) and adds one internal HTTP hop per external fetch.
- **AI Use:** NetworkPolicy YAML and sanitizer regexes drafted with AI; tested against `tools` vs `verdict` pods by the team.
