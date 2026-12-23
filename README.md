# MCP Job Application Tracker
 
An MCP server that lets an AI application record job applications, find ones needing follow-up, and compare a job description with my skills.
 
## Use Case
**Problem:** a fresher applying for web developer jobs sends many applications and can easily forget which company was contacted, when, and whether to follow up.
 
**Why MCP:** I can ask in normal language ("Which applications are over a week old?") inside any compatible client. The server does the storage and date filtering, so the model works from saved records instead of guessing. The same server works with different clients.
 
**Scope:** data is stored locally in SQLite. Skill matching is a simple whole-word keyword match, not an assessment of suitability.
 
## Task 1 – MCP Fundamentals
 
### What is MCP and why is it useful?
The Model Context Protocol (MCP) is an open standard for connecting AI applications to external tools and data. Without it, each AI app needs its own custom connector for each service. With MCP, a service is wrapped once as a server, and any compatible app can use it.
 
### What are Host, Client and Server?
- **Host:** the AI application the user works in, such as Claude Desktop or VS Code.
- **Client:** the component inside the host that talks to one MCP server.
- **Server:** the program that provides tools and data. In this project, it is my Python job tracker.
 
### What are Tools, Resources and Prompts?
| Primitive | Meaning | Usually chosen by | Example here |
|---|---|---|---|
| Tool | An action the server performs | The model | Add a job application |
| Resource | Data that can be read, identified by a URI | The application | A list of my skills |
| Prompt | A reusable message template | The user | "Draft a follow-up email" |
 
### How does a client communicate with a server?
Messages use **JSON-RPC 2.0** over a transport:
- **stdio:** the client starts the server as a local process and exchanges messages through standard input and output.
- **Streamable HTTP:** the client sends HTTP requests to a server, which can be remote.
 
The client calls `tools/list` to see the available tools, and `tools/call` to run one.
 
In specification 2026-07-28, the protocol is stateless. The old `initialize` handshake was removed, each request carries its protocol version and client capabilities, and `server/discover` lets a client ask what a server supports. Clients using an older version still perform the handshake.
 
### Traditional API integration vs MCP
| Traditional API | MCP |
|---|---|
| Each API has its own endpoints and formats | One common protocol |
| The developer reads the docs and writes the calling code | The client discovers tools and their input schemas at run time |
| Integration is usually built per application | One server works with many compatible clients |
| The program's code decides what to call | The model can choose a suitable tool |
 
MCP does not replace APIs. An MCP server often calls an API internally.
 
## Task 2 – Environment Setup
 
### Requirements
- Python 3.10 or newer
- Git
- Node.js (for MCP Inspector)
 
### Installation (Windows PowerShell)
```powershell
python --version
mkdir mcp-job-tracker
cd mcp-job-tracker
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install "mcp[cli]>=2,<3"
pip freeze > requirements.txt
pip show mcp
```
 
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and activate again.
 
### Project structure
```text
mcp-job-tracker/
├── server.py          # MCP server and tools
├── database.py        # SQLite storage
├── requirements.txt   # Dependencies
├── README.md
├── tests/test_server.py
├── .gitignore
└── screenshots/
```
 
Create the empty files:
```powershell
New-Item server.py, database.py, .gitignore -ItemType File
mkdir screenshots
Set-Content .gitignore ".venv/", "__pycache__/", "*.db"
```
 
### Dependencies
| Package | Purpose |
|---|---|
| `mcp[cli]` (2.x) | MCP Python SDK and command-line tools |
| `sqlite3` | Storage, included with Python |
 
### Errors and blockers
| Error | Cause | Fix |
|---|---|---|
| _Add any you actually hit_ | | |
 
## Run and Test
With the virtual environment active:
```powershell
pip install -r requirements.txt
npx -y @modelcontextprotocol/inspector .venv\Scripts\python.exe server.py
```
Open the printed link, click **Connect**, then **Tools → List Tools**.
 
## Task 3 – Implemented Tools
| Tool | Inputs | Output | Errors handled |
|---|---|---|---|
| `add_application` | `company` (string), `role` (string), `applied_on` (YYYY-MM-DD, optional) | Confirmation with ID | Empty text, invalid or future date |
| `list_follow_ups` | `days` (integer, default 7) | Applications still `applied` and at least that old | `days` outside 0–365 |
| `update_status` | `application_id` (integer), `status` (`applied`, `interview`, `offer`, `rejected`) | Confirmation | Unknown ID, invalid status |
| `match_skills` | `job_description` (string), `my_skills` (list of strings) | Matched, not mentioned, percentage | Empty description or skills |
| `linkedin_job_search` | `keywords` (string), `location` (default India), `past_week` (boolean) | LinkedIn search link | Empty keywords |
 
### Resource
`jobs://applications` returns all saved applications as JSON.
 
### Prompt
`follow_up_email(company, role)` creates a reusable request to draft a follow-up email.
 
## Automated Tests
```powershell
pip install pytest
python -m pytest -v
```
The tests use a temporary database, so `jobs.db` is not changed.
 
## Task 4 – Screenshots
![Tool discovery](screenshots/1-tool-list.png)
![Add application](screenshots/2-add.png)
![Invalid input](screenshots/3-add-error.png)
![Follow-ups](screenshots/4-follow-ups.png)
![Skill match](screenshots/5-match.png)
![Update status](screenshots/6-update.png)
![Unknown ID](screenshots/7-update-error.png)
![Resource](screenshots/8-resource.png)
![Prompt](screenshots/9-prompt.png)
![LinkedIn search link](screenshots/10-linkedin.png)
 
## Architecture
```mermaid
flowchart LR
    U[User] --> H
    subgraph H[Host: MCP Inspector or AI app]
        C[MCP Client]
    end
    C <-->|JSON-RPC over stdio| S[MCP Server: server.py]
    S <--> D[(SQLite: jobs.db)]
```
 
## Task 5 – MCP Communication
1. **Connect:** the client starts `server.py` as a local process and talks to it through standard input and output. Clients on older protocol versions first send `initialize`. Under 2026-07-28 there is no handshake, and the client can call `server/discover`.
2. **Discover:** the client sends `tools/list`. The server returns each tool's name, description and input schema, built from the function's name, docstring and type hints.
3. **Select and execute:** in an AI app, the model picks a tool and its arguments from the request. In Inspector, I pick them myself. The client then sends `tools/call`.
4. **Process:** the SDK validates the arguments against the schema and runs the Python function, which checks the values and reads or writes SQLite.
5. **Return:** the server sends a JSON-RPC response with the result content. A failed tool call returns a result with `isError: true` and a message.
 
Example request (protocol metadata omitted):
```json
{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
 "params": {"name": "list_follow_ups", "arguments": {"days": 7}}}
```
 