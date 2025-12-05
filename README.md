# ERP Agent - Business Process Generator

A full-stack application that generates ERP business processes, test cases, and workflows using AI. The system analyzes business prompts, detects industries, generates Standard Business Processes (SBPs), and creates comprehensive test cases.

## Architecture

- **Backend**: FastAPI (Python) - REST API endpoints
- **Frontend**: React with Vite - Modern UI with step-by-step workflow
- **AI**: LangChain with OpenAI GPT-4

## Project Structure

```
.
├── agentic.py          # Core business logic and LLM orchestration
├── main.py            # FastAPI backend server
├── requirements.txt   # Python dependencies
├── frontend/         # React frontend application
│   ├── src/
│   │   ├── components/    # React components for each workflow step
│   │   ├── services/      # API service layer
│   │   └── App.jsx        # Main React app
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## Workflow

The application follows a 5-step workflow:

1. **Input**: User enters business prompt, ERP vendor, and max SBPs
2. **Industry Detection**: AI detects the industry from the prompt
3. **SBP Generation**: Generates Standard Business Processes based on industry and ERP vendor
4. **Questions (Optional)**: Generates clarifying questions to improve test case quality
5. **Test Cases**: Generates comprehensive end-to-end test cases for selected SBPs

## Setup Instructions

### Prerequisites

- Python 3.8+
- Node.js 16+
- OpenAI API Key

### Backend Setup

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Set your OpenAI API key:
```bash
# Windows
set OPENAI_API_KEY=your_api_key_here

# Linux/Mac
export OPENAI_API_KEY=your_api_key_here
```

3. Run the FastAPI server:
```bash
python main.py
```

Or using uvicorn directly:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

API documentation (Swagger UI): `http://localhost:8000/docs`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## API Endpoints

### 1. Detect Industry
- **POST** `/api/detect-industry`
- **Body**: `{ "high_level_prompt": "..." }`
- **Returns**: Industry detection results with confidence, keywords, assumptions

### 2. Generate SBPs
- **POST** `/api/generate-sbps`
- **Body**: `{ "high_level_prompt": "...", "erp_vendor": "SAP", "max_sbps": 6, "industry_json": {...} }`
- **Returns**: List of Standard Business Processes

### 3. Generate Questions
- **POST** `/api/generate-questions`
- **Body**: `{ "high_level_prompt": "...", "selected_sbp_ids": [...], "all_sbps": [...], "industry_json": {...} }`
- **Returns**: List of clarifying questions

### 4. Generate Test Cases
- **POST** `/api/generate-testcases`
- **Body**: `{ "high_level_prompt": "...", "selected_sbps": [...], "answers_to_questions": {...}, "industry_json": {...}, "erp_vendor": "SAP" }`
- **Returns**: List of test cases

### 5. Full Workflow (All-in-one)
- **POST** `/api/full-workflow`
- **Body**: `{ "high_level_prompt": "...", "erp_vendor": "SAP", "max_sbps": 6, "selected_sbp_ids": [...], "answers_to_questions": {...} }`
- **Returns**: Complete workflow results (industry, SBPs, questions, test cases)

## Usage Example

1. Start the backend server (port 8000)
2. Start the frontend dev server (port 3000)
3. Open `http://localhost:3000` in your browser
4. Follow the step-by-step wizard:
   - Enter your business prompt
   - Review industry detection results
   - Select SBPs you want to test
   - Optionally answer clarifying questions
   - View generated test cases

## Configuration

### Backend Configuration

Edit `agentic.py` to change:
- `MODEL_NAME`: Default is "gpt-4"
- `DEFAULT_TEMPERATURE`: Default is 0.0

### Frontend Configuration

Edit `frontend/vite.config.js` to change:
- API proxy settings
- Development server port

## Features

- ✅ Step-by-step workflow wizard
- ✅ Industry detection with NAICS codes
- ✅ ERP vendor-specific SBP generation
- ✅ Interactive SBP selection
- ✅ Optional clarifying questions
- ✅ Comprehensive test case generation
- ✅ Modern, responsive UI
- ✅ Error handling and loading states
- ✅ RESTful API with OpenAPI documentation

## Troubleshooting

### Backend Issues

- **OpenAI API Key Error**: Make sure `OPENAI_API_KEY` environment variable is set
- **Import Errors**: Ensure all dependencies are installed: `pip install -r requirements.txt`
- **Port Already in Use**: Change the port in `main.py` or use `--port` flag with uvicorn

### Frontend Issues

- **API Connection Error**: Ensure backend is running on port 8000
- **CORS Errors**: Check that CORS middleware is configured in `main.py`
- **Build Errors**: Clear `node_modules` and reinstall: `rm -rf node_modules && npm install`

## License

This project is provided as-is for educational and development purposes.

