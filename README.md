# AIM-01 Tool Wear Analytics

**Statistical Analysis of Tool Wear, Torque, and Rotational Speed in a Synthetic Predictive Maintenance Dataset**

- **Topic ID:** AIM-01, Tool Wear Degradation (Pillar 6: AI and Predictive Maintenance)
- **Course:** Computer Programming 1, Final Project (Engineering Data Analytics Web Application)
- **Instructor:** Engr. Gilfred Allen M. Madrigal
- **Author:** Shanjay V. Duario, TUPM-26-1116, BSECE-1C, Technological University of the Philippines Manila
- **Repository:** https://github.com/shanjay24-dev/EDS_TUPM-26-1116_DUARIO

A Flask web application that lets a registered user sign in, open a protected research dashboard, run a Python analysis pipeline, and view statistics, three static graphs and two playable data animations for the AIM-01 research topic.

## Dataset

| Item | Detail |
|---|---|
| Name | AI4I 2020 Predictive Maintenance Dataset |
| URL | https://archive.ics.uci.edu/dataset/601 |
| DOI | https://doi.org/10.24432/C5HS5C |
| Provider | UCI Machine Learning Repository (also on Kaggle) |
| License | Creative Commons Attribution 4.0 (CC BY 4.0) |
| Size | 10,000 rows, 14 columns |
| Nature | **Synthetic.** Documented simulated milling-machine data, not measurements from a real machine |

**Variables used**

| Variable | Unit | Role |
|---|---|---|
| Tool wear [min] | minutes | Main variable |
| Torque [Nm] | newton-metres | Main variable |
| Rotational speed [rpm] | revolutions per minute | Main variable |
| Type | L, M or H | Used for the unique filter |
| Machine failure | 0 or 1 | Comparison groups |

**Unique filter:** Product Type = L (6,000 of the 10,000 rows).

**Comparison groups:** Machine failure = 0 (no failure) versus Machine failure = 1 (failure).

**Citation:** S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications," 2020 Third International Conference on Artificial Intelligence for Industries (AI4I), pp. 69-74, doi 10.1109/AI4I49448.2020.00023.

## Components retained from Laboratory Activity 10

- `app.py` as the Flask entry point, `models.py` (the `User` model) and `forms.py` (validated forms)
- Flask-SQLAlchemy with SQLite for persistent user accounts
- Flask-Login session handling and protected routes
- Flask-WTF validation and CSRF protection
- Werkzeug password hashing
- The shared `base.html` layout with navigation

## New features in the final project

- Animated Sign In, Sign Up and Sign Out pages with a tool-wear themed design
- Registration with email, password and password-confirmation validation, duplicate-account prevention and readable messages
- POST-only logout with a CSRF token that ends the session before the confirmation page
- A protected research dashboard and data view
- A modular 8-stage pipeline in `analysis/` (load, standardize, filter, clean, analyze, visualize, present, export)
- A **Run analysis** button that regenerates every result
- Statistics computed with NumPy: count, mean, median, standard deviation, variance, skewness, range, IQR, IQR-rule outliers, Pearson correlation and a group comparison
- Three static graphs and two playable Plotly animations, served only to signed-in users
- Readable error messages for missing files, missing columns, conversion problems and empty subsets
- The secret key is read from a `.env` file and is not stored in the source code

## Project structure

```
EDS_TUPM-26-1116_DUARIO/
├── app.py              Flask entry point and routes
├── models.py           User model
├── forms.py            Register and login forms
├── analysis/           pipeline.py, interpret.py
├── templates/          Layout, authentication pages, dashboard, data and methodology views
├── static/             Public CSS and images
├── data/               Original dataset and cleaned dataset
├── outputs/
│   ├── static/         Three static graphs (PNG)
│   ├── animations/     Two animations (HTML)
│   └── tables/         statistics.json, cleaning_summary.json, run_info.json
├── requirements.txt
├── .env.example
├── README.md
└── .gitignore
```

## Setup (Windows PowerShell)

Requires Python 3.10 or newer.

1. **Open the project folder** in a terminal.

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
   If PowerShell blocks the activation script, run this once and try again:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```

3. **Install the dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure the secret key.** The key is kept outside the source code. Copy the example file and put a random key in it:
   ```powershell
   copy .env.example .env
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   Open `.env` and replace the placeholder so the line reads `SECRET_KEY=` followed by the generated string, with no spaces or quotes. Do not commit or share `.env`.

5. **Check the dataset.** The original file must be at `data/ai4i2020.csv`. If it is missing, download it from the UCI page above (CC BY 4.0), extract the CSV and save it under that exact name. Do not edit the original file.

6. **Initialize the database.** No separate step is needed. The first launch creates an empty SQLite database at `instance/app.db`. The repository does not include any real account records.

## Run the application

```powershell
python app.py
```

Open http://127.0.0.1:5000 in a browser.

## Use the application

1. **Create an account.** Select **Sign up**, enter an email, a password of at least 8 characters and the same password again, then submit. Invalid emails, short passwords, mismatched passwords and duplicate emails show a readable message.
2. **Sign in.** Select **Sign in** and enter the same credentials. A wrong password shows "Invalid email or password." A successful sign-in opens the research dashboard.
3. **Regenerate the analysis.** On the dashboard, select **Run analysis**. This runs the whole pipeline on `data/ai4i2020.csv` with the approved filter and rewrites every file in `outputs/` and `data/ai4i2020_cleaned.csv`. The dashboard then shows the new results and the processing time.
4. **Play the animations.** Scroll to **Data animations**. Use **Play** and **Pause** under each animation, or drag the slider to jump between frames.
   - *Cumulative reveal: torque vs tool wear.* Each frame adds observations in the dataset's row order. The frame variable is the number of observations. Rows are not timestamps, so this is a cumulative reveal and not a time series.
   - *Torque distribution across tool-wear ranges.* Each frame is one tool-wear range in minutes, with a fixed y-axis.
5. **Explore the data.** The **Data** page shows the approved filter, the cleaning summary, the comparison groups and a cleaned-data preview. The **Methodology** page explains the dataset, processing steps, calculation conventions and limitations.
6. **Sign out.** Select **Sign out**. The session ends and an animated confirmation page appears with a link back to Sign in. After that, opening `/dashboard` or any file under `/outputs/` sends you to the Sign in page again.

You can also run the pipeline without the web app:

```powershell
python analysis/pipeline.py
```

## Calculation conventions

- Variance and standard deviation are **sample** statistics (NumPy `ddof=1`). Variance is in squared units.
- Skewness is the Fisher-Pearson coefficient computed from population moments.
- Outliers follow the 1.5 x IQR rule and are flagged and counted, not deleted.
- Correlation is Pearson and is not calculated for a constant variable.
- Cleaning removes rows with missing required values and exact duplicates, and excludes physically invalid values (negative tool wear, zero or negative torque or speed). Every count is shown on the dashboard.

## Known limitations

- The dataset is **synthetic**. Findings describe this simulated sample, not a real factory.
- The dataset documentation states that some failure labels are built from tool wear and torque, so differences between the failure and no-failure groups are partly by design.
- Rows are not timestamps. The animations are cumulative or grouped, not chronological.
- Correlations and group differences show association, not cause.
- A statistical outlier is not automatically a fault or a sensor error.
- Failures are rare (235 of 6,000 observations after filtering), so the failure group is small compared with the no-failure group.
- The application is designed for local use. It is not hardened for public deployment.

## Acknowledgements

- Authentication, database and form foundation: Laboratory Activity 10 (Flask Authentication, Database Integration, and Protected Routes), TUP Manila.
- Libraries: Flask, Flask-WTF, Flask-SQLAlchemy, Flask-Login, python-dotenv, NumPy, pandas, Matplotlib and Plotly.
- AI assistance: parts of the code and documentation were drafted with Claude (Anthropic) and reviewed and tested by the author.
