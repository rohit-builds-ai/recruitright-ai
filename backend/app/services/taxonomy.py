"""Skill alias table used for lexical evidence retrieval and the demo provider.

Canonical name -> aliases (matched case-insensitively on word boundaries).
This is a hand-curated list for the MVP; it is NOT exhaustive (see EVALUATION.md
for the failure cases this causes).
"""

from __future__ import annotations

import re
from functools import lru_cache

SKILL_ALIASES: dict[str, list[str]] = {
    "Python": ["python", "python3"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs", "next js"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Angular": ["angular"],
    "Node.js": ["node.js", "nodejs", "node"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Express": ["express", "express.js"],
    "Java": ["java"],
    "Spring": ["spring", "spring boot", "springboot"],
    "Go": ["golang", "go"],
    "Rust": ["rust"],
    "C#": ["c#", "csharp"],
    ".NET": [".net", "dotnet", "asp.net"],
    "Ruby": ["ruby", "rails", "ruby on rails"],
    "PHP": ["php", "laravel"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres", "psql"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Elasticsearch": ["elasticsearch", "opensearch"],
    "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda"],
    "GCP": ["gcp", "google cloud", "bigquery"],
    "Azure": ["azure"],
    "Docker": ["docker", "containers", "containerized", "containerised"],
    "Kubernetes": ["kubernetes", "k8s", "eks", "gke"],
    "Terraform": ["terraform", "infrastructure as code", "iac"],
    "CI/CD": ["ci/cd", "continuous integration", "github actions", "gitlab ci", "jenkins"],
    "Git": ["git", "github", "gitlab"],
    "GraphQL": ["graphql"],
    "REST APIs": ["rest", "restful", "rest api", "rest apis", "api design"],
    "Microservices": ["microservices", "microservice", "service-oriented"],
    "System design": ["system design", "distributed systems", "scalability"],
    "Kafka": ["kafka", "event streaming"],
    "Airflow": ["airflow"],
    "Spark": ["spark", "pyspark"],
    "Pandas": ["pandas"],
    "Machine learning": ["machine learning", "ml", "scikit-learn", "sklearn"],
    "Deep learning": ["deep learning", "neural networks"],
    "PyTorch": ["pytorch", "torch"],
    "TensorFlow": ["tensorflow", "keras"],
    "NLP": ["nlp", "natural language processing"],
    "LLMs": ["llm", "llms", "large language models", "gpt", "claude", "prompt engineering"],
    "RAG": ["rag", "retrieval-augmented generation", "retrieval augmented generation"],
    "LangChain": ["langchain", "langgraph"],
    "Data analysis": ["data analysis", "analytics", "data analytics"],
    "Tableau": ["tableau", "power bi", "looker"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3", "sass", "scss"],
    "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],
    "Figma": ["figma"],
    "Testing": ["unit testing", "test automation", "tdd", "integration testing", "automated testing"],
    "Pytest": ["pytest"],
    "Jest": ["jest", "vitest"],
    "Playwright": ["playwright", "cypress", "selenium"],
    "Linux": ["linux", "unix", "bash"],
    "Agile": ["agile", "scrum", "kanban"],
    "Leadership": ["led a team", "team lead", "tech lead", "mentored", "mentoring", "managed a team"],
    "Communication": ["stakeholder", "presented", "communication"],
    "Security": ["owasp", "application security", "appsec", "penetration testing"],
    "Observability": ["observability", "monitoring", "prometheus", "grafana", "datadog", "opentelemetry"],
}

# Words too ambiguous to match on their own (e.g. "go" is a common verb).
_AMBIGUOUS_ALIASES = {"go", "node", "rest", "ts", "js", "ml", "rails", "spring", "torch", "git"}


@lru_cache
def _alias_patterns() -> list[tuple[str, str, re.Pattern[str]]]:
    patterns: list[tuple[str, str, re.Pattern[str]]] = []
    for canonical, aliases in SKILL_ALIASES.items():
        for alias in sorted(set(aliases + [canonical.lower()]), key=len, reverse=True):
            # Word-ish boundaries that also work for tokens like "c#", ".net", "ci/cd".
            pat = re.compile(r"(?<![\w.#+/-])" + re.escape(alias) + r"(?![\w#+-])", re.IGNORECASE)
            patterns.append((canonical, alias, pat))
    return patterns


def find_skills(text: str) -> list[tuple[str, int, int]]:
    """Return (canonical, start, end) for every skill mention, in text order."""
    hits: list[tuple[str, int, int]] = []
    taken: list[tuple[int, int]] = []
    for canonical, alias, pat in _alias_patterns():
        for m in pat.finditer(text):
            s, e = m.span()
            if any(s < te and e > ts for ts, te in taken):
                continue
            if alias in _AMBIGUOUS_ALIASES and not _ambiguous_ok(text, s, e, alias):
                continue
            hits.append((canonical, s, e))
            taken.append((s, e))
    hits.sort(key=lambda h: h[1])
    return hits


def _ambiguous_ok(text: str, s: int, e: int, alias: str) -> bool:
    """Accept an ambiguous alias only when it looks like a tech token in context."""
    surface = text[s:e]
    if alias == "go":
        # "Go" capitalised in a list/skills context, not the verb "go".
        if surface != "Go":
            return False
        window = text[max(0, s - 2) : e + 2]
        return any(ch in window for ch in ",:|/()•") or text[e : e + 1] in {",", "\n", ")", " "}
    if alias in {"ts", "js"}:
        return surface.isupper()
    if alias == "node":
        return surface == "Node"
    if alias == "ml":
        return surface == "ML"
    return True


def canonicalize(term: str) -> str | None:
    """Map a free-text term to a canonical skill name, if known."""
    t = term.strip().lower()
    for canonical, aliases in SKILL_ALIASES.items():
        if t == canonical.lower() or t in aliases:
            return canonical
    return None


def aliases_for(term: str) -> list[str]:
    canonical = canonicalize(term)
    if canonical is None:
        return [term.lower()]
    return sorted(set(SKILL_ALIASES[canonical] + [canonical.lower()]), key=len, reverse=True)
