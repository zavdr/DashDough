# 🍕 dashdough — restaurant analytics dashboard

![python](https://img.shields.io/badge/python-3.11-blue)
![typescript](https://img.shields.io/badge/typescript-5.x-blue)
![react](https://img.shields.io/badge/react-18.x-61dafb)
![tailwind](https://img.shields.io/badge/tailwindcss-3.x-38bdf8)
![vite](https://img.shields.io/badge/vite-5.x-646cff)
![postgresql](https://img.shields.io/badge/postgresql-15.x-336791)
![status](https://img.shields.io/badge/status-in_progress-yellow)

a full-stack project for restaurant operations, designed to track sales, staff, and inventory in real time. dashdough integrates a react + vite + tailwind frontend with a fast python / flask backend and postgresql database.

---

## 🚀 highlights
✅ real-time sales + order tracking  
📊 kpis for revenue, top items, category breakdowns  
🛠 inventory + recipe management with auto-deductions  
👥 staff + shifts + rota planning  
📈 charts + tables for visual insights  
🌐 full etl pipeline loading from excel into postgres  

---

## 📁 dataset

- customers, items, ingredients, recipes, inventory  
- staff, shifts, rota  
- orders + addresses  
- all loaded through python etl scripts into postgres

---

## 🛠 architecture

1️⃣ **backend (python / flask / etl)**  
- postgres schema with customers, orders, items, staff, inventory  
- etl pipeline loads excel → database  
- rest api endpoints for frontend consumption  

2️⃣ **frontend (react + vite + tailwind)**  
- reusable components: chart, kpi card, datepicker, table, map  
- pages: orders, inventory, staff  
- responsive ui with tailwindcss  

---

## ⚙️ setup

1. clone repo  
   ```bash
   git clone https://github.com/zavdr/DashDough.git
   cd DashDough
2. setup backend
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate   # windows
   pip install -r requirements.txt
   python app.py
3. setup frontend
   ```bash
   cd frontend
   npm install
   npm run dev

---

## 📊 dashboard preview

- sales breakdown by category  
- total revenue & total items  
- staff shifts calendar  
- inventory usage + alerts  

---

## 🧩 tech stack

- **frontend**: react, vite, tailwindcss, typescript  
- **backend**: python, flask, pandas  
- **database**: postgresql  
- **etl**: excel → postgres pipeline  


