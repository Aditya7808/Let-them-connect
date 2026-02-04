# Invite Automator 🤖
> **Automate your LinkedIn connections intelligently after every event.**

![Landing Page](screenshots/landing.png)

## 🌟 Features

Invite Automator is a full-stack automated networking tool that helps professionals connect with event attendees efficiently.

-   **📄 Smart Parsing**: Extracts contacts from PDF/CSV attendee lists.
-   **🔍 Intelligent Matching**: Finds LinkedIn profiles automatically using web search.
-   **⚡ Priority Queue**: Sorts leads by title (e.g., CEO, Founder first).
-   **🤖 Browser Automation**: Uses Playwright to send connection requests in the background.
-   **📊 Real-time Dashboard**: Track your sent invites and acceptance rates.

## 📸 Screenshots

### Dashboard
Real-time tracking of your connection queue.
![Dashboard](screenshots/dashboard.png)

### Upload Interface
Drag-and-drop your attendee list to get started.
![Upload](screenshots/upload.png)

## 📂 Documentation

-   [**User Guide**](USER_GUIDE.md): How to install and run the project.
-   [**Project Specification**](PROJECT_SPEC.md): Deep dive into architecture and workflow.

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- Redis

### Installation

1.  **Backend**
    ```bash
    cd backend
    pip install -r requirements.txt
    playwright install chromium
    python main.py
    ```

2.  **Frontend**
    ```bash
    cd frontend
    npm install
    npm run dev
    ```

3.  **Redis**
    - Ensure `redis-server` is running.

## 🛡️ Safety Note
This tool runs **locally** on your machine. Your LinkedIn credentials and cookies are stored securely on your own device and are never sent to any cloud server.

---
*Built for efficient networking.*
