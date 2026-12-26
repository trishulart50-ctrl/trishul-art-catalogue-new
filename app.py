import os, sqlite3, uuid
from pathlib import Path
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory, abort
from werkzeug.utils import secure_filename

BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('DATA_DIR', str(BASE)))
PDF_DIR=DATA/'uploads'/'pdfs'; COVER_DIR=DATA/'uploads'/'covers'; DB=DATA/'catalogue.db'
app=Flask(__name__); app.secret_key=os.environ.get('SECRET_KEY','change-this-secret-key')
app.config['MAX_CONTENT_LENGTH']=500*1024*1024
ADMIN_PASSWORD=os.environ.get('ADMIN_PASSWORD','ChangeMe123!')
for d in (DATA,PDF_DIR,COVER_DIR): d.mkdir(parents=True,exist_ok=True)
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
 with db() as c:
  c.execute('CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,description TEXT DEFAULT "",cover TEXT DEFAULT "")')
  c.execute('CREATE TABLE IF NOT EXISTS pdfs(id INTEGER PRIMARY KEY,category_id INTEGER NOT NULL,title TEXT NOT NULL,filename TEXT NOT NULL,FOREIGN KEY(category_id) REFERENCES categories(id))')
def admin(fn):
 @wraps(fn)
 def w(*a,**k):
  if not session.get('admin'): return redirect(url_for('login',next=request.path))
  return fn(*a,**k)
 return w
def ok(n,ext): return '.' in n and n.rsplit('.',1)[1].lower() in ext
@app.context_processor
def inject(): return {'brand':'TRISHUL ART'}
@app.route('/')
def home():
 q=request.args.get('q','').strip()
 with db() as c:
  cats=c.execute('''SELECT c.*,COUNT(p.id) total,
   (SELECT filename FROM pdfs WHERE category_id=c.id ORDER BY id LIMIT 1) first_pdf
   FROM categories c LEFT JOIN pdfs p ON p.category_id=c.id
   WHERE (?="" OR c.name LIKE ?) GROUP BY c.id ORDER BY c.name''',(q,'%'+q+'%')).fetchall()
  latest=c.execute('SELECT p.*,c.name category FROM pdfs p JOIN categories c ON c.id=p.category_id WHERE (?="" OR p.title LIKE ? OR c.name LIKE ?) ORDER BY p.id DESC LIMIT 12',(q,'%'+q+'%','%'+q+'%')).fetchall()
 return render_template('home.html',cats=cats,latest=latest,q=q)
@app.route('/category/<int:cid>')
def category(cid):
 with db() as c:
  cat=c.execute('SELECT * FROM categories WHERE id=?',(cid,)).fetchone()
  if not cat: abort(404)
  q=request.args.get('q','').strip(); pdfs=c.execute('SELECT * FROM pdfs WHERE category_id=? AND (?="" OR title LIKE ?) ORDER BY title',(cid,q,'%'+q+'%')).fetchall()
 return render_template('category.html',cat=cat,pdfs=pdfs,q=q)
@app.route('/view/<int:pid>')
def view(pid):
 with db() as c: item=c.execute('SELECT p.*,c.name category FROM pdfs p JOIN categories c ON c.id=p.category_id WHERE p.id=?',(pid,)).fetchone()
 if not item: abort(404)
 return render_template('pdf.html',item=item)
@app.route('/files/<path:name>')
def file(name): return send_from_directory(PDF_DIR,name,mimetype='application/pdf')
@app.route('/download/<int:pid>')
def download(pid):
 with db() as c: p=c.execute('SELECT * FROM pdfs WHERE id=?',(pid,)).fetchone()
 if not p: abort(404)
 return send_from_directory(PDF_DIR,p['filename'],as_attachment=True,download_name=p['title']+'.pdf')
@app.route('/admin/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  if request.form.get('password','')==ADMIN_PASSWORD: session['admin']=True; return redirect(url_for('dashboard'))
  flash('Password galat hai.','error')
 return render_template('login.html')
@app.route('/admin/logout')
def logout(): session.clear(); return redirect(url_for('home'))
@app.route('/admin')
@admin
def dashboard():
 with db() as c:
  cats=c.execute('SELECT c.*,COUNT(p.id) total FROM categories c LEFT JOIN pdfs p ON p.category_id=c.id GROUP BY c.id ORDER BY c.name').fetchall()
  pdfs=c.execute('SELECT p.*,c.name category FROM pdfs p JOIN categories c ON c.id=p.category_id ORDER BY p.id DESC').fetchall()
 return render_template('admin.html',cats=cats,pdfs=pdfs)
@app.route('/admin/category/add',methods=['POST'])
@admin
def add_category():
 name=request.form.get('name','').strip(); desc=request.form.get('description','').strip(); cover=''; f=request.files.get('cover')
 if not name: flash('Category name zaroori hai.','error'); return redirect(url_for('dashboard'))
 if f and f.filename:
  if not ok(f.filename,{'png','jpg','jpeg','webp'}): flash('Cover PNG/JPG/WEBP hona chahiye.','error'); return redirect(url_for('dashboard'))
  cover=uuid.uuid4().hex+'_'+secure_filename(f.filename); f.save(COVER_DIR/cover)
 try:
  with db() as c: c.execute('INSERT INTO categories(name,description,cover) VALUES(?,?,?)',(name,desc,cover))
  flash('Category add ho gayi.','success')
 except sqlite3.IntegrityError: flash('Category pehle se hai.','error')
 return redirect(url_for('dashboard'))
@app.route('/admin/category/<int:cid>/upload',methods=['POST'])
@admin
def upload(cid):
 with db() as c:
  if not c.execute('SELECT id FROM categories WHERE id=?',(cid,)).fetchone(): abort(404)
 saved=0
 for f in request.files.getlist('pdfs'):
  if not f or not f.filename: continue
  if not ok(f.filename,{'pdf'}): flash(f'{f.filename}: sirf PDF upload karein.','error'); continue
  name=uuid.uuid4().hex+'_'+secure_filename(f.filename); f.save(PDF_DIR/name); title=Path(f.filename).stem.replace('_',' ').replace('-',' ')
  with db() as c: c.execute('INSERT INTO pdfs(category_id,title,filename) VALUES(?,?,?)',(cid,title,name))
  saved+=1
 if saved: flash(f'{saved} PDF upload ho gayi.','success')
 return redirect(url_for('dashboard'))
@app.route('/admin/pdf/<int:pid>/delete',methods=['POST'])
@admin
def del_pdf(pid):
 with db() as c:
  p=c.execute('SELECT * FROM pdfs WHERE id=?',(pid,)).fetchone()
  if p: (PDF_DIR/p['filename']).unlink(missing_ok=True); c.execute('DELETE FROM pdfs WHERE id=?',(pid,))
 flash('PDF delete ho gayi.','success'); return redirect(url_for('dashboard'))
@app.route('/admin/category/<int:cid>/delete',methods=['POST'])
@admin
def del_cat(cid):
 with db() as c:
  for p in c.execute('SELECT filename FROM pdfs WHERE category_id=?',(cid,)).fetchall(): (PDF_DIR/p['filename']).unlink(missing_ok=True)
  c.execute('DELETE FROM pdfs WHERE category_id=?',(cid,)); c.execute('DELETE FROM categories WHERE id=?',(cid,))
 flash('Category aur PDFs delete ho gayi.','success'); return redirect(url_for('dashboard'))
@app.errorhandler(413)
def too_big(e): return 'File size upload limit se badi hai.',413
init_db()
if __name__=='__main__': app.run(debug=True)
