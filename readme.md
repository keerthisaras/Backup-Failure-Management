# AgentAssist – AI-Enhanced Device Monitoring & Ticketing System

AgentAssist is a **Streamlit-based dashboard** for monitoring devices, simulating failures, and managing tickets.  
It integrates with **AI (OpenAI LLMs)** to **predict failure reasons, assess severity, and automate ticket handling**.

---

## 🚀 Features

- 📊 **Dashboard Overview**
  - Total devices
  - Active vs Resolved tickets
  - Failures logged
  - Severity distribution & failure distribution charts  

- 🖥️ **Device Management**
  - Add new devices manually  
  - Search, filter by status (Healthy, Failed, In Progress, etc.)  
  - Trigger device failures manually or automatically (every 5 minutes)  

- 🎫 **Ticketing System**
  - Automatic ticket creation on device failure  
  - Prevents duplicate tickets for the same failure reason  
  - Links multiple devices to a single ticket when applicable  
  - Update ticket status: **Open → In Progress → Resolved/Closed**  
  - Device status updates automatically when ticket is resolved  

- 🤖 **AI-Powered Insights**
  - Predicts **failure reason** (e.g., Disk Full, Network Error, Timeout)  
  - Suggests **severity** (High, Medium, Low) based on context  
  - Helps decide whether to create a **new ticket** or update an existing one  

---

## Requirements
- Python 3.9+
- See `requirements.txt` for all dependencies
---

## 🔧 Installation

1. Clone this repo:
   ```bash
   git clone https://github.com/your-repo/agentassist.git
   cd agentassist

2. Create and activate a virtual environment
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate   # Mac/Linux
    .venv\Scripts\activate      # Windows

3. Install dependencies
    ```bash
    pip install -r requirements.txt
   
4. Initialize the database (if not already created):
    ```bash
    python init_db.py
   
5. Run the app:
   ```bash
    streamlit run agentAssist.py
   
## 🔑 Setting up OpenAI API Key  

To enable AI-powered predictions in **AgentAssist**, you need an OpenAI API key.  

1. **Get your API key**  
   - Go to [OpenAI API Keys](https://platform.openai.com/account/api-keys).  
   - Click **Create new secret key** and copy it (it starts with `sk-...`).  

2. **Set the API key in your environment**  
   - On **Mac/Linux (bash/zsh):**  
     ```bash
     export OPENAI_API_KEY="sk-yourkeyhere"
     ```
   - On **Windows (PowerShell):**  
     ```powershell
     setx OPENAI_API_KEY "sk-yourkeyhere"
     ```
   - Or create a `.env` file in your project root:  
     ```
     OPENAI_API_KEY=sk-yourkeyhere
     ```

3. **Verify the key**  
   Run a quick test in Python:
   ```python
   from openai import OpenAI
   import os

   client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

   response = client.chat.completions.create(
       model="gpt-4o-mini",
       messages=[{"role": "user", "content": "Hello from AgentAssist!"}]
   )
   print(response.choices[0].message.content)

## 🧠 How AI is Used in AgentAssist

1. Failure Prediction
    When a device fails, AI analyzes the device name and notes to predict:
   - Most likely failure reason (Disk Full, Network Error, Auth Failure, Timeout).
   - Suggested severity level (Low, Medium, High).
2. Ticket Automation
   - AI decides whether to create a new ticket or update an existing one.
   - Links multiple failing devices to a single ticket if the cause is the same.
3. Decision Support
   - Helps prioritize critical failures.
   - Suggests escalation vs routine resolution.

## 📂 Project Structure

    agentassist/
    │── app.py              # Main Streamlit application
    │── data/
    │   ├── setup_db.py     # Initializes the SQLite database
    │   ├── insert_failureTicket.py # Helper for seeding test failures
    │── devices.db          # SQLite database (auto-created)
    │── requirements.txt    # Python dependencies
    │── README.md           # Project documentation

## ✅ Usage
- Open Dashboard → View summary metrics and charts
- Open All Devices → Add/search/filter devices, trigger manual failures
- Open Ticketing → Manage tickets, update status, auto-sync with device states
## 📌 Example Workflow
1. Add a device in All Devices.
2. Wait for auto-fail (every 5 minutes) OR trigger a manual failure.
3. A ticket is created (or updated if a similar one exists).
4. Change ticket status in Ticketing.
5. When resolved, the linked devices are automatically marked Recovered.

### 🛠️ Tech Stack
- Streamlit – UI framework
- SQLite – Lightweight database
- Plotly – Visualizations
- OpenAI GPT – AI reasoning and predictions