# Deploying the Primo MCP server remotely

Claude custom connectors (claude.ai, Claude Desktop, Cowork, mobile) do not
connect to a server on your own machine. Claude connects from Anthropic's
cloud, so the server must be:

- reachable on the **public internet** (not only on the campus network or VPN)
- served over **HTTPS on port 443** (URLs with other ports, e.g. `:8443`, are not accepted)
- speaking **Streamable HTTP** at a path such as `https://<host>/mcp`

This server needs **no API key or secrets** for Primo: it uses OneSearch's
public guest endpoints, the same ones the public OneSearch website uses.

---

## 1. Proof of concept on Render

1. Push this branch to GitHub.
2. On [render.com](https://render.com): **New → Blueprint**, connect the
   GitHub repository, choose this branch, and apply. Render reads
   `render.yaml`, builds the `Dockerfile` and starts the service.
   (Alternatively, use **New → Web Service**, pick **Docker** as the runtime,
   and set the health check path to `/health`.)
3. When the deploy is live, open `https://<service>.onrender.com/health`.
   It should return `{"status":"ok"}`.
4. In Claude: **Customize → Connectors → Add → Custom → Web**, name it
   (e.g. "Towson OneSearch"), and enter `https://<service>.onrender.com/mcp`.
   No authentication is needed.
5. In a new chat, enable the connector and try: *"Find peer-reviewed articles
   on climate change policy in Towson's library"* or *"Cite this record in APA"*.

**Free plan:** the service sleeps after a period without traffic and takes up
to about a minute to wake, which can make Claude's first call time out. Open
`/health` before a demo, or switch `plan` in `render.yaml` to a paid plan to
keep it always on.

Render sets `RENDER_EXTERNAL_HOSTNAME`, which the server adds to its allowed
hostnames automatically. If you add a custom domain, also set
`MCP_ALLOWED_HOSTS` to that domain.

## 2. Running it anywhere else (Docker)

```bash
docker build -t primo-mcp .
docker run -p 8000:8000 -e MCP_ALLOWED_HOSTS=primo-mcp.towson.edu primo-mcp
```

The container listens on plain HTTP on `$PORT` (default 8000). TLS on 443
is provided in front of it, by a load balancer or a reverse proxy. A minimal
Caddy config, which also obtains the certificate:

```
primo-mcp.towson.edu {
    reverse_proxy 127.0.0.1:8000
}
```

Without Docker:

```bash
pip install .
MCP_ALLOWED_HOSTS=primo-mcp.towson.edu \
  primo-mcp-server --transport streamable-http --host 0.0.0.0 --port 8000
```

## 3. Hosting settings

| Variable | Default | Purpose |
|---|---|---|
| `MCP_TRANSPORT` | `stdio` | `streamable-http` for remote hosting (the Docker image sets it) |
| `MCP_HOST` | `127.0.0.1` | Bind address; `0.0.0.0` in a container or behind a proxy |
| `PORT` / `MCP_PORT` | `8000` | Listen port (`PORT` is what Render and similar platforms set) |
| `MCP_ALLOWED_HOSTS` | — | Comma-separated public hostname(s). Requests with any other `Host` header get `421`. If unset while bound to `0.0.0.0`, the check is off and a warning is logged |
| `MCP_STATELESS` | `true` | No per-client session state in the transport, so requests need no sticky routing |
| `PRIMO_RAG_MAX_SESSIONS` | `20` (`500` in the image) | How many citation-guardrail retrievals are kept in memory across all users |

CLI flags `--transport`, `--host` and `--port` override the environment.
All `PRIMO_*` settings in `.env.example` work the same way as environment
variables.

The MCP endpoint is `/mcp`; `/health` is a liveness check.

## 4. Troubleshooting

| Symptom | Cause |
|---|---|
| `421 Invalid Host header` in the logs | The public hostname is not in `MCP_ALLOWED_HOSTS` |
| Claude can't connect, server logs show nothing | The server isn't publicly reachable (firewall, VPN, campus-only DNS) or the URL has a non-443 port |
| `404` | Wrong path; the endpoint is `/mcp` |
| First call after a while times out | Render free plan waking up |
| Search returns "Error searching Primo" | The host can't reach `usmai-tu.primo.exlibrisgroup.com` (outbound firewall) |

---

## 5. Moving to Towson infrastructure — what IT needs to provide

1. **A host for one container** (or a Python 3.11+ environment): a VM,
   Kubernetes, or a container platform. It is light: one process, a small
   amount of memory, no database, no disk storage.
2. **A public HTTPS hostname on port 443**, e.g. `primo-mcp.towson.edu`,
   with a certificate from a recognised authority (e.g. Let's Encrypt or the
   university's certificate provider).
3. **Inbound access from the public internet** to that hostname. Requests
   come from Anthropic's cloud, not from campus, so a campus-only or
   VPN-only service will not work. If IT wants to restrict inbound traffic
   to Anthropic's IP ranges, those are published in Anthropic's
   documentation.
4. **Outbound HTTPS** to `usmai-tu.primo.exlibrisgroup.com` (Ex Libris).
5. **Run one instance** for now. Citation-guardrail sessions
   (`primo_rag_retrieve` → `primo_rag_validate`) are held in memory, so
   several instances behind a load balancer would not share them. Search,
   record lookup and citation tools are unaffected.

### Security notes

- **No authentication.** Anyone with the URL can call the tools. They only
  return public OneSearch data (the same as the public website), so this is
  reasonable for a proof of concept. Patron-specific features would need
  OAuth 2.0.
- **Rate limiting.** Consider a per-IP rate limit at the proxy so a public
  URL can't be used to flood Ex Libris on Towson's behalf.
- **Librarian directory.** If `PRIMO_LIBRARIANS_FILE` is used, mount it at
  runtime; never build staff data into the image (`.dockerignore` excludes it).
- **LLM fallback.** `PRIMO_LLM_PROVIDER=sampling` depends on the client
  supporting MCP sampling; leave the LLM fallback off for remote use, or use
  `PRIMO_LLM_PROVIDER=openai` with the key supplied as an environment secret.
- **Logs.** Search queries can appear in server logs; treat them as user data.
