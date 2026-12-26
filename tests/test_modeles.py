"""Deep learning (embeddings) et machine learning (faisabilité des transitions)."""
import pytest

from trivoie import faisabilite, proximite, semantique, voies

sans_modele = pytest.mark.skipif(not semantique.disponible(), reason="modèle d'embeddings absent")


def test_valeur_sens_paliers():
    assert proximite.valeur_sens(0.95) == 1.0
    assert proximite.valeur_sens(0.80) == 0.5
    assert proximite.valeur_sens(0.72) == 0.25
    assert proximite.valeur_sens(0.40) == 0.0
    # Le sens ne fait jamais baisser la valeur donnée par l'arborescence du ROME.
    v = proximite.valeur_element("X", "M", "O", {"X"}, set(), set(), sens={"X": 0.1})
    assert v == 1.0


@sans_modele
def test_embeddings_relient_une_phrase_au_rome(conn):
    r = semantique.plus_proches(conn, ["Préparer et servir des cafés aux clients"], nombre=3)
    assert len(r) == 1 and len(r[0]) == 3
    assert all(-1.0 <= cos <= 1.0 for _, cos in r[0])
    # Une phrase recopiée d'un libellé du ROME retrouve ce libellé.
    code, libelle = conn.execute("SELECT code_ogr, libelle FROM trivoie.competence ORDER BY code_ogr LIMIT 1").fetchone()
    assert semantique.plus_proches(conn, [libelle], nombre=1)[0][0][0] == code


def test_modele_faisabilite_bat_la_proximite(conn):
    _, rapport = faisabilite.entrainer(conn, limite_sources=60, enregistrer=False, afficher=False)
    assert rapport["auc"] > 0.6
    assert rapport["auc"] >= rapport["auc_reference_proximite"] - 0.05


def test_candidats_evoluer_inclut_les_transitions_realistes(conn):
    actuel = conn.execute("SELECT code_rome FROM trivoie.passerelle LIMIT 1").fetchone()[0]
    codes = [r[0] for r in conn.execute(
        "SELECT code_ogr FROM trivoie.metier_competence WHERE code_rome = %s", (actuel,))]
    scores = voies.proximites(conn, codes)
    passerelles = {r[0] for r in conn.execute(
        "SELECT code_rome_cible FROM trivoie.passerelle WHERE code_rome = %s", (actuel,))}
    autre = next(c for c in scores if c != actuel and c not in passerelles)
    c = voies.candidats(conn, actuel, scores, proba={autre: 0.9})
    assert all(x["code_rome"] != actuel for x in c["evoluer"] + c["reconvertir"])
    assert all(x["passerelle"] or x["faisabilite"] >= 50 for x in c["evoluer"])
    assert not {x["code_rome"] for x in c["evoluer"]} & {x["code_rome"] for x in c["reconvertir"]}


def test_note_faisabilite():
    assert voies.note_faisabilite("rester", "A1", None)[0] == 100.0
    assert voies.note_faisabilite("evoluer", "A1", {"A1": 0.42})[0] == 42.0
    assert voies.note_faisabilite("evoluer", "A1", None)[0] is None
