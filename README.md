# Plutopress — free auto-updating news portal

Plutopress is a news portal for **plutopress.news**. It collects headlines from
trusted publishers (BBC, Al Jazeera, The Guardian, Times of Malta and more),
organises them by category, and links every story to the **original publisher**.
It never copies full articles.

It runs free on **GitHub Pages**. A GitHub Actions job rebuilds the site with
fresh headlines **every hour**, so you never update news yourself.

Categories: Malta, World, Politics, Business, Technology, Sport,
Entertainment, Health, Science, Lifestyle and Weather (Valletta forecast).

---

## What is in this package?

| File | What it does |
|---|---|
| `build.py` | Fetches the news feeds and builds the website. Python standard library only — nothing to install. |
| `index.html` | A ready-built copy of the site, so you can see it immediately. The hourly job rebuilds it. |
| `CNAME` | Tells GitHub Pages your domain is `plutopress.news`. |
| `.github/workflows/update.yml` | The hourly job: rebuild + publish to GitHub Pages. |
| `README.md` | This guide. |

---

## Step 1 — Create a GitHub account and repository

1. Go to <https://github.com> and create a free account (if you don't have one).
   Keep your password to yourself.
2. Click **+** (top right) → **New repository**.
3. Repository name: `plutopress`
4. Choose **Public** (GitHub Pages is free for public repositories).
5. Do **not** tick "Add a README" — you are uploading your own files.
6. Click **Create repository**.

## Step 2 — Upload the files

> **Important:** GitHub's web upload needs the **unzipped** files, not the zip.
> Unzip `plutopress-site.zip` on your computer first, open the folder, and
> upload everything inside it.

1. On your new repository page, click **uploading an existing file**
   (or **Add file → Upload files**).
2. Drag in **all** the files and folders from the unzipped package:
   `build.py`, `index.html`, `CNAME`, `README.md`, `.gitignore`, and the
   `.github` folder.
3. Wait for the upload to finish, then click **Commit changes**.

### Can't see the `.github` folder?

Folders starting with a dot are hidden on some computers.

- **Windows:** File Explorer → View → tick **Hidden items**.
- **Mac:** press **Cmd + Shift + .** (dot) in Finder to show hidden files.

If it still won't upload, create it by hand in GitHub:

1. In your repository: **Add file → Create new file**.
2. In the filename box, type exactly: `.github/workflows/update.yml`
   (typing the slashes creates the folders automatically).
3. Open `update.yml` from the package on your computer, copy all of it, and
   paste it into GitHub.
4. Click **Commit changes**.

## Step 3 — Turn on GitHub Pages

1. In your repository, open **Settings → Pages** (left sidebar).
2. Under **Build and deployment → Source**, choose **GitHub Actions**.
3. Open the **Actions** tab. If GitHub asks, click
   **I understand my workflows, enable them**.
4. You should see the workflow **"Update and deploy Plutopress"** run.
   When it finishes with a green tick, your site is live at
   `https://YOUR-USERNAME.github.io/plutopress/`
   (replace `YOUR-USERNAME` with your GitHub username).

## Step 4 — Connect your domain plutopress.news

### 4a. Tell GitHub the domain

1. Repository **Settings → Pages → Custom domain**.
2. Type `plutopress.news` and click **Save**.
   (The `CNAME` file in this package already contains the domain; saving here
   confirms it.)

### 4b. Add DNS records at Porkbun

1. Log in at <https://porkbun.com> → **Domain Management**.
2. Find **plutopress.news** → click **DNS** (the DNS Records / edit icon).
3. **Delete** any existing parking records that conflict: an `A` record or
   `CNAME` record for the root/`www` pointing at Porkbun parking.
   Keep any records you deliberately created (for example email/MX records).
4. Add these records exactly. In Porkbun, leave **Host** blank for the root
   domain records (some screens show it as `@`).

   **Root domain — four A records:**

   | Type | Host | Answer / Value | TTL |
   |---|---|---|---|
   | A | *(blank)* | `185.199.108.153` | 600 |
   | A | *(blank)* | `185.199.109.153` | 600 |
   | A | *(blank)* | `185.199.110.153` | 600 |
   | A | *(blank)* | `185.199.111.153` | 600 |

   **Root domain — four AAAA records (IPv6, recommended):**

   | Type | Host | Answer / Value | TTL |
   |---|---|---|---|
   | AAAA | *(blank)* | `2606:50c0:8000::153` | 600 |
   | AAAA | *(blank)* | `2606:50c0:8001::153` | 600 |
   | AAAA | *(blank)* | `2606:50c0:8002::153` | 600 |
   | AAAA | *(blank)* | `2606:50c0:8003::153` | 600 |

   **www subdomain — one CNAME record:**

   | Type | Host | Answer / Value | TTL |
   |---|---|---|---|
   | CNAME | `www` | `YOUR-USERNAME.github.io` | 600 |

   Replace `YOUR-USERNAME` with your real GitHub username
   (for example `shakib.github.io`). Do **not** add the repository name.

   These values are from GitHub's official documentation:
   <https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site>

5. Save the records. DNS changes can take from a few minutes up to 24 hours.

### 4c. Turn on HTTPS

1. Back in GitHub: **Settings → Pages**.
2. Wait until GitHub shows the domain check has passed and the HTTPS
   certificate is ready (this can take a while after DNS changes).
3. Tick **Enforce HTTPS**.

Then visit <https://plutopress.news> — that's your live portal.
`www.plutopress.news` will redirect to it.

> Tip (optional but recommended): in your GitHub account
> **Settings → Pages**, you can **verify your domain** to protect it from
> being claimed by someone else. GitHub shows you a TXT record to add at
> Porkbun; follow the values it gives you exactly.

## How the hourly updates work

- The workflow in `.github/workflows/update.yml` runs **every hour**
  (on the hour, UTC), on every push to `main`, and whenever you trigger it
  manually.
- Each run executes `build.py`, which fetches the latest RSS headlines and
  the Valletta weather forecast, rebuilds `index.html`, and publishes it to
  GitHub Pages.
- If a feed is temporarily down, that section falls back to links to the
  publisher's homepage, so the page is never empty.
- GitHub sometimes delays scheduled runs by a few minutes. That is normal.
- Note: GitHub pauses scheduled workflows in public repositories after
  60 days with no repository activity. If updates ever stop, open the
  **Actions** tab and re-enable the workflow, or make any small commit.

### Update right now (manual trigger)

Repository → **Actions** → **Update and deploy Plutopress** →
**Run workflow** → **Run workflow**. Fresh headlines appear a minute or two
later.

## Changing things later

- **Add/remove news sources or categories:** edit the `FEEDS` list at the top
  of `build.py`, commit, and the site rebuilds automatically.
- **Design:** colours and layout live in the `render()` function in
  `build.py`.
- **Test on your own computer:** install Python 3, then run
  `python3 build.py` inside this folder and open the generated
  `index.html` in your browser.

## Troubleshooting

| Problem | Fix |
|---|---|
| Site shows 404 at `username.github.io/plutopress/` | Check **Settings → Pages → Source** is **GitHub Actions**, and the workflow finished with a green tick in the **Actions** tab. |
| Workflow didn't run after upload | Make sure `.github/workflows/update.yml` really exists in the repo (see the hidden-folder note in Step 2), and workflows are enabled in the **Actions** tab. |
| Domain shows Porkbun parking page | The old parking DNS records are still there, or DNS hasn't propagated yet. Recheck Step 4b and wait. |
| "Domain does not resolve to GitHub Pages" | Recheck every A/AAAA/CNAME value character by character. The `www` CNAME must be `YOUR-USERNAME.github.io` with no repository name and no `https://`. |
| HTTPS checkbox is greyed out | The certificate is still being issued. Wait for DNS to settle (up to 24 hours), then try again. Extra conflicting A/AAAA/CNAME records can block it — remove any you didn't intend. |
| Headlines look old | Check the **Actions** tab for the last successful run; trigger **Run workflow** manually. Scheduled runs can be delayed, and pause after 60 days of repo inactivity. |
| A category shows only publisher links | That feed was unreachable during the last build. It usually recovers on the next hourly run. |

## Good practice

- Headlines, summaries and source names are shown with credit, and every
  story links to the original publisher. Don't remove the source credits or
  copy full articles into the site.
- Keep **auto-renew ON** for plutopress.news at Porkbun so you never lose
  the domain, and verify your registrant email if Porkbun asks.
