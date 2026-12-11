# SELEKO — Sustainable Dessert Selection

Collabs : Nazim Moussaoui / Alexandra Durr

SELEKO is a Streamlit web application designed to help restaurants build a dessert menu with a lower environmental impact while considering nutritional quality.

The application analyzes dessert products from Open Food Facts and produces recommendations, comparisons and menu improvement suggestions.

## Live demo

[Open SELEKO online](https://projetadnm-zzdgqvz2zgwq5wtiyb2dtl.streamlit.app/)

## Features

- Account creation and login.
- Visitor mode for users who want to explore the application without registering.
- Personalized dessert recommendations.
- Current menu selection with products grouped by dessert type.
- Search and filtering by product, brand and dessert category.
- Comparison of several desserts at the same time.
- Menu improvement suggestions based on higher SELEKO scores.
- Customer-ready recommendation summary with download option.
- Interactive controls for maximum accepted Nutri-Score, environmental score weighting and the number of desserts to recommend.

## SELEKO score

The SELEKO score is calculated on a scale from 0 to 100:

```text
SELEKO score = environmental weight × environmental score
             + nutritional weight × nutritional score
```

The default environmental weighting is 60%.

| Nutri-Score | Points |
|---|---:|
| A | 100 |
| B | 75 |
| C | 50 |
| D | 25 |
| E | 0 |

The best possible result is **100/100**.

## Data preparation

The application cleans the data before analysis:

- Removes emojis and invisible control characters from text fields.
- Normalizes Unicode characters and extra spaces.
- Converts numeric fields into usable numeric values.
- Detects invalid negative values in non-negative measures.
- Removes products without a valid code or product name.
- Removes duplicate product codes.
- Classifies products into dessert categories using `categories_tags`.
- Fills missing environmental scores using the average score of products with the same environmental grade.
- Keeps track of imputed environmental scores with `environmental_score_imputed`.

The application currently loads approximately 9,099 eligible dessert products from the source dataset.

## Main technologies

- Python
- Streamlit
- Pandas
- Plotly
- Jinja2

## Installation

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/Nazim-psb/Projet_ADNM.git
cd Projet_ADNM
python -m venv .venv
```

Activate the environment:

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
```

### macOS/Linux

```bash
source .venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

## Run locally

```bash
streamlit run app.py
```

The application will be available at `http://localhost:8501`.

## Deploy online

The application can be deployed with Streamlit Community Cloud:

1. Connect your GitHub account to Streamlit Community Cloud.
2. Select the `Nazim-psb/Projet_ADNM` repository.
3. Select the `main` branch.
4. Set `app.py` as the main file.
5. Click **Deploy**.

The application reads its dependencies from `requirements.txt` and its visual theme from `.streamlit/config.toml`.

## Repository structure

```text
Projet_ADNM/
├── app.py                              # Streamlit application
├── requirements.txt                    # Python dependencies
├── desserts_candidats_france.csv       # Dataset used by the application
├── desserts_nettoye.csv                # Cleaned dataset version
├── desserts.csv                        # Original dataset version
├── Exploration_desserts.ipynb          # Data exploration
├── Nettoyage_desserts.ipynb            # Data cleaning
├── Chargement_desserts_candidats_france.ipynb
├── .streamlit/config.toml              # Streamlit theme
├── logo.png                            # SELEKO logo
└── README.md                           # Project documentation
```

## Authentication note

The current authentication system is designed as a prototype. User accounts are stored locally in `comptes_seleko.json`, which is intentionally excluded from Git. For a production deployment with persistent multi-user accounts, a database such as PostgreSQL or Supabase should be connected.

## Data source and license

The project uses data from [Open Food Facts](https://world.openfoodfacts.org/), available under the Open Database License (ODbL).

## Project context

SELEKO was developed as part of the Projet Data ADNM to demonstrate how data cleaning, business rules and interactive visual analytics can support more sustainable restaurant menu decisions.
