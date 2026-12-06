from app.text import content_hash, html_to_text, normalize


def test_html_to_text_keeps_list_items_apart():
    text = html_to_text("<p>We need <b>Python</b> &amp; SQL.</p><ul><li>Airflow</li><li>dbt</li></ul>")
    assert text == "We need Python & SQL.\nAirflow\ndbt"


def test_normalize_ignores_case_accents_and_spaces():
    assert normalize("  Engenheiro   de DADOS Júnior ") == "engenheiro de dados junior"


def test_hash_is_stable_for_cosmetic_differences():
    a = content_hash("Engenheiro de Dados", "Acme", "Python e SQL")
    b = content_hash("engenheiro  de dados", "ACME", "python e  sql")
    assert a == b
    assert len(a) == 64


def test_hash_changes_when_content_changes():
    assert content_hash("Data Engineer", "Acme", "Python") != content_hash("Data Engineer", "Acme", "Java")


def test_hash_separates_fields():
    # Without a separator, ("ab", "c") and ("a", "bc") would collide.
    assert content_hash("ab", "c", "x") != content_hash("a", "bc", "x")
