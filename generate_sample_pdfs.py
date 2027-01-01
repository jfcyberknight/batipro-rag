from pathlib import Path

from fpdf import FPDF

OUTPUT_DIR = Path("data/sample_pdfs")

DOCUMENTS = {
    "guide_securite_chantier_batipro.pdf": {
        "title": "BâtiPro Construction Inc. - Guide de Sécurité sur Chantier (Édition 2027)",
        "sections": [
            (
                "1. Équipements de Protection Individuelle (EPI) obligatoires",
                ("Tout travailleur, sous-traitant ou visiteur accédant à un chantier de BâtiPro "
                "Construction Inc. doit porter en tout temps : un casque de sécurité homologué CSA Type 2, "
                "des bottes à embout d'acier et semelle anti-perforation, un dossard haute visibilité "
                "de classe 2 minimum, ainsi que des lunettes de protection latérale. Le port des gants "
                "anti-coupure niveau A4 est exigé lors de la manipulation d'acier d'armature ou de coffrages."),
            ),
            (
                "2. Travaux en hauteur et échafaudages",
                ("Un harnais de sécurité relié à un point d'ancrage certifié (résistance minimale 22 kN) "
                "est obligatoire dès qu'un travailleur se trouve à plus de 3 mètres du sol sans garde-corps "
                "conforme. Les échafaudages doivent être inspectés chaque matin avant le début du quart par "
                "le contremaître de sécurité, qui appose une étiquette verte datée et signée."),
            ),
            (
                "3. Procédures d'urgence et premiers soins",
                ("En cas d'accident grave, composer immédiatement le 911 puis aviser le surintendant de "
                "chantier sur le canal radio 1. La trousse de premiers soins principale et le défibrillateur "
                "(DEA) se trouvent dans la roulotte de chantier A, près de l'entrée nord. Tout incident, "
                "même mineur, doit être consigné dans le registre SST dans les 2 heures suivant l'événement."),
            ),
        ],
    },
    "soumission_projet_horizon_2027.pdf": {
        "title": "BâtiPro Construction Inc. - Devis & Cahier des Charges : Projet Résidentiel Horizon",
        "sections": [
            (
                "1. Présentation générale du Projet Horizon",
                ("Client : Groupe Immobilier Horizon Ltée. Adresse du site : 450 Boulevard des Érables, "
                "Laval (QC). Le projet consiste en la construction d'un immeuble multirésidentiel de "
                "6 étages comprenant 48 logements, 2 niveaux de stationnement souterrain en béton armé "
                "et une toiture-terrasse végétalisée. Budget global approuvé : 14 850 000 $ CAD hors taxes."),
            ),
            (
                "2. Échéancier directeur et jalons clés",
                ("Début de l'excavation et pieutage : 15 mars 2027. Coulage de la dalle du rez-de-chaussée : "
                "20 juin 2027. Fermeture de l'enveloppe extérieure (brique et mur-rideau) : 30 octobre 2027. "
                "Livraison provisoire et levée des réserves : 15 mai 2028. Une pénalité de retard de "
                "2 500 $ CAD par jour ouvrable s'applique après le 30 mai 2028."),
            ),
            (
                "3. Lots principaux et sous-traitants désignés",
                ("Excavation et fondations : Terrassement Laurentides Inc. (Lot 02, 1 420 000 $). "
                "Structure de béton : Béton Armé Saint-Laurent (Lot 03, 3 650 000 $). "
                "Électricité et alarme incendie : Électro-Pro Québec (Lot 16, 1 180 000 $). "
                "CVAC et plomberie : Mécanique Bâtiment Nord (Lot 15, 1 540 000 $)."),
            ),
        ],
    },
    "manuel_procedures_qualite_beton.pdf": {
        "title": "BâtiPro Construction Inc. - Manuel Qualité : Coulage et Contrôle du Béton",
        "sections": [
            (
                "1. Spécifications des mélanges de béton",
                ("Pour les semelles et murs de fondation, utiliser un béton de classe C-2 avec une "
                "résistance minimale à la compression de 32 MPa à 28 jours et un rapport eau/ciment "
                "maximal de 0,45. Pour les dalles de stationnement souterrain exposées aux sels de "
                "déglaçage, exiger un béton classe C-1 (35 MPa, 5 % à 8 % d'air entraîné)."),
            ),
            (
                "2. Essais de chantier et prélèvements",
                ("Un technicien certifié ACI doit effectuer un essai d'affaissement (cône d'Abrams) et "
                "mesurer la teneur en air et la température sur chaque premier camion, puis tous les "
                "50 m³ coulés. La température du béton frais lors de la mise en place doit se situer "
                "entre 10 °C et 28 °C. Quatre cylindres témoins sont prélevés par lot pour essais à 7 et 28 jours."),
            ),
            (
                "3. Bétonnage par temps froid (sous 5 °C)",
                ("Lorsque la température ambiante prévue dans les 48 heures suivant le coulage descend "
                "sous 5 °C, les coffrages doivent être isolés avec des matelas thermiques R-10 et "
                "des enceintes chauffées doivent maintenir le béton à au moins 10 °C pendant 72 heures. "
                "L'ajout d'accélérateurs de prise à base de chlorure de calcium est strictement interdit "
                "en présence d'acier d'armature."),
            ),
        ],
    },
}


def build_pdf(filename: str, title: str, sections: list[tuple[str, str]]) -> Path:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(0, 8, title)
    pdf.ln(4)

    for heading, body in sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(0, 7, heading)
        pdf.ln(1)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 6, body)
        pdf.ln(4)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / filename
    pdf.output(str(out_path))
    return out_path


def main() -> None:
    for filename, doc in DOCUMENTS.items():
        path = build_pdf(filename, doc["title"], doc["sections"])
        print(f"PDF généré : {path}")


if __name__ == "__main__":
    main()
