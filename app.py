from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_pymongo import PyMongo
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from bson.objectid import ObjectId
from datetime import datetime
from werkzeug.utils import secure_filename 
import os
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.config["MONGO_URI"] = os.getenv("MONGO_URI")
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
app.config['UPLOAD_FOLDER'] = 'static/uploads' 
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

mongo = PyMongo(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

class User(UserMixin):
    def __init__(self, user_doc):
        self.id = str(user_doc['_id'])
        self.username = user_doc['username']

@login_manager.user_loader
def load_user(user_id):
    user = mongo.db.users.find_one({"_id": ObjectId(user_id)})
    return User(user) if user else None

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        hashed_pw = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')
        if mongo.db.users.find_one({'username': request.form['username']}):
            flash('Username already exists')
            return redirect(url_for('signup'))
        mongo.db.users.insert_one({
            'username': request.form['username'],
            'email': request.form['email'],
            'password_hash': hashed_pw
        })
        flash('Account created! Login now.')
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = mongo.db.users.find_one({'username': request.form['username']})
        if user and bcrypt.check_password_hash(user['password_hash'], request.form['password']):
            login_user(User(user))
            return redirect(url_for('index'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/')
def index():
    posts = list(mongo.db.posts.find().sort('created_at', -1))
    return render_template('index.html', posts=posts)

@app.route('/post/<post_id>')
def post_detail(post_id):
    post = mongo.db.posts.find_one({'_id': ObjectId(post_id)})
    comments = list(mongo.db.comments.find({'post_id': post_id}).sort('created_at', 1))
    return render_template('post.html', post=post, comments=comments)

@app.route('/create', methods=['GET', 'POST'])
@login_required
def create_post():
    if request.method == 'POST':
        image_url = None
        if 'image' in request.files:
            file = request.files['image']
            if file.filename!= '' and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_url = 'uploads/' + filename

        mongo.db.posts.insert_one({
            'title': request.form['title'],
            'content': request.form['content'],
            'image_url': image_url,
            'author_id': current_user.id,
            'author_name': current_user.username,
            'created_at': datetime.utcnow()
        })
        return redirect(url_for('index'))
    return render_template('create_post.html')

@app.route('/api/posts/<post_id>', methods=['DELETE'])
@login_required
def delete_post(post_id):
    post = mongo.db.posts.find_one({'_id': ObjectId(post_id)})
    if post and post['author_id'] == current_user.id:
        mongo.db.posts.delete_one({'_id': ObjectId(post_id)})
        mongo.db.comments.delete_many({'post_id': post_id})
        return jsonify({'success': True})
    return jsonify({'success': False}), 403

@app.route('/api/posts/<post_id>/comments', methods=['POST'])
@login_required
def add_comment(post_id):
    mongo.db.comments.insert_one({
        'post_id': post_id,
        'user_id': current_user.id,
        'username': current_user.username,
        'text': request.form['text'],
        'created_at': datetime.utcnow()
    })
    return redirect(url_for('post_detail', post_id=post_id))

if __name__ == '__main__':
    app.run(debug=True)