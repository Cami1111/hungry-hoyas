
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

HungryHoyas retrieves live menu and nutrition information from Hoya Hospitality, including:

- Meal periods and dining stations
- Food names and serving sizes
- Calories, protein, carbohydrates, and fat
- Dietary labels and allergens

The application uses Eastern Time to identify the current dining period and checks published meal hours when available.

To improve performance, the application prioritizes nutrition information for the current meal rather than retrieving nutrition for the entire day at once. Menu information is cached locally by date, with nutrition results saved progressively.

The application also handles unavailable menus, closed dining hours, and the limited Pre-lunch service period.

### 3. Personalized meal recommendations

HungryHoyas filters the current dining menu using the student's saved nutrition goals, dietary preferences, and allergens.

The recommendation algorithm builds and ranks up to three food combinations based on remaining daily calorie and macronutrient targets.

Recommendation rules vary by meal period:

- **Breakfast:** One protein, at least one fruit, and no more than one classified carbohydrate item.
- **Pre-lunch:** One protein and one compatible side, with fruit included when available and eligible. These are lighter meal picks rather than complete balanced plates.
- **Lunch and Dinner:** One protein, at least one vegetable, and no more than one classified carbohydrate item.

The Today Dashboard presents recommendations in an interactive three-card carousel.

Each recommendation displays food names, dining stations, serving sizes, nutrition totals, and a status indicator. All recommendations respect the student's saved dietary restrictions.

When no qualifying recommendations are available, the application displays an appropriate message rather than suggesting unsuitable foods.

### 4. Food swaps and sweet treats

Students can swap individual recommended foods for eligible alternatives from the current menu.

Food swaps use POST requests and preserve the replacement after refreshing the page. Swaps must remain within the same classified food group and respect the application's eligibility restrictions.

Students can also select "Add a sweet treat" to include a dessert from the Sweets station when an eligible option is available.

The application updates the recommended plate's nutrition totals after a successful swap.

### 5. Meal logging and daily progress

Students can select "I'm eating this" to log their chosen recommendation.

Meal logs are saved in SQLite and include individual food items, serving information, and nutrition totals.

The application supports:

- One confirmed plate per meal period to prevent accidental duplicate logging.
- An "Undo log" button to remove an incorrectly selected meal.
- The ability to choose and log a different plate after undoing a selection.
- Automatic recalculation of daily calorie and macronutrient progress.
- Updated nutrition targets for the next remaining meal.
- Separate Pre-lunch and Lunch logging.
- Saved meal history that persists after logout and login.

Daily session information resets at the calendar-day boundary while previously saved meals remain stored in SQLite.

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
