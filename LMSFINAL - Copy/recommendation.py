import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from joblib import Parallel, delayed
import warnings
warnings.filterwarnings('ignore')

def get_dataframes_from_db(db, User, Book, Loan, Genre):
    genre_columns = [
        "Fiction", "Non_Fiction", "Science", "Technology", "History", 
        "Literature", "Mathematics", "Engineering", "Business", "Arts",
        "Philosophy", "Psychology", "Medicine", "Law", "Education"
    ]
    # Books DataFrame
    books = Book.query.all()
    books_data = []
    for book in books:
        row = {
            "Book_Title": book.title,
            "Author": book.author,
            "Book_ID": book.book_id,
            "Cover": book.cover_image if hasattr(book, 'cover_image') else ''
        }
        for col in genre_columns:
            row[col] = 1 if (book.genre and book.genre.name == col) else 0
        books_data.append(row)
    books_df = pd.DataFrame(books_data)
    if not books_df.empty:
        books_df['combined_genres'] = books_df[genre_columns].apply(
            lambda row: ' '.join(row.index[row == 1]), axis=1
        )
    else:
        books_df['combined_genres'] = ''

    # Users DataFrame
    users = User.query.all()
    user_data = []
    for user in users:
        loans = Loan.query.filter_by(user_id=user.user_id).all()
        borrowed_books = ', '.join([loan.copy.book.title for loan in loans if loan.copy and loan.copy.book])
        user_data.append({
            "User_ID": user.user_id,
            "Academic_Level": getattr(user, 'academic_level', ''),
            "Department": getattr(user, 'department', ''),
            "Year_of_Study": getattr(user, 'year_of_study', ''),
            "User_Type": getattr(user, 'user_type', ''),
            "Reading_Frequency": '',  # Add if available
            "Borrowed_Books": borrowed_books
        })
    users_df = pd.DataFrame(user_data)
    return users_df, books_df

def quick_recommend(user_profile, users_df, books_df, top_n=5):
    genre_columns = [
        "Fiction", "Non_Fiction", "Science", "Technology", "History", 
        "Literature", "Mathematics", "Engineering", "Business", "Arts",
        "Philosophy", "Psychology", "Medicine", "Law", "Education"
    ]
    users_df = users_df.copy()
    books_df = books_df.copy()
    for col in genre_columns:
        if col not in books_df.columns:
            books_df[col] = 0
    books_df[genre_columns] = books_df[genre_columns].apply(pd.to_numeric, errors='coerce').fillna(0).astype(int)
    if 'combined_genres' not in books_df.columns:
        books_df['combined_genres'] = books_df[genre_columns].apply(
            lambda row: ' '.join(row.index[row == 1]), axis=1
        )
    users_df = users_df.merge(
        books_df[['Book_Title', 'Author', 'combined_genres'] + genre_columns],
        left_on='Borrowed_Books', 
        right_on='Book_Title', 
        how='left'
    )
    users_df.fillna("", inplace=True)
    users_df = users_df.groupby([
        'User_ID', 'Academic_Level', 'Department', 'Year_of_Study', 
        'User_Type', 'Reading_Frequency'
    ]).agg({
        'Borrowed_Books': lambda x: ', '.join(str(v) for v in x if str(v) != ''),
        'Author': lambda x: ', '.join(str(v) for v in x if str(v) != ''),
        'combined_genres': lambda x: ' '.join(str(v) for v in x if str(v) != ''),
        **{col: 'max' for col in genre_columns}
    }).reset_index()
    users_df['combined_features'] = (
        users_df['Borrowed_Books'].astype(str) + " " + 
        users_df['Author'].astype(str) + " " +
        users_df['Department'].astype(str) + " " + 
        users_df['Academic_Level'].astype(str) + " " +
        users_df['Year_of_Study'].astype(str) + " " + 
        users_df['User_Type'].astype(str) + " " + 
        users_df['Reading_Frequency'].astype(str) + " " + 
        users_df['combined_genres'].astype(str)
    )
    tf = TfidfVectorizer(
        stop_words='english', 
        use_idf=False, 
        max_features=5000,
        lowercase=True,
        ngram_range=(1, 2)
    )
    tf_matrix_train = tf.fit_transform(users_df['combined_features'])
    weights = {
        'Borrowed_Books': 8,
        'Author': 6,
        'combined_genres': 7,
        'Department': 4,
        'Academic_Level': 3,
        'Year_of_Study': 2,
        'User_Type': 2,
        'Reading_Frequency': 3
    }
    feature_names = tf.get_feature_names_out()
    weight_vector = np.ones(len(feature_names))
    for i, feature in enumerate(feature_names):
        feature_lower = feature.lower()
        borrowed_words = set()
        for books in users_df['Borrowed_Books'].dropna():
            borrowed_words.update(str(books).lower().split())
        if any(word in feature_lower for word in borrowed_words):
            weight_vector[i] = weights['Borrowed_Books']
            continue
        author_words = set()
        for authors in users_df['Author'].dropna():
            author_words.update(str(authors).lower().split())
        if any(word in feature_lower for word in author_words):
            weight_vector[i] = weights['Author']
            continue
        genre_words = set()
        for genres in users_df['combined_genres'].dropna():
            genre_words.update(str(genres).lower().split())
        if any(word in feature_lower for word in genre_words):
            weight_vector[i] = weights['combined_genres']
            continue
        dept_words = set(str(dept).lower() for dept in users_df['Department'].unique() if pd.notna(dept))
        if any(word in feature_lower for word in dept_words):
            weight_vector[i] = weights['Department']
            continue
        level_words = set(str(level).lower() for level in users_df['Academic_Level'].unique() if pd.notna(level))
        if any(word in feature_lower for word in level_words):
            weight_vector[i] = weights['Academic_Level']
            continue
        year_words = set(str(year) for year in users_df['Year_of_Study'].unique() if pd.notna(year))
        if any(str(word) in feature for word in year_words):
            weight_vector[i] = weights['Year_of_Study']
            continue
        type_words = set(str(utype).lower() for utype in users_df['User_Type'].unique() if pd.notna(utype))
        if any(word in feature_lower for word in type_words):
            weight_vector[i] = weights['User_Type']
            continue
        freq_words = set(str(freq).lower() for freq in users_df['Reading_Frequency'].unique() if pd.notna(freq))
        if any(word in feature_lower for word in freq_words):
            weight_vector[i] = weights['Reading_Frequency']
    weighted_tfidf_matrix_train = tf_matrix_train.multiply(weight_vector).toarray()
    # Build new user feature string
    new_user_features = (
        user_profile.get('Borrowed_Books', '') + " " +
        user_profile.get('Academic_Level', '') + " " +
        user_profile.get('Department', '') + " " +
        user_profile.get('Year_of_Study', '') + " " +
        user_profile.get('User_Type', '') + " " +
        user_profile.get('Reading_Frequency', '')
    )
    new_user_tf = tf.transform([new_user_features])
    weighted_new_user_tf = new_user_tf.multiply(weight_vector).toarray()
    sim_scores = cosine_similarity(weighted_new_user_tf, weighted_tfidf_matrix_train).flatten()
    most_similar_users_indices = sim_scores.argsort()[-top_n*3:][::-1]
    book_scores = {}
    for user_idx in most_similar_users_indices:
        if user_idx < len(users_df):
            user_row = users_df.iloc[user_idx]
            user_books = str(user_row['Borrowed_Books']).split(", ")
            similarity = sim_scores[user_idx]
            for book in user_books:
                if book and book != 'nan' and book not in book_scores:
                    book_scores[book] = similarity
    sorted_books = sorted(book_scores.keys(), key=book_scores.get, reverse=True)
    # Get book details for dashboard
    recommended = []
    for title in sorted_books[:top_n]:
        book_row = books_df[books_df['Book_Title'] == title]
        if not book_row.empty:
            book = book_row.iloc[0]
            recommended.append({
                'title': book['Book_Title'],
                'author': book['Author'],
                'cover': book['Cover'],
                'id': book['Book_ID']
            })
    return recommended