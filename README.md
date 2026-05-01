# APTS Backend — Python/Django REST API

Python/Django REST API backend converted from PHP (LifeCykul platform).

---

## Tech Stack

- **Python 3.14** + **Django 5.2**
- **Django REST Framework**
- **drf-spectacular** (Swagger / OpenAPI docs)
- **MySQL** database
- **JWT Authentication** (SimpleJWT)

---

## Project Structure

```
apts-backend/
├── MainApp/              # Django project settings & root URLs
├── accounts/             # Auth, OTP login, activity, profile APIs
├── league/               # League listing, sub-departments, rewards, image feeds
├── activity/             # Like, comment, activity details, token update
├── imagefeeds/           # Image feed upload, votes, liked by
├── tambola/              # Tambola game APIs
├── cricket/              # Box cricket player APIs
├── stairclimbing/        # Stair climbing challenge APIs
├── videofeed/            # Jury questions and result submit
├── dashboard/            # Admin dashboard overview
├── college/              # College management
├── department/           # Department management
├── student/              # Student management
├── event/                # Event management
├── university/           # University management
├── staff/                # Staff management
├── setting/              # App settings
├── configure/            # Configuration APIs
├── appsettings/          # App settings APIs
└── quiz/                 # Quiz APIs
```

---

## Setup

### 1. Clone the repository
```bash
git clone https://github.com/dhananjays-lgtm/python-upgrade.git
cd python-upgrade
```

### 2. Create virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux/Mac
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Create a `.env` file in the root:
```env
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=your_database_host
DB_PORT=3306
MAIL_USER=your_email@example.com
MAIL_PASS=your_email_password
BASE_URL=http://localhost:8000
```

### 5. Run migrations
```bash
python manage.py migrate
```

### 6. Start the server
```bash
python manage.py runserver
```

---

## API Documentation (Swagger)

Once the server is running, open:

| URL | Description |
|-----|-------------|
| `http://127.0.0.1:8000/api/docs/` | Swagger UI (interactive) |
| `http://127.0.0.1:8000/api/redoc/` | ReDoc (read-only) |
| `http://127.0.0.1:8000/api/schema/` | Raw OpenAPI JSON schema |

---

## API Endpoints Summary

### Auth (`/api/accounts/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/adminlogin/` | Admin login (JWT) |
| POST | `/adminlogout/` | Admin logout |
| POST | `/one50login/` | Mobile OTP login/register |
| POST | `/validateotp/` | Verify OTP |
| POST | `/timelineactivities/` | Activity timeline feed |
| POST | `/saveactivity/` | Save activity (V2) |
| POST | `/updateprofile/` | Update user profile |
| POST | `/deleteactivity/` | Delete activity |
| POST | `/updateactivitymode/` | Update activity mode |
| POST | `/updateprivacy/` | Update privacy settings |
| POST | `/stepprofile/` | Step profile update |
| POST | `/totalactivities/` | My total activities & rankings |

### League (`/api/league/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/listing/` | League listing screen |
| POST | `/listing/carelon/` | Carelon league listing |
| POST | `/listing/ontropi/` | Ontropi league listing |
| POST | `/listing/campuslife/` | Campuslife league listing |
| POST | `/subdepartments/` | Sub departments |
| POST | `/post/` | Upload images/videos post |
| POST | `/scan/` | Scan activity QR code |
| POST | `/follow/requesttile/` | Follow request tile |
| POST | `/follow/searchpeople/` | Search people V2 |
| POST | `/follow/requests/` | Fetch follow requests |
| POST | `/socialmedia/content/` | Social media content |
| POST | `/rewards/` | Fetch reward data |
| POST | `/details/` | Fetch league details |
| POST | `/trophies/` | My trophies |
| POST | `/imagefeeds/` | Image feeds |
| POST | `/search/` | Search posts |

### Activity (`/api/activity/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/like/` | Like / unlike / comment / report |
| POST | `/comments/` | Fetch comments |
| POST | `/likednames/` | Fetch liked names |
| POST | `/details/` | Activity details (map + analytics) |
| POST | `/updatetoken/` | Update device push token |
| POST | `/updatemultiimage/` | Update activity with images |
| POST | `/myridesupdate/` | Update ride data |
| POST | `/searchdynamic/` | Search activity dynamic |

### Tambola (`/api/tambola/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/ticket/` | Get tambola ticket |
| POST | `/strikes/` | Capture strike |
| POST | `/claim/` | Claim win |
| POST | `/exit/` | Exit game |
| POST | `/winners/` | Tambola winners |
| POST | `/numbergrid/` | Number grid |

### Cricket (`/api/cricket/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/players/` | Fetch cricket players |

### Image Feeds (`/api/imagefeeds/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/byuser/` | Image feeds by user |
| POST | `/likedby/` | Image feed liked by |
| POST | `/byrider/` | Image feeds by rider |
| POST | `/votes/` | Image feed votes |
| POST | `/upload/` | Upload image |

### Stair Climbing (`/api/stairclimbing/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/login/` | Stair climbing login |
| POST | `/challenge/` | Create/update challenge |
| POST | `/updatefloor/` | Update floor and QR |

### Video Feed (`/api/videofeed/`)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/juryquestions/` | Jury questions |
| POST | `/jurysubmit/` | Submit jury result |

---

## Authentication

Most mobile app APIs use `AllowAny` (no auth required — mirrors PHP behavior).

Admin panel APIs require JWT Bearer token:
```
Authorization: Bearer <access_token>
```

Get token via `POST /api/accounts/adminlogin/`

---

## Notes

- The `app/` folder contains legacy PHP reference code and is excluded from git
- All APIs mirror the original PHP endpoints exactly (same parameters, same response format)
- Master OTPs for testing: `888602`, `777502`, `368368`
