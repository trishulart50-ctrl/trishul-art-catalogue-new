TRISHUL ART CATALOGUE

Features: public customer catalogue, categories, multiple PDF upload, online PDF preview, PDF download, search, admin login.

Local test:
1. Install Python.
2. In this folder run: pip install -r requirements.txt
3. Run: python app.py
4. Open: http://127.0.0.1:5000

Admin URL: /admin/login
Default password: ChangeMe123!
Live website par ADMIN_PASSWORD aur SECRET_KEY environment variables zaroor set karein.

Hosting note: GitHub code store karta hai; live website ke liye hosting chahiye. Uploaded PDFs aur database ko permanent rakhne ke liye hosting par persistent disk/storage configure karein. DATA_DIR ko persistent disk path par set karein (example /var/data). Apne PDFs ka backup rakhein. Is project ko live karne se pehle hosting par test karein.
