# SchemeSync – AI-Powered Student Scholarship and Government Scheme Guidance System

SchemeSync is a web-based platform designed to help students discover scholarships, educational loans, government schemes, fellowships, and other financial assistance opportunities.

The system combines profile-based eligibility evaluation, personalised recommendations, document-based knowledge retrieval, and an AI-powered chatbot to make scheme information easier to access and understand.

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [AI and Recommendation Methodology](#ai-and-recommendation-methodology)
- [Database Design](#database-design)
- [Installation and Setup](#installation-and-setup)
- [Screenshots](#screenshots)
- [Future Enhancements](#future-enhancements)

## Project Overview

Students often face difficulties finding suitable scholarships and government financial assistance because information is distributed across multiple websites and platforms. Understanding eligibility requirements, benefits, deadlines, and required documents can also be challenging.

SchemeSync addresses these challenges through a centralised platform where students can maintain their profiles, explore opportunities, evaluate eligibility, receive personalised recommendations, and interact with an AI-powered chatbot.

The application follows a three-tier architecture consisting of a React frontend, a FastAPI backend, and a PostgreSQL database.

## Key Features

### 1. Student Profile Management
- Maintain student information such as age, state, category, course, academic percentage, and annual family income.
- Use profile information during eligibility evaluation and recommendations.

### 2. Opportunity Discovery
- Explore scholarships, government schemes, educational loans, fellowships, and grants.
- Access structured information about available opportunities.

### 3. Eligibility Evaluation
- Evaluate student profiles against predefined opportunity requirements.
- Identify eligibility conditions and missing information.
- Provide understandable reasons for eligibility results.

### 4. Personalised Recommendations
- Calculate match scores using a weighted recommendation approach.
- Consider factors such as income, education, state, academic percentage, course, institution type, and age.
- Display relevant opportunities based on student profiles.

### 5. AI-Powered Chatbot
- Understand student questions through BERT-based intent classification.
- Retrieve relevant information using Retrieval-Augmented Generation (RAG).
- Generate conversational responses using Google Gemini.
- Support questions about eligibility, deadlines, benefits, documents, and scheme comparisons.

### 6. Document Processing and Knowledge Retrieval
- Process PDF, DOCX, TXT, and HTML documents.
- Extract and clean document text.
- Divide content into meaningful chunks.
- Generate embeddings and store them for similarity-based retrieval.
- Use retrieved information to provide context-grounded chatbot responses.

### 7. Opportunity Tracking
- Save opportunities for later reference.
- Track application progress using statuses such as Saved, Interested, Applied, and Rejected.

### 8. Administrative Management
- Support document ingestion and knowledge-base management.
- Maintain source information and manage discovered opportunities.

## System Architecture

SchemeSync follows a three-tier architecture.

```text
              STUDENT / ADMIN
                    |
                    v
          REACT FRONTEND (VITE)
          TypeScript + Tailwind CSS
                    |
                    | REST API
                    v
             FASTAPI BACKEND
                    |
          +---------+----------+
          |                    |
          v                    v
   BUSINESS LOGIC          AI CHATBOT
          |                    |
          |              BERT INTENT
          |                    |
          |                 RAG
          |                    |
          |               GEMINI LLM
          |                    |
          +---------+----------+
                    |
                    v
             POSTGRESQL
              DATABASE
```

**Frontend:** Provides the student and administrative interfaces.

**Backend:** Handles API requests, profile management, eligibility evaluation, recommendations, document processing, and chatbot operations.

**Database:** Stores structured opportunity records, student profiles, tracking information, chatbot conversations, documents, and retrieved knowledge chunks.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Intent Classification | BERT / Hugging Face Transformers |
| Knowledge Retrieval | Retrieval-Augmented Generation (RAG) |
| Language Model | Google Gemini |
| Document Processing | PyPDF, document extraction libraries |
| Version Control | Git and GitHub |

## AI and Recommendation Methodology

SchemeSync uses separate approaches for recommendations and conversational assistance.

### Profile-Based Recommendation Engine

The eligibility and recommendation modules use deterministic, rule-based evaluation.

The system compares student profile information with predefined opportunity requirements and calculates a weighted match score.

The recommendation factors include:

- Annual family income
- Education level
- State
- Academic percentage
- Course
- Institution type
- Age
- Other eligibility conditions

The recommendation engine remains responsible for eligibility decisions and ranking. The language model does not determine eligibility or calculate recommendation scores.

### Chatbot Processing Pipeline

The chatbot uses the following workflow:

1. **Intent Classification:** A BERT-based classifier identifies the type of student query.
2. **Query Processing:** The query is prepared for knowledge retrieval.
3. **Document Retrieval:** Relevant document chunks are retrieved using embeddings and cosine similarity.
4. **Context Preparation:** Retrieved information is supplied as context.
5. **Response Generation:** Google Gemini generates a conversational response based on the available context.

**Chatbot Workflow:**

```text
Student Question
       |
       v
BERT Intent Classification
       |
       v
Query Embedding
       |
       v
Similarity-Based Retrieval
       |
       v
Relevant Knowledge Chunks
       |
       v
Context Preparation
       |
       v
Google Gemini
       |
       v
Conversational Response
```

## Database Design

SchemeSync uses PostgreSQL for persistent data storage.

Important database tables include:

| Table | Purpose |
|---|---|
| user_profiles | Student profile information |
| opportunities | Structured scholarship and scheme records |
| user_opportunities | Saved opportunities and tracking statuses |
| chat_sessions | Chat session information |
| chat_messages | Chat conversation history |
| documents | Uploaded document metadata |
| document_chunks | Extracted text chunks and embeddings |
| source_registry | Registered information sources |
| discoveries | Discovered opportunity records |
| discovery_documents | Documents associated with discoveries |

SQLAlchemy is used to interact with PostgreSQL through Python models and database sessions.

## Installation and Setup

### Prerequisites

Install the following before running the application:

- Python 3.10 or a compatible supported version
- Node.js and npm
- PostgreSQL
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Manikandan23-tech/SchemeSync-.git
cd SchemeSync-
```

### 2. Backend Setup

Open a terminal in the project directory:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install the required Python packages:

```powershell
pip install -r requirements.txt
```

Configure the backend environment variables using the provided `.env.example` file, if available. Set the PostgreSQL connection details and required AI provider credentials according to the project configuration.

Create the PostgreSQL database named `eduguide` and configure the database connection string.

Initialize the database:

```powershell
python -m app.init_db
```

Start the backend server:

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

Health check:

`http://127.0.0.1:8000/api/health`

### 3. Frontend Setup

Open another terminal:

```powershell
cd frontend
npm install
```

Configure the frontend environment variable in `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Start the frontend development server:

```powershell
npm run dev
```

Frontend:

`http://localhost:5173`

### 4. Run the Application

Ensure that PostgreSQL is running, followed by the backend and frontend servers.

Open `http://localhost:5173` in your browser to access SchemeSync.

**Important:** Environment files, database files, and the locally generated BERT model checkpoint are not included in this repository. Configure credentials locally and generate or provide the intent-classification checkpoint using the project's training workflow if required. The classifier is designed to support fallback behaviour when unavailable.

## Screenshots

The following section can be updated with screenshots of the actual application.

### Dashboard

![SchemeSync Dashboard](docs/screenshots/dashboard.png)

### Opportunity Discovery

![Opportunity Discovery](docs/screenshots/opportunities.png)

### Eligibility and Recommendations

![Recommendations](docs/screenshots/recommendations.png)

### AI Chatbot

![AI Chatbot](docs/screenshots/chatbot.png)

### Opportunity Tracker

![Opportunity Tracker](docs/screenshots/tracker.png)

## Future Enhancements

- Expand the opportunity database with additional verified government schemes.
- Introduce automated updates from official information sources.
- Improve multilingual chatbot support, including Tamil and English.
- Enhance recommendation capabilities using additional machine learning techniques.
- Explore integration with official scholarship and application portals.
- Enable configurable email notifications and deadline reminders.

## Project Status

SchemeSync is an academic software development project developed as part of postgraduate studies in Data Analytics.

The platform integrates web development, database management, rule-based recommendation techniques, natural language processing, and retrieval-augmented conversational assistance.

## Author

**Developed by:** Manikandan Lakshmanan

**Project:** SchemeSync – AI-Powered Student Scholarship and Government Scheme Guidance System

**Repository:** [GitHub – SchemeSync](https://github.com/Manikandan23-tech/SchemeSync-)