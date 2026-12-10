# Deployment — SCM IDP Dashboard v2.49.8

**This version has no application access control.** Do not deploy it to a public URL. Anyone who reaches it can read, replace and clear shared operational data. Use a private network or restrict access at the hosting/network layer. Any hosting-provider access screen is external to the application.

No application password or session signing key is needed. Retain `SCM_UTC_OFFSET_HOURS=8` and any storage configuration needed for your installation. Vercel runtime disk is temporary; use a connected private Blob store for cross-instance durability. Modern OIDC Blob connections require the project store connection and request token; legacy Blob credentials are also supported. These are storage service credentials, not user login credentials. Redeploy after changing storage connections.

Check `/health`: `version` must be `2.49.8`, `status` should be `ok`, `deployment_ready` should be true, and `blocking_issues` should be empty. On Vercel confirm `persistent_storage=true` before relying on imports across instances. Without Blob, the runtime fallback may lose writes on cold starts. Back up existing data before deploying. Hard-refresh any stale browser tab once after release.
