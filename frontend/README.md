# ITR Agent web client

From the repository root, run `npm --prefix frontend ci` and `npm --prefix frontend run dev`. Start the Python server in a second terminal. The development server forwards API requests to port 8000. Set ITR_API_TARGET to use a different backend.

The session ID in the route lets a fresh browser reconnect to server checkpoints. The processing page renders each interrupt from the server response and posts its ID with the answer. The results page reads the selected breakdown and download availability from the API.

Run `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run build` and `npm --prefix frontend test`. Playwright requires the backend virtual environment and Chromium or Edge. [Setup and browser prerequisites](../docs/SETUP.md)
