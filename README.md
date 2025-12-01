📘 Insurance Claim & Policy Retrieval AI — Multi-Agent Orchestrator
Streamlit Web App + Multi-Agent LLM system for Claims, Policies, and Document Retrieval

This project implements a Production-grade Multi-Agent AI Orchestrator that retrieves insurance claims, policy details, customer information, and associated documents from SQL database, SharePoint, and S3/Blob storage.

It includes a Streamlit chatbot UI, enabling natural-language queries like:

“Show me claim status for CLM-2024-00001 and fetch its related documents.”

🚀 Features
🔹 AI Orchestrator Agent

Extracts Policy IDs / Claim IDs / Customer IDs from natural language

Calls specialized sub-agents automatically

Synthesizes final human-readable answers

🔹 Sub-Agents
Agent	Purpose
Extractor Agent	Detect claim/policy/customer IDs from user text
DB Agent	Queries PostgreSQL for claim/policy/customer details
S3 Agent	Fetches scanned documents / images from AWS S3
Response Agent	Assembles structured results + explanations
🎨 Streamlit Web Chat UI

A clean web interface where users can:

Enter text queries

Ask about claims/policies/customers

View DB results & S3 documents

See entire chat history

Run using:

streamlit run app.py

🏗 Architecture Diagram

(GitHub supports Mermaid — this will render automatically)

flowchart LR
  subgraph User
    A[Browser / Streamlit UI] -->|Chat Query| B[Streamlit App (app.py)]
  end

  B --> |create_orchestrator_agent()| C[Main Orchestrator Agent]

  C --> D[ID Extractor Agent]
  C --> E[DB Retrieval Agent]
  C --> F[S3 Document Agent]

  D -->|Extracted IDs| C
  E -->|SQL Data| C
  F -->|Documents| C

  C --> G[Response Synthesizer]
  G --> B
  B --> A

📂 Project Folder Structure
📦 insurance-ai-orchestrator
├── app.py                 # Streamlit chat UI
├── main.py                # CLI interface (interactive mode)
├── agents/
│   ├── orchestrator_agent.py
│   ├── extractor_agent.py
│   ├── db_agent.py
│   ├── s3_agent.py
│   └── response_agent.py
├── utils/
│   ├── db_utils.py
│   ├── s3_utils.py
│   └── helpers.py
├── requirment.txt
├── .env.example
└── README.md

🔧 Installation & Setup
1️⃣ Clone the repo
git clone https://github.com/<your-username>/insurance-ai-orchestrator.git
cd insurance-ai-orchestrator

2️⃣ Create and activate a virtual environment
python -m venv venv
source venv/bin/activate   # Mac/Linux
venv\Scripts\activate      # Windows

3️⃣ Install dependencies
pip install -r requirment.txt

4️⃣ Setup DB Tables 
go to insurance-db 
    1 Start PostgreSQL container
    docker compose up -d
    2. Verify Postgres is running
    docker ps
    3. Create & activate Python environment
    python -m venv .venv
    # mac / linux
    source .venv/bin/activate
    # windows (powershell)
    # .\.venv\Scripts\Activate.ps1
    pip install --upgrade pip
    4. Install requirements for Db which is under insurance-db
    pip install -r requirements.txt
    5. Run the seed script
    python seed.py

    it will create 4 tables(claims, customers, documents, policies) with data init


Running the Application
💬 Streamlit Web Chat App (Recommended)
streamlit run app.py


Then open the browser at:

http://localhost:8501

🖥 CLI Interactive Mode (Optional)
python main.py --interactive

🔍 Validate Environment
python main.py --validate

📝 Example Queries

Try the following:

“Get me the status of claim CLM-2024-00001”

“Show documents for POL-HEALTH-5567”

“Fetch customer details for CUST-987”

“What policies belong to CLM-2022-00891?”

“Find claim details for this policy number: POL-AUTO-10001”

🧠 How It Works (High-Level)

User enters a query in UI

Orchestrator sends text → Extractor Agent

Extractor returns IDs

Orchestrator dispatches tasks to:

DB Agent → SQL data

S3 Agent → Document URLs / Metadata

Response Agent merges everything into clean final answer

UI displays structured results + chat reply

🧪 Tests Removed

All demo/test/batch flows were removed from main.py to keep the repo clean & production-focused.

🛠 Tech Stack
Component	Technology
Web UI	Streamlit
AI Models	OpenAI GPT / Multi-Agent LangChain
Backend	Python 3.10+
Database	PostgreSQL
Storage	AWS S3 / Blob storage
Orchestration	LangChain, Multi-Agent architecture