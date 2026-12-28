# Hosting v2.55.1

Use a single long-running server process with persistent SCM_DATA_DIR for shared weekly editing. The included render.yaml uses one worker. Run configure_roles.py in the server environment or supply SCM_ADMIN_HASH and SCM_WAREHOUSE_HASH as separate Werkzeug-generated password hashes in private environment settings. Use HTTPS and SCM_SECURE_COOKIE=1 when sharing over HTTPS. Guests can view all dashboard information.

Vercel serverless instances do not share the in-memory sign-in sessions or process locks. The optional Blob mirror does not coordinate concurrent writes. Serverless deployment is unsuitable for this release's shared editing workflow. Use the persistent server setup described in README.md.
