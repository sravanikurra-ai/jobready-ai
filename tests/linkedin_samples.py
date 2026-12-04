"""Made-up LinkedIn text for tests."""

GOOD = {
    "headline": "Aspiring AI Engineer | Python, FastAPI, NLP | Semantic search projects",
    "about": (
        "I am a final-year computer science student who builds backend services and small "
        "machine learning tools in Python. My projects use FastAPI, SQL and Pandas, and I "
        "have worked with NLP techniques for text search. In one project I built a web app "
        "that tracks attendance for 120 students, and in an internship I wrote REST "
        "endpoints for an internal tool. I enjoy turning messy data into something people "
        "can use, and I am looking for an entry-level backend or AI engineering role where "
        "I can keep learning from experienced engineers. Connect with me to talk about "
        "APIs, search or machine learning."
    ),
    "experience": (
        "Python Developer Intern | Acme Tech | Jun 2024 - Aug 2024\n"
        "- Built REST endpoints for an internal tool using FastAPI.\n"
        "- Reduced report generation time by 30% by caching database queries.\n"
        "- Wrote unit tests with pytest for 15 modules."
    ),
    "skills": (
        "Python, FastAPI, SQL, Pandas, NumPy, Git, Docker, Flask, Django, NLP, Matplotlib, spaCy"
    ),
    "projects": (
        "Student Attendance Tracker | Python, Flask\n"
        "- Created a web app that tracks attendance for 120 students.\n"
        "https://github.com/example/attendance\n"
        "\n"
        "Semantic Search App | Python, spaCy\n"
        "- Built search over 50 documents."
    ),
}

WEAK = {
    "headline": "Student",
    "about": "I am a passionate and hardworking student looking for a job.",
    "experience": "- Responsible for testing the software\n- Helped the team with daily tasks",
    "skills": "Python",
    "projects": "Made a website",
}

JD_TEXT = (
    "Requirements\n- Python and Docker\n"
    "Nice to have\n- Experience with Kubernetes is a plus"
)