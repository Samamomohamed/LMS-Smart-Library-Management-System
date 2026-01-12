#!/usr/bin/env python3
"""
Script to update book cover images in the database by matching them with available cover files.
"""

import os
import re
from app import app, db, Book

def normalize_title(title):
    """Normalize book title for matching with filename."""
    # Remove special characters and convert to lowercase
    normalized = re.sub(r'[^\w\s]', '', title.lower())
    # Replace spaces with underscores
    normalized = re.sub(r'\s+', '_', normalized)
    return normalized

def find_matching_cover(title, author, covers_dir):
    """Find a matching cover image for a book."""
    normalized_title = normalize_title(title)
    normalized_author = normalize_title(author)
    
    # List of available cover files
    cover_files = os.listdir(covers_dir)
    
    # Try to match by title
    for cover_file in cover_files:
        if cover_file.lower().startswith(normalized_title):
            return cover_file
    
    # Try to match by author
    for cover_file in cover_files:
        if normalized_author in cover_file.lower():
            return cover_file
    
    # Try partial title matches
    title_words = normalized_title.split('_')
    for cover_file in cover_files:
        cover_lower = cover_file.lower()
        if any(word in cover_lower for word in title_words if len(word) > 3):
            return cover_file
    
    return None

def update_book_covers():
    """Update book covers in the database."""
    covers_dir = os.path.join('static', 'uploads', 'covers')
    
    if not os.path.exists(covers_dir):
        print(f"Cover directory {covers_dir} does not exist!")
        return
    
    # Get all books from database
    with app.app_context():
        books = Book.query.all()
        
        updated_count = 0
        not_found_count = 0
        
        for book in books:
            if not book.cover_image or book.cover_image == 'None':
                # Try to find a matching cover
                matching_cover = find_matching_cover(book.title, book.author, covers_dir)
                
                if matching_cover:
                    book.cover_image = f'static/uploads/covers/{matching_cover}'
                    updated_count += 1
                    print(f"Updated '{book.title}' with cover: {matching_cover}")
                else:
                    # Set default cover
                    book.cover_image = 'static/uploads/covers/default.jpg'
                    not_found_count += 1
                    print(f"No cover found for '{book.title}', using default")
        
        # Commit changes
        db.session.commit()
        
        print(f"\nUpdate complete!")
        print(f"Books updated with specific covers: {updated_count}")
        print(f"Books using default cover: {not_found_count}")
        print(f"Total books processed: {len(books)}")

if __name__ == '__main__':
    update_book_covers() 