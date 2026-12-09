
# HungryHoyas

![HungryHoyas Logo](web_app/static/img/hungryhoyas-logo.png)

**Eat smarter in the dining hall.**

HungryHoyas is a Flask web application built by Georgetown University students to help students find balanced meals at The Table at Leo's dining hall.

The app reads menu and nutrition information from Hoya Hospitality and recommends plates based on a student's calorie goals, macronutrient targets, dietary preferences, and allergens.

This project was developed for Professor Rossetti's Introduction to Python course at Georgetown University.

## Features

### 1. Student profiles

Students can create a profile using a username and set their daily nutrition goals in two ways:

- Calculate estimated goals using age, sex, height, weight, activity level, and weight goal.
- Enter their own calorie, protein, carbohydrate, and fat targets.

Students can also select dietary preferences, indicate allergens to avoid, and edit their saved profiles.

Profiles are stored in a local SQLite database.

### 2. Daily dining menu

HungryHoyas retrieves menu information from Hoya Hospitality, including:

- Meal periods and dining stations
- Food names and serving sizes
- Calories, protein, carbohydrates, and fat
- Dietary labels and allergens

The application uses Eastern Time to determine the relevant meal and checks published dining hours when available.

Menu information is cached locally by date. The application also handles closed dining hours and unavailable menus.

### 3. Personalized meal recommendations

The recommendation algorithm filters the available menu based on the student's selected meal, dietary preferences, and allergens.

It builds and ranks balanced plates using the student's remaining daily nutrition goals.

The Today Dashboard displays up to three recommended plates in an interactive carousel.

Each plate includes food names, dining stations, serving sizes, nutrition totals, and a status badge indicating how closely it matches the target.

### 4. Food swaps and sweet treats

Students can swap a recommended food item for an alternative in the same food group when an appropriate replacement is available.

They can also enable "Add a sweet treat" to include a dessert in their meal recommendations.

Recommendations and nutrition totals update to reflect changes.

### 5. Meal logging and daily progress

Students can select "I'm eating this" to log a recommended plate.

Meal logs are saved in SQLite and contribute to the daily nutrition progress display.

The dashboard tracks calories, protein, carbohydrates, and fat consumed against daily goals.

Saved meal logs remain available after signing out and signing back in. Daily session information resets when the date changes.

## Technology Stack

- Python 3.11
- Flask and Jinja2
- HTML, CSS, Bootstrap 5, and JavaScript
- pandas
- requests and BeautifulSoup
- SQLite
- python-dotenv
- pytest
- GitHub Actions

## Installation

The following commands should be run from the root of the `hungry-hoyas` repository.

### 1. Clone the repository

```bash
git clone https://github.com/Cami1111/hungry-hoyas.git
cd hungry-hoyas
```

Use the appropriate project branch when reviewing changes that have not yet been merged into `main`.

### 2. Create and activate a Python environment

Using Conda:

```bash
conda create -n hungry-hoyas-env python=3.11 -y
conda activate hungry-hoyas-env
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure the Flask secret key

Copy the example environment file:

```bash
cp .env.example .env
```

Generate a random secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `.env` and replace the example value with the generated key:

```text
SECRET_KEY=your-generated-secret-key
```

Do not use the example value in a real session. Do not commit `.env` to GitHub.

### 5. Initialize the database

```bash
python -c "from app.db import init_db; init_db()"
```

This creates the local SQLite database if it does not already exist.

### 6. Run the web application

```bash
python -m flask --app web_app run --port 5051
```

Open:

http://127.0.0.1:5051/

Port 5051 is used for the current local development setup. Another available port can be used.

## Using HungryHoyas

1. Open the Homepage and select **Get Started**.
2. Enter a username and configure nutrition goals.
3. Choose dietary preferences and allergens to avoid.
4. Save the profile to open the Today Dashboard.
5. Review meal recommendations, swap items if needed, and optionally add a sweet treat.
6. Select **I'm eating this** to log a plate during an available meal.
7. Review daily nutrition progress and return to **My profile** to update settings.

Returning students can enter their existing username on the Homepage.

## Running Tests

Activate the Python environment and run:

```bash
python -m pytest -q
```

Automated tests run locally and in GitHub Actions on the `yanelvis/app` development branch. Check the latest workflow run for the current test count.

Tests cover menu parsing and caching, macro calculations, meal-time logic, profile creation and editing, dietary filtering, recommendation generation, food swaps, meal logging, closed dining hours, menu outages, and daily session resets.

GitHub Actions runs the automated test suite when code is pushed or a pull request is opened.

Automated tests use saved fixtures and mocked services where appropriate. Passing tests do not independently guarantee that Hoya Hospitality is accessible at a particular moment.

## Project Structure

```text
hungry-hoyas/
├── app/
│   ├── db.py
│   ├── hoyaeats.py
│   ├── macros.py
│   ├── meal_times.py
│   └── recommender.py
├── web_app/
│   ├── routes/
│   │   ├── home_routes.py
│   │   ├── profile_routes.py
│   │   └── today_routes.py
│   ├── templates/
│   │   ├── bootstrap_layout.html
│   │   ├── home.html
│   │   ├── profile.html
│   │   ├── today.html
│   │   └── mission.html
│   ├── static/
│   │   └── img/
│   ├── menu_schedule.py
│   └── __init__.py
├── data/
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```

## Limitations and Future Improvements

**Authentication:** HungryHoyas currently uses username-only sign-in for a controlled class demonstration. It does not provide secure user authentication. Students should use demonstration information rather than real personal data. A public version would require secure authentication and appropriate data protection.

**Menu availability:** The application depends on an external Hoya Hospitality website. Menu access may fail, be blocked, or contain missing nutrition information.

**Caching:** Menu data is saved locally by date to reduce repeated requests. The cache may not immediately reflect changes made by the dining hall during the day.

**Recommendations:** Food groups are classified using nutrition-based and food-name heuristics. Meal recommendations are estimates, not medical or dietitian-approved guidance.

**Allergen information:** Dietary restrictions are filtered using published labels. These labels cannot guarantee the absence of allergens or cross-contact. Students with allergies should verify food safety directly with dining staff.

**Dining hours:** Posted meal hours are used when available, with fallback handling when they cannot be verified. Special dining schedules may require additional validation.

**Potential future improvements:** Secure Georgetown sign-in, expanded nutrition personalization, more flexible meal planning, improved handling of menu updates, and mobile usability refinements.

## Credits

**HungryHoyas application**

- Camille Espinos — dining menu data, nutrition calculations, database, and supporting infrastructure
- Yanelvis Gomez — recommendation system, Flask application, user interface, and application integration

The project builds on an earlier HungryHoyas prototype developed at the WeCode x MLH hackathon by Camille Espinos and Jesse Najera.

**Menu and nutrition data:** [Hoya Hospitality](https://www.hoyaeats.com/locations/fresh-food-company/)

**User interface:** Based on the team's approved HungryHoyas UI Drafts.

**Disclaimer:** HungryHoyas is an independent Georgetown student project and is not affiliated with Georgetown Dining.



## Application Screenshots

### Homepage — Signed In

![HungryHoyas Homepage](docs/screenshots/hungryhoyas-home-signed-in.png)

### Today Dashboard — After Dining Hours

![HungryHoyas Today Dashboard](docs/screenshots/hungryhoyas-today-closed.png)
