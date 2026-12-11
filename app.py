"""La carte de Charlie : composer une carte de desserts à faible impact environnemental."""
from html import escape
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import re
import unicodedata

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="SELEKO", page_icon="🌱", layout="wide")

CSV = Path(__file__).parent / "desserts_candidats_france.csv"
# Type de dessert -> mots cherchés dans categories_tags (le premier type trouvé l'emporte)
TYPES = {
    "Tiramisu": "tiramisu",
    "Panna cotta": "panna-cotta",
    "Mousse": "mousse",
    "Glace ou sorbet": "ice-cream|sorbet",
    "Flan ou crème dessert": "flan|cream-dessert|creme-dessert|custard",
    "Riz ou semoule au lait": "rice-pudding|semolina",
    "Tarte ou gâteau": "tarts|cakes",
    "Compote": "compote",
}


def nettoyer_texte(valeur):
    """Nettoie un champ texte sans modifier le sens des informations."""
    if pd.isna(valeur):
        return ""
    texte = unicodedata.normalize("NFKC", str(valeur))
    caracteres = []
    for caractere in texte:
        code = ord(caractere)
        categorie = unicodedata.category(caractere)
        est_emoji = (0x1F000 <= code <= 0x1FAFF) or (0x2600 <= code <= 0x27BF)
        est_controle_invisible = categorie in {"Cc", "Cf"} or code in {0xFE0E, 0xFE0F}
        if not est_emoji and not est_controle_invisible:
            caracteres.append(caractere)
    return re.sub(r"\s+", " ", "".join(caracteres)).strip()


@st.cache_data(show_spinner="Chargement des données…")
def charger(chemin, mtime):
    df = pd.read_csv(chemin, dtype={"code": str}, low_memory=False)
    colonnes_requises = {
        "code", "product_name", "brands", "categories_tags", "environmental_score_grade",
        "environmental_score_score", "nutriscore_grade", "nutriscore_score", "scans_n",
        "energy-kcal_100g", "fat_100g", "sugars_100g", "proteins_100g", "fiber_100g",
        "salt_100g", "nova_group"
    }
    colonnes_manquantes = colonnes_requises.difference(df.columns)
    if colonnes_manquantes:
        raise ValueError(f"Colonnes manquantes dans le fichier de données : {', '.join(sorted(colonnes_manquantes))}")
    colonnes_texte = df.select_dtypes(include=["object", "string"]).columns
    for col in colonnes_texte:
        df[col] = df[col].map(nettoyer_texte)
    df["code"] = df["code"].astype(str).str.strip()
    df = df[(df["code"] != "") & (df["product_name"] != "")].copy()
    tags = df["categories_tags"].str.lower()
    df["type"] = pd.NA
    for nom, motif in TYPES.items():
        df.loc[df["type"].isna() & tags.str.contains(motif), "type"] = nom
    colonnes_numeriques = [
        "environmental_score_score", "nutriscore_score", "scans_n", "nova_group",
        "energy_100g", "energy-kj_100g", "energy-kcal_100g", "fat_100g",
        "saturated-fat_100g", "carbohydrates_100g", "sugars_100g", "fiber_100g",
        "proteins_100g", "salt_100g", "sodium_100g", "added-sugars_100g",
        "trans-fat_100g", "cholesterol_100g", "alcohol_100g", "caffeine_100g",
        "calcium_100g", "iron_100g", "magnesium_100g", "potassium_100g",
        "zinc_100g", "vitamin-a_100g", "vitamin-c_100g", "vitamin-d_100g",
        "vitamin-b12_100g", "additives_n", "ingredients_n", "ingredients_from_palm_oil_n",
        "scans_n", "unique_scans_n", "completeness"
    ]
    for col in colonnes_numeriques:
        if col in df:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", ".", regex=False), errors="coerce")
    colonnes_non_negatives = [col for col in colonnes_numeriques if col != "nutriscore_score" and col in df]
    for col in colonnes_non_negatives:
        df.loc[df[col] < 0, col] = pd.NA
    df["nutriscore_grade"] = df["nutriscore_grade"].str.lower()
    df["environmental_score_grade"] = df["environmental_score_grade"].str.lower()
    # Imputation traçable : un score environnemental manquant est remplacé
    # par la moyenne des scores observés du même grade.
    grades_valides = ["a+", "a", "b", "c", "d", "e", "f"]
    if "environmental_score_score_imputed" in df:
        df["environmental_score_imputed"] = df["environmental_score_score_imputed"].fillna(False).astype(bool)
    else:
        df["environmental_score_imputed"] = False
    moyennes_par_grade = (
        df.loc[df["environmental_score_score"].notna()
               & df["environmental_score_grade"].isin(grades_valides)]
        .groupby("environmental_score_grade")["environmental_score_score"]
        .mean()
    )
    candidats_imputation = (
        df["environmental_score_score"].isna()
        & df["environmental_score_grade"].isin(grades_valides)
    )
    if candidats_imputation.any():
        scores_imputes = df.loc[candidats_imputation, "environmental_score_grade"].map(moyennes_par_grade)
        df.loc[candidats_imputation, "environmental_score_score"] = scores_imputes
        df.loc[candidats_imputation & df["environmental_score_score"].notna(), "environmental_score_imputed"] = True
    return df.dropna(subset=["type", "environmental_score_score"]).drop_duplicates("code")


# Charte graphique
COULEURS = {"a+": "#22C55E", "a": "#22C55E", "b": "#84CC16", "c": "#F59E0B",
            "d": "#F97316", "e": "#DC2626", "f": "#DC2626"}
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
html, body, .stApp, .stApp p, .stApp label, .stApp button, .stApp input {font-family: 'Inter', sans-serif;}
.stApp h1 {font-family: 'Inter', sans-serif; font-size: 32px; color: #37624C;}
.stApp h3 {font-family: 'Inter', sans-serif; font-size: 20px; color: #5A8F6B;}
[data-testid="stCaptionContainer"] {color: #64748B;}
[data-testid="stDataFrame"], [data-testid="stExpander"] {background: #FFFFFF; border-radius: 16px;
    box-shadow: 0 8px 20px rgba(0,0,0,0.05);}
.stDownloadButton button {background: transparent; color: #37624C; border: 1px solid #37624C; border-radius: 12px;}
.stButton > button {border-radius: 999px;}
.menu-group-title {color:#37624C; font-weight:700; margin:12px 0 6px; padding-bottom:4px; border-bottom:1px solid #DDE9E0;}
.login-card {max-width:460px; margin:7vh auto 0; padding:34px; background:#FFFFFF; border:1px solid #E2E8F0;
    border-radius:20px; box-shadow:0 12px 30px rgba(55,98,76,.12); text-align:center;}
.login-card h1 {margin:8px 0 4px; color:#37624C;}
.login-card p {color:#64748B;}
.carte {background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 16px; padding: 16px;
    box-shadow: 0 8px 20px rgba(0,0,0,0.05); min-height: 190px; margin-bottom: 8px;}
.carte small {color: #64748B; font-size: 13px;}
.badge {display: inline-block; padding: 2px 10px; border-radius: 8px; margin-right: 6px;}
</style>""", unsafe_allow_html=True)


def badge(note):
    texte = "#FFFFFF" if note in ("e", "f") else "#1E293B"
    return f"background-color: {COULEURS.get(note, '#FFFFFF')}; color: {texte}; font-weight: 700"


def colorer(table):
    return table.style.map(badge, subset=["environmental_score_grade", "nutriscore_grade"]).format({"score": "{:.0f}"})


COMPTES_FILE = Path(__file__).parent / "comptes_seleko.json"


def charger_comptes():
    try:
        comptes = json.loads(COMPTES_FILE.read_text(encoding="utf-8"))
        return comptes if isinstance(comptes, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def enregistrer_comptes(comptes):
    COMPTES_FILE.write_text(json.dumps(comptes, ensure_ascii=False, indent=2), encoding="utf-8")


def empreinte_mot_de_passe(mot_de_passe, sel=None):
    sel = sel or secrets.token_hex(16)
    empreinte = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel.encode(), 120_000).hex()
    return f"{sel}${empreinte}"


def verifier_mot_de_passe(mot_de_passe, empreinte_stockee):
    try:
        sel, empreinte_attendue = empreinte_stockee.split("$", maxsplit=1)
    except ValueError:
        return False
    empreinte_actuelle = empreinte_mot_de_passe(mot_de_passe, sel).split("$", maxsplit=1)[1]
    return hmac.compare_digest(empreinte_actuelle, empreinte_attendue)


def afficher_connexion():
    """Affiche l'inscription ou la connexion avant l'accès à l'application."""
    if st.session_state.get("authentifie", False) or st.session_state.get("visiteur", False):
        return True
    comptes = charger_comptes()
    st.markdown('<div class="login-card">', unsafe_allow_html=True)
    st.image(str(Path(__file__).parent / "logo.png"), width=220)
    st.markdown("<h1>Bienvenue sur SELEKO</h1><p>Créez votre compte ou connectez-vous pour gérer votre carte.</p>",
                unsafe_allow_html=True)
    inscription, connexion = st.tabs(["Créer un compte", "Se connecter"])
    with inscription:
        with st.form("formulaire_inscription", clear_on_submit=True):
            nouvel_identifiant = st.text_input("Identifiant", placeholder="Ex. monrestaurant")
            nom_restaurant = st.text_input("Nom du restaurant", placeholder="Ex. Le Jardin des Saveurs")
            nouveau_mot_de_passe = st.text_input("Mot de passe", type="password", placeholder="8 caractères minimum")
            confirmation = st.text_input("Confirmer le mot de passe", type="password")
            inscription_validee = st.form_submit_button("Créer mon compte", type="primary", width="stretch")
        if inscription_validee:
            cle = nouvel_identifiant.strip().lower()
            if len(cle) < 3:
                st.error("L'identifiant doit contenir au moins 3 caractères.")
            elif not nom_restaurant.strip():
                st.error("Indiquez le nom de votre restaurant.")
            elif len(nouveau_mot_de_passe) < 8:
                st.error("Le mot de passe doit contenir au moins 8 caractères.")
            elif nouveau_mot_de_passe != confirmation:
                st.error("Les deux mots de passe ne correspondent pas.")
            elif cle in comptes:
                st.error("Cet identifiant existe déjà.")
            else:
                comptes[cle] = {
                    "identifiant": nouvel_identifiant.strip(),
                    "restaurant": nom_restaurant.strip(),
                    "mot_de_passe": empreinte_mot_de_passe(nouveau_mot_de_passe),
                }
                enregistrer_comptes(comptes)
                st.success("Compte créé. Ouvrez l'onglet « Se connecter » pour accéder à l'application.")
    with connexion:
        with st.form("formulaire_connexion", clear_on_submit=False):
            identifiant = st.text_input("Identifiant", placeholder="Votre identifiant")
            mot_de_passe = st.text_input("Mot de passe", type="password", placeholder="Votre mot de passe")
            connexion_validee = st.form_submit_button("Se connecter", type="primary", width="stretch")
        if connexion_validee:
            compte = comptes.get(identifiant.strip().lower())
            if compte and verifier_mot_de_passe(mot_de_passe, compte.get("mot_de_passe", "")):
                st.session_state["authentifie"] = True
                st.session_state["utilisateur"] = compte.get("identifiant", identifiant.strip())
                st.session_state["restaurant"] = compte.get("restaurant", "")
                st.rerun()
            else:
                st.error("Identifiant ou mot de passe incorrect.")
    st.divider()
    st.caption("Vous souhaitez découvrir SELEKO avant de créer un compte ?")
    if st.button("Continuer en mode visiteur", width="stretch"):
        st.session_state["visiteur"] = True
        st.session_state["authentifie"] = False
        st.session_state["utilisateur"] = "Visiteur"
        st.session_state["restaurant"] = ""
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    return False


if not CSV.exists():
    st.error(f"Le fichier de données est introuvable : {CSV.name}")
    st.stop()

if not afficher_connexion():
    st.stop()


try:
    df = charger(str(CSV), CSV.stat().st_mtime).copy()
except (OSError, ValueError, pd.errors.ParserError) as erreur:
    st.error("Impossible de charger les données de desserts.")
    st.exception(erreur)
    st.stop()
PAGES = ["🏠 Accueil", "📍 Recherche", "⚖️ Comparateur", "✨ Améliorer ma carte", "👤 Mon profil"]
st.session_state.setdefault("favoris", [])
st.session_state.setdefault("compares", [])
st.session_state.setdefault("carte", {})
st.session_state.setdefault("menu_reel", [])
st.session_state.setdefault("restaurant", "")


def aller(page):
    st.session_state["page"] = page


def remplacer_dans_menu(ancien, nouveau):
    menu = st.session_state.get("menu_reel", [])
    st.session_state["menu_reel"] = [nouveau if code == ancien else code for code in menu]
    selection = st.session_state.get("menu_reel_widget", [])
    st.session_state["menu_reel_widget"] = [nouveau if code == ancien else code for code in selection]


def retirer_du_menu(code):
    """Retire un produit de la carte et synchronise la multisélection."""
    st.session_state["menu_reel"] = [c for c in st.session_state.get("menu_reel", []) if c != code]
    st.session_state["menu_reel_widget"] = [c for c in st.session_state.get("menu_reel_widget", []) if c != code]


def vider_menu():
    """Vide la carte réelle et la multisélection associée."""
    st.session_state["menu_reel"] = []
    st.session_state["menu_reel_widget"] = []


# Critères communs à tous les onglets
with st.sidebar:
    st.image(str(Path(__file__).parent / "logo.png"), width=220)
    st.header("Vos critères")
    pire = st.select_slider("Nutri-Score maximum accepté", ["a", "b", "c", "d", "e"], value="c",
                            format_func=str.upper)
    poids = st.slider("Poids de l'environnement (%)", 0, 100, 60) / 100
    nombre = st.slider("Desserts à la carte", 2, 6, 4)
    st.caption(f"{len(df):,} produits candidats".replace(",", " "))
    st.caption(f"{int(df['environmental_score_imputed'].sum()):,} score(s) imputé(s) par grade".replace(",", " "))
    st.divider()
    if st.session_state.get("visiteur", False):
        st.caption("Mode visiteur · session temporaire")
        libelle_session = "Créer un compte / se connecter"
    else:
        st.caption(f"Connecté : {st.session_state.get('utilisateur', 'restaurateur')}")
        libelle_session = "Se déconnecter"
    if st.button(libelle_session, width="stretch"):
        st.session_state["authentifie"] = False
        st.session_state["visiteur"] = False
        st.session_state.pop("utilisateur", None)
        st.rerun()

# Score SELEKO sur 100 : 60 % environnement et 40 % Nutri-Score par défaut.
# Le mapping numérique évite de dépendre de l'ordre alphabétique des notes.
points = {"a": 100, "b": 75, "c": 50, "d": 25, "e": 0}
df["nutri"] = df["nutriscore_grade"].map(points)
df["scan_weight"] = pd.to_numeric(df["scans_n"], errors="coerce").fillna(0).clip(lower=0)
df["env"] = df["environmental_score_score"].clip(0, 100)
df["score"] = (poids * df["env"] + (1 - poids) * df["nutri"].fillna(0)).round(1)
df = df.drop_duplicates("code").set_index("code", drop=False)
choix = df[df["nutri"] >= points[pire]].sort_values(["score", "scan_weight"], ascending=False)


def libelle(code):
    p = df.loc[code]
    marque = p["brands"] if pd.notna(p["brands"]) else "marque inconnue"
    return f"{p['product_name']} ({marque}) · {code}"


def pastille(titre, note):
    return f'<span class="badge" style="{badge(note)}">{titre} {escape(note.upper())}</span>'


def fiche(p, titre):
    return (f'<div class="carte"><small>{escape(titre)}</small><h3>{escape(str(p["product_name"]))}</h3>'
            f'{pastille("Environnement", p["environmental_score_grade"])}'
            f'{pastille("Nutri-Score", p["nutriscore_grade"])}'
            f'<h2>{p["score"]:.0f}/100</h2></div>')


page = st.radio("Navigation", PAGES, horizontal=True, key="page", label_visibility="collapsed")

if page == PAGES[0]:
    nom = st.session_state["restaurant"]
    st.subheader(f"La carte proposée pour {nom}" if nom else "La carte proposée")
    b1, b2 = st.columns(2)
    b1.button("Comparer plusieurs produits", type="primary", on_click=aller, args=(PAGES[2],), width="stretch")
    b2.button("Rechercher un produit", on_click=aller, args=(PAGES[1],), width="stretch")
    with st.container(border=True):
        st.markdown("### 🧾 Ma carte actuelle")
        st.caption("Indiquez les desserts réellement proposés dans votre menu pour obtenir des recommandations personnalisées.")
        menu_type = st.selectbox("Type de dessert", ["Tous"] + sorted(df["type"].dropna().unique().tolist()), key="menu_type")
        base_menu = df.copy()
        if menu_type != "Tous":
            base_menu = base_menu[base_menu["type"] == menu_type]
        menu_actuel = [code for code in st.session_state["menu_reel"] if code in df.index]
        options_menu = sorted(set(base_menu["code"].head(1000).tolist()) | set(menu_actuel),
                              key=lambda code: libelle(code).lower())
        multiselect_kwargs = {}
        if "menu_reel_widget" not in st.session_state:
            multiselect_kwargs["default"] = menu_actuel
        selection_menu = st.multiselect("Produits présents dans votre menu (jusqu'à 12)", options_menu,
                                        format_func=libelle, max_selections=12,
                                        key="menu_reel_widget", **multiselect_kwargs)
        st.session_state["menu_reel"] = selection_menu
        if selection_menu:
            titre_menu, action_menu = st.columns([4, 1])
            titre_menu.markdown("**Ma Carte**")
            action_menu.button("Vider", key="vider_menu", on_click=vider_menu, width="stretch")
            produits_par_type = {}
            for code in selection_menu:
                type_produit = str(df.loc[code, "type"]) if pd.notna(df.loc[code, "type"]) else "Autres desserts"
                produits_par_type.setdefault(type_produit, []).append(code)
            for type_produit, produits in sorted(produits_par_type.items()):
                st.markdown(f'<div class="menu-group-title">{escape(type_produit)}</div>', unsafe_allow_html=True)
                bulles = st.columns(min(3, len(produits)))
                for i, code in enumerate(produits):
                    nom = str(df.loc[code, "product_name"])
                    nom = nom if len(nom) <= 28 else f"{nom[:25]}…"
                    bulles[i % len(bulles)].button(
                        f"×  {nom}", key=f"retirer_menu_{code}", help=libelle(code),
                        on_click=retirer_du_menu, args=(code,), width="stretch"
                    )
            st.caption(f"{len(selection_menu)} produit(s) enregistré(s) dans votre carte · cliquez sur une bulle pour retirer un produit.")
        st.button("✨ Analyser et améliorer ma carte", type="primary", disabled=not selection_menu,
                  on_click=aller, args=(PAGES[3],), width="stretch")
    st.subheader("Les meilleurs produits de notre catalogue")
    if choix.empty:
        st.warning("Aucun dessert ne correspond : élargissez le Nutri-Score accepté.")
    else:
        genres = choix.drop_duplicates("type")["type"].head(nombre).tolist()
        retenus = pd.DataFrame([choix[choix["type"] == genre].iloc[0] for genre in genres])
        k1, k2, k3 = st.columns(3)
        k1.metric("Parmi les", f"{len(choix):,}".replace(",", " "), "Desserts comparés")
        k2.metric("Score moyen de la carte", f"{retenus['score'].mean():.0f}/100")
        k3.metric("Environnement A ou A+", f"{retenus['environmental_score_grade'].isin(['a', 'a+']).sum()}/{len(retenus)}")

        colonnes = st.columns(2)
        for i, (genre, (_, produit)) in enumerate(zip(genres, retenus.iterrows())):
            st.session_state["carte"][genre] = produit["code"]
            with colonnes[i % 2]:
                st.markdown(fiche(produit, genre), unsafe_allow_html=True)

        moyennes = df.groupby("type")["env"].mean()
        lignes = []
        for _, p in retenus.iterrows():
            ecart = p["env"] - moyennes[p["type"]]
            sens = "au-dessus" if ecart >= 0 else "en dessous"
            lignes.append(f"- {p['product_name']} : score environnemental {p['environmental_score_grade'].upper()}, "
                          f"{abs(ecart):.0f} points {sens} de la moyenne de sa catégorie ({p['type']}). "
                          f"Nutri-Score {p['nutriscore_grade'].upper()}.")
        with st.expander("📄 Récapitulatif"):
            texte = "\n".join(lignes)
            st.markdown(texte)
            st.download_button("Télécharger", texte, "argumentaire.txt")

elif page == PAGES[1]:
    st.subheader("Recherche et exploration")
    r1, r2, r3 = st.columns([2, 1, 1])
    recherche = r1.text_input("Rechercher une marque ou un produit", placeholder="Ex. chocolat, Danone…").lower().strip()
    genre = r2.selectbox("Catégorie de dessert", ["Tous"] + list(TYPES))
    tri = r3.selectbox("Trier par", ["Score SELEKO", "Éco-score", "Nutrition", "Popularité"])
    noms = (df["product_name"] + " " + df["brands"]).str.lower()
    base = df[noms.str.contains(recherche, regex=False, na=False)]
    if genre != "Tous":
        base = base[base["type"] == genre]
    tri_colonnes = {"Score SELEKO": ["score", "scan_weight"], "Éco-score": ["env", "scan_weight"],
                    "Nutrition": ["nutri", "scan_weight"], "Popularité": ["scan_weight", "score"]}
    base = base.sort_values(tri_colonnes[tri], ascending=False).head(1000)
    st.caption(f"{len(base):,} résultat(s)".replace(",", " "))
    if base.empty:
        st.info("Aucun résultat avec ces filtres.")
    else:
        st.dataframe(colorer(base[["product_name", "brands", "type", "environmental_score_grade",
                                   "nutriscore_grade", "score"]].head(100)), hide_index=True, width="stretch")
        graphique = base.head(100)
        fig = px.scatter(graphique, x="env", y="nutri", size="scan_weight", color="environmental_score_grade",
                         hover_name="product_name", labels={"env": "Éco-score", "nutri": "Score nutrition"},
                         color_discrete_map=COULEURS, height=360)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

elif page == PAGES[2]:
    st.subheader("Comparer plusieurs desserts")
    st.caption("Sélectionnez de 2 à 5 produits pour comparer leurs scores, leurs nutriments et leur impact.")
    categories_comparaison = ["Tous"] + sorted(df["type"].dropna().unique().tolist())
    type_comparaison = st.selectbox("Filtrer par type de dessert", categories_comparaison,
                                    key="comparateur_type")
    base_comparaison = choix if type_comparaison == "Tous" else choix[choix["type"] == type_comparaison]
    codes = base_comparaison["code"].head(500).tolist()
    favoris_compatibles = [c for c in st.session_state["favoris"]
                           if c in df.index and c not in codes
                           and (type_comparaison == "Tous" or df.loc[c, "type"] == type_comparaison)]
    codes += favoris_compatibles
    st.caption(f"{len(base_comparaison):,} dessert(s) disponible(s) dans cette sélection.".replace(",", " "))
    selection = st.multiselect("Produits à comparer (2 à 5)", codes, default=codes[:2],
                               format_func=libelle, max_selections=5, key="comparateur_produits")
    if len(selection) < 2:
        st.warning("Il faut au moins deux desserts dans ce type. Choisissez « Tous » ou élargissez vos critères.")
    else:
        colonnes = st.columns(len(selection))
        for i, (colonne, code) in enumerate(zip(colonnes, selection), start=1):
            colonne.markdown(fiche(df.loc[code], f"Produit {i}"), unsafe_allow_html=True)
        mesures = {"Calories (kcal)": "energy-kcal_100g", "Matières grasses (g)": "fat_100g",
                   "Sucres (g)": "sugars_100g", "Protéines (g)": "proteins_100g",
                   "Fibres (g)": "fiber_100g", "Sel (g)": "salt_100g",
                   "Transformation (NOVA 1 à 4)": "nova_group", "Score environnemental": "env"}

        def valeur(code, col):
            v = pd.to_numeric(df.loc[code].get(col), errors="coerce")
            return "non renseigné" if pd.isna(v) else f"{v:g}"

        st.caption("Valeurs nutritionnelles pour 100 g")
        comparaison = {"Critère": list(mesures)}
        comparaison.update({f"Produit {i}": [valeur(code, col) for col in mesures.values()]
                            for i, code in enumerate(selection, start=1)})
        st.dataframe(pd.DataFrame(comparaison), hide_index=True, width="stretch")

        classement = df.loc[selection].sort_values("score", ascending=True).reset_index(drop=True)
        fig = px.bar(classement, x="score", y="product_name", orientation="h",
                     color="environmental_score_grade", text="score",
                     color_discrete_map=COULEURS, range_x=[0, 100], height=max(280, 70 * len(selection)),
                     labels={"score": "Score SELEKO", "product_name": "Produit", "environmental_score_grade": "Éco-score"})
        fig.update_traces(texttemplate="%{text:.0f}/100", textposition="outside")
        fig.update_layout(showlegend=True, margin={"l": 10, "r": 20, "t": 20, "b": 20})
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

        meilleur = df.loc[selection, "score"].idxmax()
        st.success(f"Meilleur compromis SELEKO : {df.loc[meilleur, 'product_name']} "
                   f"({df.loc[meilleur, 'score']:.0f}/100)")
        for code in selection:
            if code not in st.session_state["compares"]:
                st.session_state["compares"].append(code)
        boutons = st.columns(len(selection))
        for i, (colonne, code) in enumerate(zip(boutons, selection), start=1):
            deja_favori = code in st.session_state["favoris"]
            if colonne.button("✓ Déjà favori" if deja_favori else f"Ajouter Produit {i}",
                              key=f"favori_comparateur_{code}", disabled=deja_favori):
                st.session_state["favoris"].append(code)
                colonne.success("Ajouté aux favoris.")

elif page == PAGES[3]:
    st.subheader("✨ Améliorer ma carte")
    menu_codes = [code for code in st.session_state["menu_reel"] if code in df.index]
    if not menu_codes:
        st.info("Votre carte actuelle est vide. Retournez à l'accueil pour sélectionner vos produits.")
        st.button("Retour à l'accueil", on_click=aller, args=(PAGES[0],), width="stretch")
    else:
        menu = df.loc[menu_codes]
        m1, m2, m3 = st.columns(3)
        m1.metric("Produits analysés", len(menu))
        m2.metric("Score moyen actuel", f"{menu['score'].mean():.0f}/100")
        m3.metric("Éco-score A/A+", f"{menu['environmental_score_grade'].isin(['a', 'a+']).sum()}/{len(menu)}")
        st.markdown("#### Votre carte actuelle")
        st.dataframe(colorer(menu[["product_name", "brands", "type", "environmental_score_grade",
                                   "nutriscore_grade", "score"]]), hide_index=True, width="stretch")

        suggestions = []
        for code in menu_codes:
            produit = df.loc[code]
            candidats = choix[(choix["type"] == produit["type"]) & (choix["code"] != code)]
            meilleurs = candidats[candidats["score"] > produit["score"]].sort_values(
                ["score", "scan_weight"], ascending=False
            )
            if not meilleurs.empty:
                suggestions.append((code, meilleurs.iloc[0]["code"]))

        st.markdown("#### Suggestions d'amélioration")
        if not suggestions:
            st.success("Votre carte ne contient aucun remplacement meilleur selon les critères actuels.")
        else:
            graphique_suggestions = []
            for ancien, nouveau in suggestions:
                produit = df.loc[ancien]
                suggestion = df.loc[nouveau]
                gain = suggestion["score"] - produit["score"]
                graphique_suggestions.extend([
                    {"Produit": produit["product_name"], "Version": "Votre produit", "Score": produit["score"]},
                    {"Produit": produit["product_name"], "Version": "Suggestion", "Score": suggestion["score"]},
                ])
                gauche, droite = st.columns(2)
                with gauche:
                    st.markdown(fiche(produit, "Actuellement dans votre carte"), unsafe_allow_html=True)
                with droite:
                    st.markdown(fiche(suggestion, f"Suggestion · +{gain:.0f} points"), unsafe_allow_html=True)
                    st.button("Remplacer dans ma carte", key=f"remplacer_{ancien}_{nouveau}",
                              on_click=remplacer_dans_menu, args=(ancien, nouveau), width="stretch")

            fig = px.bar(pd.DataFrame(graphique_suggestions), x="Score", y="Produit", color="Version",
                         barmode="group", orientation="h", height=max(300, len(suggestions) * 90),
                         color_discrete_map={"Votre produit": "#94A3B8", "Suggestion": "#22C55E"},
                         labels={"Score": "Score SELEKO", "Produit": "Produit"})
            fig.update_layout(margin={"l": 10, "r": 20, "t": 20, "b": 20})
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.button("Modifier ma carte actuelle", on_click=aller, args=(PAGES[0],), width="stretch")

else:
    st.subheader("Mon restaurant")
    saisi = st.text_input("Nom du restaurant", value=st.session_state["restaurant"])
    st.session_state["restaurant"] = saisi.strip()
    st.caption("Les favoris et l'historique sont conservés pendant la session uniquement.")
    for titre, cle in [("Mes favoris", "favoris"), ("Derniers produits comparés", "compares")]:
        st.subheader(titre)
        liste = [c for c in st.session_state[cle] if c in df.index][-10:]
        if liste:
            st.markdown("\n".join(f"- {libelle(c)}" for c in liste))
        else:
            st.write("Aucun produit pour le moment.")
    with st.expander("Vérification des données (équipe projet)"):
        st.write(df["type"].value_counts())

st.caption("Contains data from Open Food Facts, available under the Open Database License")
