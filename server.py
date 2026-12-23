import json
import re
from datetime import date, timedelta
from typing import Literal
from urllib.parse import urlencode
import smtplib
from email.message import EmailMessage
from pathlib import Path
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
import webbrowser
import urllib.request


from database import run

mcp = MCPServer("Job Application Tracker")


@mcp.tool()
def add_application(company: str, role: str, applied_on: str = "") -> str:
    """Save a job application. applied_on is YYYY-MM-DD and defaults to today."""
    company, role = company.strip(), role.strip()
    if not company or not role:
        raise ToolError("company and role cannot be empty.")
    try:
        day = date.fromisoformat(applied_on) if applied_on else date.today()
    except ValueError:
        raise ToolError("applied_on must be a real date in YYYY-MM-DD format.")
    if day > date.today():
        raise ToolError("applied_on cannot be in the future.")
    _, new_id, _ = run(
        "INSERT INTO applications (company, role, applied_on) VALUES (?, ?, ?)",
        (company, role, day.isoformat()),
    )
    return f"Saved application #{new_id}: {role} at {company} ({day})."


@mcp.tool()
def list_follow_ups(days: int = 7) -> list[dict]:
    """List applications still in 'applied' status that are at least `days` days old."""
    if not 0 <= days <= 365:
        raise ToolError("days must be between 0 and 365.")
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    rows, _, _ = run(
        "SELECT * FROM applications WHERE status = 'applied' AND applied_on <= ? "
        "ORDER BY applied_on",
        (cutoff,),
    )
    return rows


@mcp.tool()
def update_status(
    application_id: int,
    status: Literal["applied", "interview", "offer", "rejected"],
) -> str:
    """Change the status of a saved application."""
    _, _, changed = run(
        "UPDATE applications SET status = ? WHERE id = ?", (status, application_id)
    )
    if not changed:
        raise ToolError(f"No application with id {application_id}.")
    return f"Application #{application_id} is now '{status}'."


@mcp.tool()
def match_skills(job_description: str, my_skills: list[str]) -> dict:
    """Show which of your skills appear in a job description (keyword match)."""
    skills = [s.strip() for s in my_skills if s.strip()]
    if not job_description.strip() or not skills:
        raise ToolError("Give a job description and at least one skill.")

    def found(skill):
        # Whole-word match, so "Java" does not match "JavaScript"
        pattern = rf"(?<!\w){re.escape(skill)}(?!\w)"
        return re.search(pattern, job_description, re.IGNORECASE) is not None

    matched = [s for s in skills if found(s)]
    return {
        "matched": matched,
        "not_mentioned": [s for s in skills if s not in matched],
        "percent_of_your_skills_mentioned": round(100 * len(matched) / len(skills)),
    }


@mcp.tool()
def linkedin_job_search(keywords: str, location: str = "India", past_week: bool = True) -> str:
    """Build a LinkedIn entry-level job search link to open in a browser. Does not fetch results."""
    if not keywords.strip():
        raise ToolError("keywords cannot be empty.")
    params = {"keywords": keywords.strip(), "location": location.strip(), "f_E": "2"}
    if past_week:
        params["f_TPR"] = "r604800"
    return "https://www.linkedin.com/jobs/search/?" + urlencode(params)


@mcp.resource("jobs://applications", mime_type="application/json")
def all_applications() -> str:
    """Every saved job application."""
    rows, _, _ = run("SELECT * FROM applications ORDER BY applied_on")
    return json.dumps(rows, indent=2)


@mcp.prompt()
def follow_up_email(company: str, role: str) -> str:
    """Draft a polite follow-up email for an application."""
    return (
        f"Write a short, polite follow-up email about my application for the "
        f"{role} position at {company}. Do not invent details about me."
    )

@mcp.tool()
def linkedin_people_search(name: str, open_browser: bool = True) -> str:
    """Build a LinkedIn people search link for a name and open it in the browser."""
    if not name.strip():
        raise ToolError("name cannot be empty.")
    params = {"keywords": name.strip()}
    url = "https://www.linkedin.com/search/results/people/?" + urlencode(params)
    if open_browser:
        webbrowser.open(url)
    return url

@mcp.tool()
def send_email(to: str, subject: str, body: str, confirm: bool = False) -> str:
    """Email one person. Previews only, unless confirm is true."""
    if not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", to):
        raise ToolError("Give exactly one valid email address.")
    if not subject.strip() or not body.strip():
        raise ToolError("subject and body cannot be empty.")
    if not confirm:
        return f"PREVIEW (not sent)\nTo: {to}\nSubject: {subject}\n\n{body}"
    try:
        config = Path(__file__).with_name("mail.env")
        sender, password = config.read_text().split("\n", 1)
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender.strip(), to, subject
        msg.set_content(body)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as smtp:
            smtp.login(sender.strip(), password.strip())
            smtp.send_message(msg)
    except (OSError, ValueError, smtplib.SMTPException) as e:
        raise ToolError(f"Email not sent: {e}")
    return f"Email sent to {to}."

@mcp.tool()#only public repos are visible to the token, so this is safe to share
def check_my_github(repo_name: str = "") -> str:
    """List my GitHub repos, or show the latest CI/CD run of one by name."""
    def get(path):
        try:
            token = Path(__file__).with_name("github.env").read_text().strip()
            request = urllib.request.Request(
                "https://api.github.com" + path,
                headers={"Authorization": f"Bearer {token}", "User-Agent": "job-tracker-mcp"})
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except (OSError, ValueError) as e:
            raise ToolError(f"GitHub request failed: {e}")

    if not repo_name.strip():
        repos = get("/user/repos?affiliation=owner&sort=updated&per_page=30")
        return "\n".join(r["name"] for r in repos) or "No repositories found."
    if not re.fullmatch(r"[\w.-]+", repo_name.strip()):
        raise ToolError("Give only the repository name.")
    owner = get("/user")["login"]
    runs = get(f"/repos/{owner}/{repo_name.strip()}/actions/runs?per_page=1")["workflow_runs"]
    if not runs:
        return "No CI/CD runs found."
    latest = runs[0]
    return (f"{latest['name']}: {latest['status']}, "
            f"result: {latest['conclusion']}\n{latest['html_url']}")

if __name__ == "__main__":
    mcp.run()  # stdio transport
