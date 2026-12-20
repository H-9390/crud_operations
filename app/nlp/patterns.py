"""Keyword lists and regular expressions used by the NLP extractors.

Keeping the data here means you can improve accuracy by editing lists, without touching logic.
"""
import re

# canonical skill name -> alternative spellings found in resumes (all lowercase)
SKILL_ALIASES: dict[str, list[str]] = {
    "Python": ["python"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript"],
    "C#": ["c#", "c sharp", "csharp"],
    "C++": ["c++"],
    ".NET": [".net", "dotnet", "asp.net", ".net core", "asp.net core"],
    "Angular": ["angular", "angularjs", "angular.js"],
    "React": ["react", "reactjs", "react.js"],
    "Vue.js": ["vue", "vuejs", "vue.js"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "SQL Server": ["sql server", "mssql", "ms sql"],
    "MongoDB": ["mongodb", "mongo"],
    "Oracle": ["oracle"],
    "Redis": ["redis"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring Boot": ["spring boot", "springboot"],
    "Entity Framework": ["entity framework", "ef core"],
    "REST API": ["rest api", "rest apis", "restful", "restful api", "restful apis"],
    "Microservices": ["microservices", "microservice"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud"],
    "Git": ["git", "github", "gitlab"],
    "CI/CD": ["ci/cd", "cicd", "jenkins", "azure devops"],
    "Linux": ["linux"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "spaCy": ["spacy"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel", "ms excel"],
    "Agile": ["agile", "scrum"],
    "Selenium": ["selenium"],
    "Pytest": ["pytest"],
    "Terraform": ["terraform"],
    "Kafka": ["kafka"],
    "RabbitMQ": ["rabbitmq"],
    "GraphQL": ["graphql"],
    "Hibernate": ["hibernate"],
}

# Lowercase section headings -> section key
SECTION_HEADINGS: dict[str, str] = {
    "summary": "summary", "professional summary": "summary", "profile": "summary",
    "objective": "summary", "career objective": "summary", "about me": "summary",
    "experience": "experience", "work experience": "experience",
    "professional experience": "experience", "employment history": "experience",
    "work history": "experience", "career history": "experience",
    "education": "education", "academic background": "education",
    "educational qualification": "education", "educational qualifications": "education",
    "academics": "education", "academic qualifications": "education",
    "skills": "skills", "technical skills": "skills", "key skills": "skills",
    "core competencies": "skills", "technologies": "skills",
    "certifications": "certifications", "certification": "certifications",
    "certificates": "certifications", "licenses & certifications": "certifications",
    "courses": "certifications", "training": "certifications",
    "projects": "projects", "personal projects": "projects", "academic projects": "projects",
    "achievements": "other", "awards": "other", "languages": "other", "interests": "other",
    "hobbies": "other", "references": "other", "declaration": "other",
    "personal details": "other",
}

KNOWN_CITIES = [
    "Hyderabad", "Bengaluru", "Bangalore", "Chennai", "Mumbai", "Pune", "Delhi", "New Delhi",
    "Noida", "Gurgaon", "Gurugram", "Kolkata", "Ahmedabad", "Kochi", "Coimbatore", "Jaipur",
    "Visakhapatnam", "Vijayawada", "Warangal", "Indore", "Chandigarh", "Trivandrum",
    "London", "Manchester", "Dublin", "Toronto", "Vancouver", "Sydney", "Melbourne",
    "Singapore", "Dubai", "Berlin", "Amsterdam", "Paris", "New York", "San Francisco",
    "San Jose", "Seattle", "Austin", "Boston", "Chicago", "Dallas", "Atlanta", "Denver",
]

DEGREE_PHRASES = [
    "b.tech", "m.tech", "btech", "mtech", "bachelor of technology", "master of technology",
    "bachelor of engineering", "master of engineering", "bachelor of science",
    "master of science", "bachelor of computer applications",
    "master of computer applications", "bachelor of commerce", "master of commerce",
    "bachelor of arts", "master of arts", "bachelor of business administration",
    "master of business administration", "mba", "mca", "bca", "bsc", "msc", "ph.d", "phd",
    "diploma",
]

CERTIFICATION_PHRASES = [
    "aws certified solutions architect", "aws certified developer", "aws certified cloud practitioner",
    "aws certified sysops administrator", "microsoft certified azure fundamentals",
    "azure fundamentals", "azure administrator", "azure developer associate", "az-900", "az-204",
    "google cloud professional", "certified kubernetes administrator", "cka", "ckad",
    "pmp", "project management professional", "certified scrum master", "csm", "cissp", "ccna",
    "oracle certified", "red hat certified", "tensorflow developer certificate",
    "terraform associate", "comptia security+", "itil foundation",
]

JOB_TITLE_WORDS = {
    "engineer", "developer", "manager", "analyst", "lead", "architect", "consultant", "intern",
    "administrator", "designer", "tester", "director", "officer", "specialist", "scientist",
    "programmer", "associate", "executive", "trainee", "head", "coordinator", "qa",
}

COMPANY_SUFFIXES = {
    "ltd", "ltd.", "limited", "inc", "inc.", "llc", "corp", "corp.", "corporation", "pvt",
    "technologies", "technology", "solutions", "systems", "services", "software", "labs",
    "consulting", "group", "infotech", "company", "co.",
}

UNIVERSITY_KEYWORDS = (
    "university", "institute", "college", "school", "academy", "iit", "nit", "iiit", "jntu", "jntuh",
)

# ---- Regular expressions -------------------------------------------------------------
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 10-13 digits, with optional +country code and spaces / dashes / brackets.
PHONE_RE = re.compile(
    r"(?<![\w.])(?:\(?\+?\d{1,3}\)?[\s.-]?)?\(?\d{3,5}\)?[\s.-]?\d{3,5}(?:[\s.-]?\d{3,5})?(?!\w)"
)

_LEVEL = (
    r"(?:B\.?\s?Tech|M\.?\s?Tech|B\.Sc|M\.Sc|BSc|MSc|B\.E|M\.E|B\.S|M\.S|BCA|MCA|B\.Com|M\.Com"
    r"|BCom|MCom|BBA|MBA|B\.A|M\.A|Ph\.?D|BE|ME|BS|MS|BA|MA)\b\.?"
)
_LONG = r"(?:Bachelor|Master|Doctor)(?:'s)?\s+(?:of|in)\s+[A-Z][A-Za-z&]*(?:\s+(?:and\s+)?[A-Z][A-Za-z&]*){0,2}"
_FIELD = r"(?:\s*(?:in|of|-|\()\s*[A-Z][A-Za-z&]*(?:\s+[A-Z&][A-Za-z&]*){0,3}\)?)?"
DEGREE_RE = re.compile(rf"(?:{_LONG}|{_LEVEL}|Diploma){_FIELD}")

_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DATE_RANGE_RE = re.compile(
    rf"(?:(?P<sm>{_MONTH})\.?,?\s+)?(?P<sy>(?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*"
    rf"(?:(?:(?P<em>{_MONTH})\.?,?\s+)?(?P<ey>(?:19|20)\d{{2}})"
    rf"|(?P<present>present|current|till date|till now|now|ongoing))",
    re.IGNORECASE,
)

EXPLICIT_YEARS_RE = re.compile(
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+(?:\w+\s+){0,3})?experience",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
