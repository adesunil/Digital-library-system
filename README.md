# Digital Public Library and Book Exchange System

A full-stack web platform built with **Python Flask**, **SQLAlchemy**, **Bootstrap 5**, **Chart.js**, and custom CSS/JavaScript animations that enables communities and schools to manage book donations, borrowing, returns, and peer-to-peer book exchanges.

---

## Key Features

- **Modern Educational UI & Animations**: Emerald green, warm cream, white, and subtle gold palette; opening-book preloader, top page-loading progress bar, scroll-reveal animations, 3D tilt book cards, floating hero books, animated stat counters, skeleton loaders, and toast notifications.
- **Multilingual Support**: Instant switching between **English**, **ಕನ್ನಡ (Kannada)**, and **हिन्दी (Hindi)**.
- **Authentication & Role-Based Access**: Registration, Login, Logout, Forgot/Reset Password, Profile management, and roles (`admin`, `librarian`, `member`).
- **Book Management**: Full CRUD for authorized staff, cover image uploads with magic-byte validation, and multi-criteria search & filtering (title, author, ISBN, category, language, availability).
- **Book Donation System**: Community members submit book donations with cover uploads; librarians/admins approve or reject donations, automatically publishing approved books to the catalog.
- **Borrowing & Return System**: Request borrowing, librarian approval with automatic 14-day due date, overdue detection, return requests, and automatic availability updates on return approval.
- **Peer-to-Peer Book Exchange**: List personal books for exchange, send swap requests, accept/reject/complete exchanges, and receive in-app notifications.
- **Dashboards & Analytics**: Member dashboard and Admin/Librarian management dashboard with **Chart.js** analytics.

---

## Project Structure

```
Digital_public_library_and_exchange_system/
├── app.py                  # Flask application factory & entry point
├── config.py               # Configuration (SQLite default, MySQL option)
├── extensions.py           # SQLAlchemy, LoginManager, CSRFProtect
├── models.py               # Relational database models (8 tables)
├── translations.py         # English, Kannada, and Hindi dictionaries
├── seed.py                 # Initial database seed & SVG cover generator
├── utils.py                # Role decorators, upload validation, notifications
├── requirements.txt        # Python dependencies
├── routes/                 # Modular Blueprints (main, auth, books, donations, borrowing, exchange, dashboard)
├── static/
│   ├── css/style.css       # Custom theme & animations
│   ├── js/main.js          # Interactive UI, 3D tilt, counters, preloader
│   ├── images/covers/      # Generated SVG covers for sample books
│   └── uploads/covers/     # Uploaded book cover images
└── templates/              # Jinja2 HTML templates
```

---

## Setup & Installation

1. **Create and activate a virtual environment**:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run locally (SQLite default)**:
   ```bash
   python app.py
   ```
   Then open **http://127.0.0.1:5000** in your browser. The database (`instance/library.db`) and sample data are created automatically on first run.

4. **Optional: Use MySQL instead of SQLite**:
   Set the `DATABASE_URL` environment variable before running `python app.py`:
   ```bash
   # Windows PowerShell:
   $env:DATABASE_URL="mysql+pymysql://username:password@localhost/library_db"
   python app.py
   ```

---

## Demo Accounts

| Role | Email | Password |
| :--- | :--- | :--- |
| **Administrator** | `admin@library.org` | `Admin@123` |
| **Librarian** | `librarian@library.org` | `Librarian@123` |
| **Community Member** | `ananya@library.org` | `Member@123` |
| **Community Member 2** | `rohan@library.org` | `Member@123` |
