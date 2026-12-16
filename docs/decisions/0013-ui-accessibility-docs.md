# Day 13: UI polish, accessibility, documentation and deployment feasibility

## Routing and pages
React Router 7 (React 18 compatible) provides the spec section 5 routes. The interview, report and progress panels stay router-independent and receive optional callbacks, so their tests and behaviour are unchanged. `/interviews/:id` is a single route, `new` included, so creating a session updates the URL without remounting the panel mid-request. The dashboard shows only API data and explicit empty states.

## Gap found and closed
The new-session form never sent `resume_id` or `jd_id`, so interviews were not personalised even though the backend supports it. The form now offers saved resumes and job descriptions, with a test asserting they are sent.

## Busy and expired sessions
Capacity rejections now carry `Retry-After: 2`, and CORS exposes the header so the browser can read it. Other 503s (timeouts, model failures) carry no header and are not retried. The shared client retries marked responses with backoff for up to 60 seconds and shows a busy banner. Turn submission stays idempotent through `client_turn_id` and `expected_version`. Any 401 returns the user to sign-in with an explanation. There is no token refresh yet, so a session lasts as long as the Supabase access token.

## Accessibility
- Landmarks: header, primary nav, main and footer, plus a skip link. Focus moves to the page `h1` after navigation, and each page sets a document title.
- Theme tokens are CSS variables with dark and light values, following the OS or an explicit choice. Every checked text pair meets WCAG AA (4.5:1) in both themes. A green chip that measured 4.35:1 in light mode was darkened.
- axe-core found heading-level skips, accessible names that did not contain the visible text, and an `aria-label` on a role-less `div`. All three are fixed, and axe now reports 0 violations on 8 routes × 2 themes.
- Status messages use `role="status"`; errors use `role="alert"`.

## Documentation
The README now starts with a quick start and a page guide. The verification history moved unchanged to `docs/verification-log.md`. New: `docs/architecture/overview.md` and `docs/deployment.md`. Deployment conclusion: the local demo is the deployment. Free hosts reviewed on 15 December 2026 either lack the memory for local models or no longer offer free compute.
