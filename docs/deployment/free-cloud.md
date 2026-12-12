# Free cloud deployment

Footflow can be previewed online using free-tier services. This is a demonstration/staging setup, not a production service-level commitment.

## Hosting layout

- **Frontend:** Cloudflare Pages, connected to this GitHub repository with the build root set to `apps/web`.
- **API:** Render Free web service, created from the root `render.yaml` blueprint.
- **Database:** Neon Free PostgreSQL. Do not use Render's free PostgreSQL for durable data because its free database expires.
- **Source and CI:** GitHub.

## 1. Create the Neon database

1. Create a Neon account and a PostgreSQL project.
2. Choose a nearby available region (Singapore is a reasonable starting point for India).
3. Copy the pooled or direct connection string.
4. In Render, set `DATABASE_URL` to the connection string using SQLAlchemy's Psycopg 3 driver prefix: `postgresql+psycopg://...`. Preserve Neon query parameters such as `sslmode=require`.

Keep the connection string private. Never commit it to GitHub.

## 2. Deploy the API to Render

1. Sign in to Render and connect the GitHub repository `adityaraprya/Footflow`.
2. Create a Blueprint deployment from the repository's `render.yaml`.
3. Choose the Free service plan.
4. Supply the Neon `DATABASE_URL` when prompted. Render generates `JWT_SECRET_KEY`.
5. After deployment, open the service URL plus `/health`. It should return a JSON status response.
6. Copy the API service origin (without `/health`).

The Render free API may sleep after 15 minutes without traffic. Its first request after sleeping can take about a minute. Its filesystem is ephemeral; do not store customer uploads or business records there.

## 3. Deploy the frontend to Cloudflare Pages

1. Sign in to Cloudflare and open Workers & Pages.
2. Create a Pages project and connect `adityaraprya/Footflow`.
3. Set the root directory to `apps/web`.
4. Set the build command to `npm run build`.
5. Set the build output directory to `out`.
6. Add the build environment variable `NEXT_PUBLIC_API_BASE_URL` with the Render API origin, for example `https://footflow-api.onrender.com`.
7. Deploy and copy the assigned `*.pages.dev` site origin.

The frontend is configured for Next.js static export. It does not require a continuously running Node.js frontend server.

## 4. Connect frontend and API securely

1. In the Render service environment, set `CORS_ORIGINS` to the exact Cloudflare Pages origin, including `https://` and excluding a trailing slash.
2. Redeploy the Render API.
3. Open the Pages website and test login, order list, product list and role-specific screens.

For preview branches, add only the exact origins that need access. Do not use a wildcard CORS origin.

## 5. Before sharing the demo

- Create a strong admin password and separate buyer accounts.
- Use fictional demo orders and customer details only.
- Do not upload confidential designs or real customer information.
- Keep Neon connection details and JWT secrets out of the repository.
- Export/backup the database regularly and test restoration.
- Set provider usage alerts and verify account billing settings; do not enable paid upgrades.
- Recheck each provider's current free-tier limits before relying on the service.

## Free-tier limitations

- Render Free services can sleep and have limited compute, bandwidth and monthly instance hours.
- Neon Free has finite storage, compute-hours and transfer quotas; its compute scales to zero after inactivity.
- Cloudflare free hosting has request/build/resource quotas.
- Free tiers and provider policies can change. A free deployment is suitable for a demo and controlled evaluation, not a guarantee of uninterrupted production service.
- Footflow does not yet have cloud file-upload storage, automated backups, production monitoring, browser end-to-end tests or a production incident-recovery process.
