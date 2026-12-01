from app.services.skill_taxonomy import all_skill_names, find_skills


def _names(text: str) -> set[str]:
    return {name for name, _ in find_skills(text)}


def test_taxonomy_loads():
    names = all_skill_names()
    assert "Python" in names
    assert len(names) >= 50


def test_c_plus_plus_and_c_sharp_but_not_plain_c():
    assert _names("Experience with C++ and C#.") == {"C++", "C#"}


def test_java_is_not_found_inside_javascript():
    assert _names("We use JavaScript daily") == {"JavaScript"}


def test_go_is_case_sensitive():
    assert _names("Ready to go the extra mile") == set()
    assert _names("Experience with Go and Rust") == {"Go", "Rust"}


def test_r_is_not_matched_inside_r_and_d():
    assert _names("Work in R&D teams") == set()
    assert _names("Statistics using R, Python") == {"Statistics", "R", "Python"}


def test_aliases_map_to_canonical_names():
    assert _names("Deploy on k8s with Postgres") == {"Kubernetes", "PostgreSQL"}
    assert _names("Used scikit learn and sklearn") == {"scikit-learn"}


def test_dotnet_and_aspnet_are_separate():
    assert _names("Experience with .NET and ASP.NET") == {".NET", "ASP.NET"}


def test_ai_slash_ml():
    assert _names("Experience in AI/ML projects") == {"Artificial Intelligence", "Machine Learning"}


def test_node_and_next_js():
    assert _names("We use Node.js and Next.js") == {"Node.js", "Next.js"}