
import re
import requests


# ==========================================
# API CONFIGURATION
# ==========================================

GUTENBERG_API = "https://gutendex.com/books/"
OPEN_LIBRARY_API = "https://openlibrary.org/search.json"
GOOGLE_BOOKS_API = "https://www.googleapis.com/books/v1/volumes"

HEADERS = {
    "User-Agent": "EbookTelegramBot/1.0"
}

TIMEOUT = 30


# ==========================================
# TEXT NORMALIZATION
# ==========================================

def normalize_title(title):

    title = title.lower().strip()

    title = re.sub(r"[^a-z0-9\s]", "", title)

    title = re.sub(r"^(the|a|an)\s+", "", title)

    title = " ".join(title.split())

    return title


def normalize_author(authors):

    if not authors:
        return ""

    if isinstance(authors, str):
        authors = [authors]

    # Normalize author names
    author = normalize_title(authors[0])

    # Make name order consistent
    return " ".join(sorted(author.split()))


# ==========================================
# 1. PROJECT GUTENBERG
# ==========================================

def search_gutenberg(query):

    all_books = {}

    words = query.strip().split()

    search_terms = [
        query.strip()
    ]

    # Remove leading article
    without_article = re.sub(
        r"^(the|a|an)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE
    )

    if without_article.lower() != query.strip().lower():
        search_terms.append(without_article)

    search_terms = list(dict.fromkeys(search_terms))

    for term in search_terms:

        try:

            response = requests.get(
                GUTENBERG_API,
                params={
                    "search": term,
                    "languages": "en"
                },
                headers=HEADERS,
                timeout=TIMEOUT
            )

            response.raise_for_status()

            data = response.json()

            for book in data.get("results", []):

                book_id = book.get("id")

                if not book_id:
                    continue

                all_books[book_id] = {

                    "source": "Gutenberg",

                    "title": book.get(
                        "title",
                        "Unknown"
                    ),

                    "authors": [
                        author.get("name", "Unknown")
                        for author in book.get("authors", [])
                    ],

                    "year": "",

                    "book_id": book_id,

                    "url": (
                        f"https://www.gutenberg.org/ebooks/{book_id}"
                    ),

                    "formats": book.get("formats", {})
                }

        except requests.RequestException as error:

            print(
                f"Gutenberg error: {error}"
            )

    results = list(all_books.values())

    print(
        f"Gutenberg found: {len(results)} books"
    )

    return results


# ==========================================
# 2. OPEN LIBRARY
# ==========================================

def search_open_library(query):

    results = []

    try:

        response = requests.get(
            OPEN_LIBRARY_API,
            params={
                "q": query,
                "limit": 15,
                "fields": (
                    "key,title,author_name,"
                    "first_publish_year,ebook_access"
                )
            },
            headers=HEADERS,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        for book in data.get("docs", []):

            key = book.get("key")

            if not key:
                continue

            results.append({

                "source": "Open Library",

                "title": book.get(
                    "title",
                    "Unknown"
                ),

                "authors": book.get(
                    "author_name",
                    []
                ),

                "year": book.get(
                    "first_publish_year",
                    ""
                ),

                "book_id": key,

                "url": (
                    f"https://openlibrary.org{key}"
                ),

                "formats": {}

            })

    except requests.RequestException as error:

        print(
            f"Open Library error: {error}"
        )

    print(
        f"Open Library found: {len(results)} books"
    )

    return results


# ==========================================
# 3. GOOGLE BOOKS
# ==========================================

def search_google_books(query):

    results = []

    try:

        response = requests.get(
            GOOGLE_BOOKS_API,
            params={
                "q": query,
                "maxResults": 15,
                "printType": "books"
            },
            headers=HEADERS,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        for book in data.get("items", []):

            info = book.get(
                "volumeInfo",
                {}
            )

            results.append({

                "source": "Google Books",

                "title": info.get(
                    "title",
                    "Unknown"
                ),

                "authors": info.get(
                    "authors",
                    []
                ),

                "year": info.get(
                    "publishedDate",
                    ""
                ),

                "book_id": book.get(
                    "id",
                    ""
                ),

                "url": info.get(
                    "previewLink",
                    info.get(
                        "infoLink",
                        "https://books.google.com/"
                    )
                ),

                "formats": {}

            })

    except requests.RequestException as error:

        print(
            f"Google Books error: {error}"
        )

    print(
        f"Google Books found: {len(results)} books"
    )

    return results


# ==========================================
# 4. DUPLICATE REMOVAL
# ==========================================

def remove_duplicates(books):

    unique_books = []

    seen_books = set()

    for book in books:

        title = normalize_title(
            book.get("title", "")
        )

        author = normalize_author(
            book.get("authors", [])
        )

        if not title:
            continue

        # Match title and author
        key = (title, author)

        if key in seen_books:
            continue

        seen_books.add(key)

        unique_books.append(book)

    return unique_books


# ==========================================
# 5. SEARCH ALL SOURCES
# ==========================================

def search_all_sources(query):

    print("\n" + "=" * 40)

    print(
        f"Searching for: {query}"
    )

    print("=" * 40)

    all_results = []

    # Gutenberg first
    search_functions = [

        search_gutenberg,

        search_open_library,

        search_google_books

    ]

    for function in search_functions:

        try:

            results = function(query)

            all_results.extend(results)

        except Exception as error:

            print(
                f"{function.__name__} failed: {error}"
            )

    print(
        f"\nTotal before duplicates: {len(all_results)}"
    )

    # Remove duplicates
    unique_results = remove_duplicates(
        all_results
    )

    print(
        f"Total after duplicates: {len(unique_results)}"
    )

    print("=" * 40)

    return unique_results


# ==========================================
# 6. TEST PROGRAM
# ==========================================

if __name__ == "__main__":

    test_query = "The Adventures of Sherlock Holmes"

    books = search_all_sources(test_query)

    print("\nFINAL SEARCH RESULTS\n")

    for index, book in enumerate(
        books,
        start=1
    ):

        print(
            f"{index}. {book['title']}"
        )

        print(
            f"   Author: {', '.join(book['authors'])}"
        )

        print(
            f"   Source: {book['source']}"
        )

        print(
            f"   Link: {book['url']}"
        )

        print()
