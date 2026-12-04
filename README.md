# TruthLens — AI-Powered Fact Checking

**TruthLens** is an AI-assisted fact-checking platform developed for the **Nuit de l'Info 2026** challenge, *« Info ou intox ? »*, proposed by A2TS.

Its goal is to help users evaluate the reliability of online information by extracting claims, gathering supporting and contradicting evidence, comparing sources, and explaining the results in an accessible way.

## 🌐 Live Demo

**Frontend:** https://truth-lens-indol-six.vercel.app

**Backend API:** Deployment in progress.

> The frontend is publicly deployed. Full analysis functionality will be available once the backend is deployed and connected.

## ✨ Features

- **Multilingual Analysis:** Supports English, French, and Modern Standard Arabic.
- **Claim Extraction:** Identifies factual claims from submitted text.
- **Evidence Retrieval:** Searches for relevant information and sources.
- **Evidence Comparison:** Examines supporting and contradicting evidence.
- **Reliability Assessment:** Uses multiple evidence factors to assess claims.
- **AI-Assisted Explanations:** Provides understandable explanations of findings.
- **Interactive 3D Experience:** Visualizes the investigation through immersive environments and an interactive globe.
- **Uncertainty Awareness:** Distinguishes between insufficient evidence and claims that can be assessed.

## 🧠 How It Works

TruthLens follows an investigation pipeline:

1. **Input:** The user submits a statement or article.
2. **Preprocessing:** The text is prepared for multilingual analysis.
3. **Claim Extraction:** Factual claims are identified.
4. **Context Enrichment:** Relevant entities and context are extracted.
5. **Evidence Retrieval:** Relevant sources are searched and collected.
6. **Evidence Comparison:** Retrieved information is examined for supporting and contradicting evidence.
7. **Scoring:** Evidence is evaluated using multiple factors.
8. **Explanation:** The system generates an explanation of the findings.

The 3D investigation journey provides a visual representation of the analysis. It does not determine the factual reliability of a claim.

## 🛠️ Technology Stack

**Frontend**
- React
- Vite
- Three.js

**Backend**
- Python
- FastAPI

**AI and Information Retrieval**
- Multilingual text processing
- Claim extraction
- External search integration
- Evidence scoring
- AI-assisted explanation generation

## 🚀 Running Locally

### Prerequisites

- Node.js and npm
- Python 3
- Git

### 1. Clone the repository

```bash
git clone https://github.com/balkiscain/TruthLens.git
cd TruthLens
```

### 2. Start the backend

```bash
cd backend
```

Create and activate a virtual environment, then install the dependencies:

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the API:

```bash
uvicorn app.main:app --reload --port 8000
```

### 3. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at:

`http://localhost:5173`

## 🔐 Environment Configuration

Some features require external API credentials.

Configure the required environment variables using the provided `.env.example` files. Never commit API keys or other secrets to the repository.

## 🎥 Project Demonstration

**Demo Video:** To be added.

## 📊 Project Presentation

**Presentation Slides:** To be added.

## ⚠️ Limitations

- Results depend on the availability and quality of retrieved sources.
- Insufficient evidence does not automatically mean that a claim is false.
- Evidence scores should not be interpreted as calibrated probabilities.
- AI-generated explanations may require human verification.

## 👥 Team

Developed for **Nuit de l'Info 2026**.

## 📄 License

Developed as part of the Nuit de l'Info 2026 competition.
