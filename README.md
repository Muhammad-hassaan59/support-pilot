# SupportPilot
### AI-Powered Customer Support Platform Using Retrieval-Augmented Generation (RAG)

SupportPilot is an AI-powered customer support platform that helps users find answers from uploaded company documents. It uses Retrieval-Augmented Generation (RAG) to retrieve relevant information and generate context-aware responses.

When the system cannot find a reliable answer, it can automatically create a support ticket so that an administrator or support team can investigate the issue.

## Features

- **Document Upload:** Upload PDF, DOCX, and TXT files to the knowledge base.
- **Document Processing:** Extract, split, and prepare document content for retrieval.
- **Semantic Search:** Find relevant information using sentence embeddings and ChromaDB.
- **AI-Powered Responses:** Generate answers using the Groq API.
- **User Authentication:** Register and log in securely.
- **Conversation History:** Save and revisit previous conversations.
- **Automatic Ticket Creation:** Create support tickets when reliable answers cannot be found.
- **Ticket Management:** Track ticket status, priority, and category.
- **Customer Feedback:** Allow customers to provide feedback on ticket resolutions.
- **Admin Dashboard:** View and manage customer support tickets.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| Frontend | Streamlit |
| LLM Provider | Groq API |
| Language Model | OpenAI GPT-OSS 20B (via Groq) |
| Embedding Model | Sentence Transformers - all-MiniLM-L6-v2 |
| Vector Database | ChromaDB |
| Relational Database | SQLite |
| Document Processing | PyMuPDF, python-docx |
| Authentication | JWT and bcrypt |

## Project Structure

```text
SupportPilot/
│
├── backend/
│   ├── api/
│   │   ├── auth.py
│   │   ├── chat.py
│   │   ├── documents.py
│   │   └── tickets.py
│   │
│   ├── generation/
│   │   └── generator.py
│   │
│   ├── ingestion/
│   │   ├── chunker.py
│   │   ├── embedder.py
│   │   ├── loader.py
│   │   ├── pipeline.py
│   │   └── vector_store.py
│   │
│   ├── services/
│   │   └── ticket_service.py
│   │
│   ├── database.py
│   └── main.py
│
├── frontend/
│   └── app.py
│
├── tests/
│
├── data/
│   ├── uploads/
│   └── chroma_db/
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Prerequisites

Before installing SupportPilot, make sure you have:

- Python 3.11
- Anaconda or Miniconda (recommended)
- Git
- A Groq API key

Groq API keys can be obtained from:

https://console.groq.com/

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Muhammad-hassaan59/support-pilot.git
```

Navigate to the project directory:

```bash
cd support-pilot
```

### 2. Create a Conda Environment

```bash
conda create -n supportpilot python=3.11
```

Activate the environment:

```bash
conda activate supportpilot
```

### 3. Install Dependencies

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install the required packages:

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root.

Copy the contents of `.env.example` and configure your own values:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b

SUPPORTPILOT_SECRET_KEY=your_random_secret_key_at_least_32_characters

SUPPORTPILOT_ADMIN_EMAIL=admin@example.com
```

**Important:**
- Replace the Groq API key with your own key.
- Generate a strong, random secret key of at least 32 characters.
- Set the admin email to the email address you intend to use for your administrator account.
- Never upload your actual `.env` file to GitHub.

### 5. Run the Backend

Open a terminal in the project directory and activate the environment:

```bash
conda activate supportpilot
```

Start the FastAPI backend:

```bash
uvicorn backend.main:app --reload
```

The backend will run at:

http://127.0.0.1:8000

You can access the interactive API documentation at:

http://127.0.0.1:8000/docs

### 6. Run the Frontend

Open a second terminal in the project directory.

Activate the same environment:

```bash
conda activate supportpilot
```

Start Streamlit:

```bash
streamlit run frontend/app.py
```

Open the application in your browser:

http://localhost:8501

## How to Use SupportPilot

### 1. Create an Account

- Open the application.
- Register with your name, email, and password.
- Log in to your account.

### 2. Upload Knowledge-Base Documents

- Navigate to the document upload section.
- Upload a PDF, DOCX, or TXT file.
- The system extracts the text, splits it into chunks, generates embeddings, and stores the processed content in ChromaDB.

### 3. Ask Questions

- Open Customer Chat.
- Ask questions related to your uploaded documents.
- SupportPilot searches the knowledge base and uses the Groq API to generate an answer from relevant information.

### 4. Automatic Ticket Creation

When SupportPilot cannot find sufficiently relevant information, it can automatically create a support ticket.

A ticket contains information such as:

- Ticket ID
- Customer ID
- Question and description
- Category
- Priority
- Creation date
- Status

