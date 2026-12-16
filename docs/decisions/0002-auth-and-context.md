# Day 2 auth and context decisions

- Supabase email/password Auth is used from the browser with its public anon key. The backend validates each bearer token through Supabase Auth and never uses the service-role key.
- Backend queries include the verified user ID for ownership. RLS is enabled on new public tables without anon policies to prevent direct Data API access. A later migration can add policies if direct client access is needed.
- PDF bytes are parsed in memory and discarded after text-based context extraction. Only editable extracted lists and the filename are stored. This avoids storing raw personal documents before private storage and retention policy are ready.
- The initial context extractor is explicit rules (`rules-v1`), not an LLM. Scanned PDFs return a clear error.
- The existing local PostgreSQL Compose setup and a remote Supabase database use the same Alembic migrations. The local database can be used for development while Auth remains hosted.
