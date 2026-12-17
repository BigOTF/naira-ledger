# Naira Ledger frontend

See the [project guide](../README.md) for setup, the sample statement walkthrough,
privacy constraints and the test API. Run npm commands in this directory.

- `npm ci` installs locked dependencies.
- `npm run dev` starts the dashboard on http://localhost:3000.
- `npm test` runs the upload, review and chat component tests.
- `npm run lint` checks the frontend.
- `npm run build` builds the production application.
- `npm run test:e2e` tests that build in a browser with the local FastAPI test server.
  Stop other servers on ports 3100 and 8100 first.

Keep model credentials in the backend. The browser uses only NEXT_PUBLIC_API_URL
and defaults to http://localhost:8000.
