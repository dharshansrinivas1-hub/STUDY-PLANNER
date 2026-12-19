
# 📚 Smart Study Planner

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)

## 📖 Project Overview

Smart Study Planner is a web-based academic productivity
and study management system designed to help students
organize their studies, track academic progress, manage
daily tasks and improve productivity.

The application combines personalized study planning,
performance analytics, gamification and intelligent
recommendations to provide an interactive learning
management experience.

## 🎯 Objectives

- Improve student productivity and time management.
- Track academic progress and study goals.
- Encourage consistent study habits.
- Provide personalized study recommendations.
- Analyze academic performance and study patterns.

## ✨ Key Features

- User Registration and Login
- Personalized Study Dashboard
- Subject Management
- Study Goal Management
- Study Progress Tracking
- Interactive Calendar
- Daily Task Management
- Study Streak Tracking
- Mood Tracking and Analysis
- Gamification and Achievement Badges
- Rule-Based Study Recommendations
- Performance Analytics
- PDF, Excel and CSV Report Exports

## 🛠️ Technology Stack

| Component | Technology |
|-----------|------------|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Template Engine | Jinja2 |
| Database Connectivity | MySQL Connector |
| Architecture | Client-Server |

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Student] --> B[Web Interface]
    B --> C[Flask Backend]
    C --> D[Authentication]
    C --> E[Study Management]
    C --> F[Task Management]
    C --> G[Performance Analytics]
    C --> H[Recommendation System]
    C --> I[Gamification]
    D --> J[(MySQL Database)]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.x
- MySQL Server
- pip
- Git

### Step 1: Clone the Repository

```bash
git clone https://github.com/dharshansrinivas1-hub/STUDY-PLANNER.git
cd Smart-Study-Planner
```

### Step 2: Create a Virtual Environment

```bash
python3 -m venv .venv
```

For macOS and Linux:

```bash
source .venv/bin/activate
```

For Windows:

```bash
.venv\Scripts\activate
```

### Step 3: Install Dependencies

Install Flask, MySQL Connector and the additional
dependencies required by the application.

### Step 4: Configure the Database

- Start MySQL Server.
- Create the study_planner database.
- Create the required database tables.
- Configure your local database connection.
- Keep database credentials private.

### Step 5: Run the Application

```bash
python app.py
```

Open the application in your browser:

http://127.0.0.1:5000

## 📊 Applications

- Academic planning
- Student productivity management
- Examination preparation
- Personal study management
- Academic performance monitoring
- Habit and goal tracking

## 🚀 Future Enhancements

- Machine learning-based study recommendations
- AI-powered personalized study assistant
- Automated study timetable generation
- Predictive academic performance analysis
- Email and mobile notifications
- Mobile application development
- Cloud deployment
- Integration with Google Calendar
- Enhanced authentication and password security

## 🔐 Security Considerations

This project is developed for educational purposes.
Production deployment requires secure password hashing,
environment-based credentials, input validation and
appropriate session security.

## 👨‍💻 Author

**Darshan S**

Master of Computer Applications (MCA)  
Bangalore Institute of Technology, Bengaluru

## 📄 Project Purpose

Developed as an academic project to demonstrate
full-stack web development, database management,
performance analytics and student productivity solutions.

---

⭐ If you find this project useful, consider giving
the repository a star!
