# The Pirate Cove — Campus Marketplace

**A cloud-based fashion marketplace for Hampton University students**

Designed & Built by Jaylen Belle, Nicholas Smith, Sidney Cerami, Noah Green, Tykeara Hammond, Nicco Hill, Anthony Jackson and Ethan Williams 
CSC 404 — Fall 26'

---

## Live Deployment

**http://the-vault-env.eba-phqfxm9m.us-east-2.elasticbeanstalk.com**

---

## What is The Pirate Cove?

The Pirate Cove is a web-based campus marketplace exclusively for Hampton University students. It allows student brand owners to create storefronts, publish clothing listings, and manage inventory, while other students can browse, wishlist, and purchase items.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL (AWS RDS) |
| Image Storage | Amazon S3 |
| Cloud Hosting | AWS Elastic Beanstalk |
| DB Adapter | psycopg2 |
| Version Control | GitHub |

---

## Install and Run (v1.0.0-rc1)

You need **Python 3.10+** and **PostgreSQL**. The installer helps with both.

### macOS
1. Unzip the release (or clone the repo).
2. Double-click **`install.command`**. The first time, macOS may block it: right-click it, choose **Open**, then **Open** again.
3. Answer the questions (database on this computer or a server, then an optional admin account).
4. Double-click **`Launch Pirate Cove.command`**. The site opens in your browser. Keep the Terminal window open while you use it; close it to stop.

### Windows
1. Unzip the release (or clone the repo).
2. Double-click **`install.bat`**. If Python isn't installed, it opens python.org; install it with **"Add python.exe to PATH"** ticked, then run `install.bat` again.
3. Answer the questions.
4. Double-click **`Launch Pirate Cove.bat`**.

### What the installer does
- Creates a virtual environment in `venv/` and installs `requirements.txt`
- Writes `.env` with your database settings and a new random `SECRET_KEY` (an existing `.env` is kept unless you choose to replace it)
- On a Mac with Homebrew, offers to install and start PostgreSQL if it isn't running, and creates the database if it doesn't exist
- Creates the tables (`backend/init_db.py`)
- Offers to create an admin account (`backend/create_admin.py`)

Running the installer again is safe.

### Image uploads
With `AWS_S3_BUCKET` empty in `.env`, uploaded images are saved in `static/uploads/` on your computer.
Fill in the `AWS_` values to use Amazon S3 instead.

### Admin accounts
Admins log in at `/auth/admin-login`. Admin accounts live in the `users` table with `role = 'admin'`:

```bash
python backend/create_admin.py                   # create a new admin
python backend/create_admin.py --promote NAME    # make an existing user an admin
python backend/create_admin.py --demote NAME     # make an admin a normal user
```

### Manual setup (developers)

```bash
git clone https://github.com/EGWcode/TheVault_404.git
cd TheVault_404
python3 -m venv venv
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows
pip install -r requirements-dev.txt
cp .env.example .env            # then fill in your values
python backend/init_db.py
python app.py                   # http://127.0.0.1:5000 (set PORT=5001 if AirPlay uses 5000)
```

---

## Running Tests

```bash
python -m pytest backend/tests
```

Tests that touch the database use the database in your `.env`. Some tests need sample users, storefronts and listings; on a local database, run `python seed_demo_data.py` once first, or those tests are skipped.

---

## Building a Release

```bash
scripts/build_release.sh v1.0.0-rc1
```

This makes `dist/PirateCove-v1.0.0-rc1.zip` from the tagged commit, so only committed files go in.

## Deploying to AWS Elastic Beanstalk

```bash
git fetch origin
scripts/build_eb_bundle.sh origin/main
```

Upload the `dist/eb-<commit>.zip` it makes in Elastic Beanstalk > **Upload and deploy**.

Don't upload GitHub's "Download ZIP" file or the release zip. Both put the project inside a folder, Elastic Beanstalk can't find the `Procfile`, and the whole site returns 502.

Secrets (`DB_HOST`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`, `STRIPE_SECRET_KEY`, `SMTP_*`) are set in Elastic Beanstalk > Configuration > Environment properties, never in the repo.

---

## Team

| Name | Role |
|---|---|
| Ethan Williams | Project Manager, Admin backend & frontend |
| Nicco Hill | Co-PM, Wishlist & Purchase backend, Create Listing frontend |
| Nicholas Smith | Systems & Security Lead, Auth backend, Login/Signup/Cart frontend |
| Tykeara Hammond | Cloud Deployment Lead, Storefront & Listings backend & frontend, Returns system, AWS deployment |
| Jaylen Belle | Documentation Lead, User & Account Settings backend & frontend |
| Anthony Jackson| Database & App Support, Checkout backend and frontend |
| Sidney Cerami | Quality Assurance & Testing |
| Noah Green | Front End & UI Lead |
---

## Notes

- Restricted to Hampton University email addresses (`@hamptonu.edu` / `@my.hamptonu.edu`)
- Payment is in person by default — checkout records the order and meetup spot, and the buyer pays the seller at the meetup. Stripe card checkout is optional and test mode only (no real money moves, and live keys are refused).
- Deployed on AWS Free Tier
