# CedarTech AI Agent
### Intelligent CPaaS Sales Assistant

An AI-powered conversational sales assistant designed for a simulated Communications Platform as a Service (CPaaS) company. The agent helps users explore CPaaS products and WhatsApp business solutions through intelligent conversations, leveraging Large Language Models (LLMs) and Retrieval-Augmented Generation (RAG).

Built with Python and Google's Gemini API, the project demonstrates practical applications of Agentic AI, knowledge retrieval, conversational interfaces, and automated evaluation.

---

## Project Overview

CedarTech AI Agent aims to simulate an intelligent sales assistant capable of understanding customer requests, providing relevant product information, and supporting product discovery within a CPaaS business environment.

The system integrates an LLM-powered agent with a knowledge base to generate contextually relevant responses and provide an interactive customer experience.

It also includes testing, evaluation, and simulated operational scenarios to assess the agent's behavior and reliability.

## Key Features

- **AI-Powered Conversations:** Uses Google's Gemini API to understand user queries and generate relevant responses.
- **CPaaS Product Assistance:** Supports product discovery and customer inquiries related to CPaaS and WhatsApp business solutions.
- **Retrieval-Augmented Generation (RAG):** Uses knowledge retrieval to provide responses grounded in available project information.
- **Interactive Web Interface:** Provides a user-friendly interface through Streamlit.
- **Administration Interface:** Supports demonstration and management of simulated operational scenarios.
- **Monitoring and Evaluation:** Includes evaluation workflows and performance monitoring.
- **Automated Testing:** Uses Pytest to validate system functionality.
- **Scenario-Based Evaluation:** Evaluates agent behavior across different test scenarios, including simulated operational conditions.

## Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| LLM | Google Gemini API (Gemini 3.1 Flash-Lite) |
| AI Architecture | Agentic AI, RAG |
| Web Interface | Streamlit |
| Testing | Pytest |
| Knowledge Retrieval | Vector-based retrieval components |
| Development Tools | Git, GitHub |

## System Architecture

The application follows a modular architecture consisting of several components:

1. **User Interface:** Streamlit provides the interface through which users interact with the AI assistant.
2. **AI Agent:** Processes user requests and coordinates the conversational workflow.
3. **LLM Integration:** Google's Gemini API provides language understanding and response generation.
4. **Knowledge Retrieval:** Retrieves relevant information from the available knowledge base to support grounded responses.
5. **Administration and Simulation:** Provides mechanisms for simulating operational scenarios.
6. **Evaluation and Testing:** Validates agent behavior through automated tests and predefined evaluation scenarios.

## Project Structure

```text
CedarTech_AI_Agent/
│
├── agent.py
├── app.py
├── api.py
├── database.py
├── rag.py
│
├── tests/
├── evaluation/
├── knowledge_base/
├── data/
│
├── admin_ui.py
├── evaluation_ui.py
├── v2_ui.py
├── demo_administration.py
├── evaluate_agent.py
│
├── requirements.txt
├── README.md
├── .env.example
└── .gitignore
```

*Note: Adjust this tree to match the final files and folders you actually publish.*

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/CedarTech-AI-Agent.git
cd CedarTech-AI-Agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the environment

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file in the project root directory and add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Never commit your actual API key or `.env` file to GitHub.

## Running the Application

Launch the main Streamlit application:

```bash
python -m streamlit run app.py
```

Open the local URL provided by Streamlit, usually:

```text
http://localhost:8501
```

## Testing and Evaluation

The project includes automated tests and an evaluation pipeline designed to assess the agent's functionality and behavior.

### Run automated tests

```bash
python -m pytest tests/ -q
```

### Run the evaluation pipeline

```bash
python evaluate_agent.py
```

### Evaluation Results

The implemented evaluation pipeline successfully passed all **20 evaluation scenarios (T01–T20)** in the recorded evaluation run.

This demonstrates successful execution of the tested scenarios under the configured evaluation environment.

## Screenshots

Screenshots of the application, agent conversations, and evaluation results are included below.

### Main Application
<!-- Add your main application screenshot here -->

### AI Agent Conversation
<!-- Add your conversation screenshot here -->

### Evaluation Results
<!-- Add your evaluation results screenshot here -->

## Learning Outcomes

This project provided practical experience in:

- Designing and implementing LLM-powered AI agents.
- Integrating external LLM APIs into Python applications.
- Implementing Retrieval-Augmented Generation workflows.
- Building interactive AI applications using Streamlit.
- Developing automated testing and evaluation pipelines.
- Simulating operational scenarios to assess system behavior.
- Structuring modular AI software projects.

## Future Improvements

Potential extensions include:

- Enhancing conversational memory and context management.
- Improving retrieval accuracy and knowledge base coverage.
- Expanding evaluation scenarios.
- Integrating additional CPaaS capabilities.
- Deploying the application as a production-ready web service.

---

**Developed as an AI engineering project exploring practical applications of Agentic AI and intelligent customer interaction systems.**
