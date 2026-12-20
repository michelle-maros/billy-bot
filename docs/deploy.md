# Put the app online (Supabase, API, frontend)

You do this once. Until then the app only runs on your computer. The order
matters: database, then the API, then the website.

Website screens change names now and then. If a button below is called
something slightly different, look for the closest one. Never paste a password
or key into a chat: put it in the place named in each step.

## 0. Your own copy on GitHub

Railway and Vercel deploy from a GitHub repository. Create a **private**
repository on your own GitHub account and push this folder to it. If you have
never used git, ask Claude to do it for you: it creates the empty repository
with you and runs the push commands. You can also fork this repo and make the
fork private. Your personal files (`.env`, `private/user/`)
are ignored by git and never leave your computer.

## 1. Supabase (database and login)

1. Create a free project at supabase.com. Choose a region near you and save the
   database password somewhere safe.
2. Database connection: press **Connect** at the top of the project and copy the
   **Session pooler** connection string (the host contains `pooler.supabase.com`).
   Put it in your local `.env` as `DATABASE_URL`, replacing the password
   placeholder. The direct host does not work on many networks.
3. Project URL and public key: **Project Settings**, then **API** (or **API
   Keys**). Copy the **Project URL** and the **anon / publishable** key. You need
   them in steps 2 and 3. Never use the `service_role` key anywhere in this app.
4. Login: **Authentication**, then **Sign In / Providers**. Make sure **Email** is
   enabled and turn **off** "Allow new users to sign up".
5. **Authentication**, then **Users**, then **Add user**. Create your own user
   with your email and a password, and tick **Auto Confirm User** so you do not
   have to wait for a confirmation email. This is how you will log in.
6. **Authentication**, then **URL Configuration**. Set **Site URL** to your
   website address from part 3 (come back to this after step 3.4). Without it the
   "forgot my password" link points to the wrong place.
7. Back on your computer, create the tables and categories (README step 3)
   against this database.

## 2. The API (Railway)

1. Create an account at railway.com, then **New Project**, **Deploy from GitHub
   repo**, and pick your repository. The `Procfile` already says how to start it.
2. Open the service, then **Variables**, and add:
   - `DATABASE_URL`: the same Session pooler string
   - `SUPABASE_URL`: the Project URL from step 1.3
   - `ALLOWED_USER_EMAILS`: your login email (only this person can use the API)
   - `HOME_TIMEZONE`: for example `America/Bogota`
   - Only if you want the Telegram bot, the extra variables in `docs/telegram-bot.md`
3. **Settings**, then **Networking**, then **Generate Domain**. That is your API
   address, like `https://something.up.railway.app`.
4. Check it: open `https://<your-api-address>/health` in a browser. You should
   see `{"ok":true}`. Any other page answers 401 until you log in, which is
   correct.

## 3. The website (Vercel)

1. Create an account at vercel.com, then **Add New**, **Project**, and import
   your GitHub repository.
2. Set **Root Directory** to `frontend`. This is the step people miss.
3. Add these **Environment Variables**:
   - `NEXT_PUBLIC_SUPABASE_URL`: the Project URL
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`: the anon / publishable key
   - `API_PROXY_TARGET`: your API address from step 2.3, with no trailing slash
4. **Deploy**. Vercel gives you an address like `https://your-app.vercel.app`.
5. Check it: open `https://<your-site>/api/health`. It should show
   `{"ok":true}`, which proves the website reaches your API. Then open the site
   and log in with the user from step 1.5.

## If something fails

- Login says the account has no access: `ALLOWED_USER_EMAILS` on the API must be
  exactly the login email. Change it on Railway and let it redeploy.
- Every page shows 401 after logging in: `SUPABASE_URL` on the API is missing or
  belongs to another project.
- The site loads but shows no data: `API_PROXY_TARGET` is wrong. Redeploy the
  site after fixing it, the value is read at build time.
- To try the screens with invented data before any of this, run
  `cd frontend && npm install && npm run dev:demo` and open `http://localhost:3000`.
