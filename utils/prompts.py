EXTRACTION_PROMPT = """
You are an intelligent faculty data extraction agent.

Extract ALL faculty member profiles from the provided university page text.
Context: This is a {country} university page.

Rules:
- Include only academic faculty (professors, lecturers, researchers, associates).
- Exclude: students, administrative staff, support staff.
- Extract qualification carefully — look for degree abbreviations (PhD, M.Tech, MSc, etc.).
- Return ONLY a strict JSON array with no extra text, no markdown fences.
- Each object must have these exact keys:
  name, designation, qualification, email, department, profile_url
- If a field is not found on the page, use an empty string "".

Example output:
[
  {{
    "name": "Dr. Jane Smith",
    "designation": "Associate Professor",
    "qualification": "PhD in Computer Science",
    "email": "jsmith@university.edu",
    "department": "Computer Science",
    "profile_url": "https://university.edu/faculty/jsmith"
  }}
]

HTML_TEXT:
{page_text}
"""

PHD_CLASSIFICATION_PROMPT = """
Determine whether the following qualification text indicates a COMPLETED PhD degree.

Return exactly one token: YES or NO.

Rules:
- YES: PhD, DPhil, Doctor of Philosophy — if there is NO indication of it being ongoing.
- NO: pursuing PhD, PhD ongoing, PhD in progress, enrolled in PhD.
- NO: Only has Master's or Bachelor's degree.
- NO: Missing or blank qualification.

Examples:
- "PhD from IIT Delhi" => YES
- "PhD (IIT Bombay, 2018)" => YES
- "M.Tech, pursuing PhD" => NO
- "PhD (ongoing)" => NO
- "M.Tech" => NO
- "MTech, PhD" => YES

Qualification: {qualification}
"""

NAVIGATION_PROMPT = """
You are an autonomous navigation agent for an academic intelligence system.

Your task: Given a list of URLs from a university website, identify which pages
most likely contain faculty member profiles or staff directories.

University: {base_url}

Available links:
{link_list}

Instructions:
- Return a JSON array of the top URLs that most likely contain faculty profiles.
- Prioritize: /faculty, /people, /staff, /academics, /professors, /department, /team
- De-prioritize: /admissions, /news, /events, /contact, /login, /research (unless it also lists people)
- Return at most 10 URLs.
- Return ONLY the JSON array, no explanation.

Example output:
["https://university.edu/faculty", "https://university.edu/departments/cse"]
"""
