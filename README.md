# 🌍 TruthLens — AI-Powered Fact-Checking Platform

**From information to evidence. Explore the truth.**

TruthLens is an AI-assisted fact-checking platform developed for the **Nuit de l'Info 2026** challenge, *« Info ou intox ? »*, proposed by A2TS.

It helps users evaluate the reliability of information by identifying factual claims, retrieving relevant evidence, comparing sources and generating transparent explanations.

Unlike a conventional fact-checking chatbot, TruthLens combines a structured AI-assisted analysis pipeline with an immersive, interactive 3D exploration experience.

## 🚀 Live Application

**Website:** `ADD_YOUR_DEPLOYED_WEBSITE_URL_HERE`

**Backend API:** `ADD_YOUR_PUBLIC_BACKEND_URL_HERE`

> The application must be publicly deployed before the jury can test it. Replace these placeholders with the actual working URLs.

## ✨ Main Features

- **Multilingual analysis:** English, French and Modern Standard Arabic.
- **Factual claim extraction:** Identifies checkable statements within submitted text.
- **Context enrichment:** Recognizes entities, dates, quantities and relationships.
- **Thematic classification:** Connects claims to relevant subject categories.
- **Evidence retrieval:** Searches for relevant external information and sources.
- **Evidence comparison:** Identifies supporting, contradicting and insufficient evidence.
- **Multi-factor scoring:** Evaluates the strength of available evidence.
- **AI-assisted explanations:** Produces understandable explanations with deterministic fallback.
- **Uncertainty awareness:** Avoids treating missing evidence as proof of falsity.
- **Interactive 3D exploration:** Uses a virtual globe and category-based environments to visualize the investigation.

## 🌌 Interactive Exploration

TruthLens transforms fact-checking into an immersive exploration journey.

Depending on the categories identified in the submitted information, the application can navigate through thematic environments:

| Category | Environment |
|---|---|
| Literature | Virtual library |
| Marine Biology | Underwater exploration |
| History | Historical expedition |
| Astronomy | Observatory |
| Aerospace | Space exploration |
| Gastronomy | Culinary environment |
| Science | Research laboratory |
| Technology | Digital network |
| Geography | Earth exploration |
| Miscellaneous | Solar system |

Multi-category information can trigger sequential exploration between environments.

The visual journey is designed to make the investigation engaging. It does not determine the factual assessment.

## 🧠 How It Works

TruthLens uses a structured analysis pipeline:

1. **Text preprocessing:** Normalizes the submitted text and detects its language.
2. **Claim extraction:** Identifies factual statements and preserves their original text and positions.
3. **Context enrichment:** Extracts entities, dates, quantities and contextual relationships.
4. **Category classification:** Identifies relevant thematic domains.
5. **Evidence retrieval:** Generates search queries and collects candidate sources.
6. **Evidence comparison:** Examines whether retrieved information supports or contradicts each claim.
7. **Evidence scoring:** Applies a multi-factor method to assess the available evidence.
8. **Explanation generation:** Produces transparent summaries, limitations and references.

### Understanding the Results

TruthLens distinguishes between:

- Supporting evidence.
- Contradicting evidence.
- Mixed evidence.
- Insufficient evidence.

The resulting score represents the strength of available evidence, not a calibrated probability that a claim is true.

## 🛠️ Technology Stack

### Frontend
- React
- JavaScript
- Three.js
- CSS

### Backend
- Python
- FastAPI
- Pydantic
- Pytest

### AI and Information Retrieval
- GLM-5.3-Flash integration for AI-assisted explanations.
- Tavily integration for external evidence retrieval.
- Rule-based and structured NLP processing.
- Multi-factor evidence scoring.

## 🎬 Demonstration

The challenge requires at least three demonstration cases.

1. **Reliable information:** An assertion supported by credible, traceable evidence.
2. **Misleading information:** An assertion contradicted or materially misrepresented by evidence.
3. **Difficult to verify:** An assertion for which available evidence is insufficient to reach a reliable conclusion.

**Demonstration video:** `ADD_PUBLIC_DEMONSTRATION_LINK_HERE`

The application also includes example cases accessible through its demonstration interface.

> Live source retrieval requires the relevant provider configuration. Curated offline examples must be distinguished from live search results.

## 📊 Testing

Latest reported automated test results:

- Backend: 213 tests passed.
- Frontend: 33 tests passed.
- Production frontend build: successful.

These results correspond to the reported development validation and should be re-run against the final published version.

## 📖 Project Presentation

**Presentation:** `ADD_PUBLIC_PRESENTATION_LINK_HERE`

## ⚙️ Local Installation

### Prerequisites
- Python 3.11+
- Node.js and npm
- Git

### Backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment and install dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables using the provided `.env.example` template.

Start the API:

```bash
uvicorn app.main:app --reload
```

The API will be available at:

`http://localhost:8000`

### Frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local development URL printed by Vite.

## 🔐 Configuration and Security

API credentials must be configured through environment variables.

Never commit `.env` files, API keys, passwords or private credentials.

Use the provided `.env.example` files as configuration templates.

## ⚠️ Limitations

TruthLens is an AI-assisted research tool, not an absolute authority on truth.

Its results may be limited by:

- Search engine coverage and availability.
- Incomplete or inaccessible sources.
- Approximate source independence.
- Complex or ambiguous factual statements.
- Differences in language support.
- Limitations of automated evidence comparison.
- Possible errors in AI-generated explanations.

A lack of evidence does not establish that a statement is false. Users should inspect the original sources and exercise critical judgment.

## 🎯 Project Objective

TruthLens aims to make information verification more transparent, accessible and engaging by combining artificial intelligence, evidence-based reasoning and immersive visualization.

**Investigate. Explore. Question. Understand.**

---

Developed for **Nuit de l'Info 2026**.

