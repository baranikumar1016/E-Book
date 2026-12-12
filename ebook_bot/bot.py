
import os
import re
import asyncio
import logging

from io import BytesIO
from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

from book_search import search_all_sources
from downloader import download_file, create_pdf


# Load environment variables
load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

# Logging configuration
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# Find available book format
def find_format(formats, prefix):

    for content_type, url in formats.items():

        if content_type.startswith(prefix):
            return url

    return None


# Create safe filename
def safe_filename(title):

    return re.sub(
        r'[\\/*?:"<>|]',
        "",
        title
    )[:80]


# Start command
async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    await update.message.reply_text(
        "📚 Welcome to E-Book Downloader Bot!\n\n"

        "Search books from multiple sources:\n"
        "• Project Gutenberg\n"
        "• Open Library\n"
        "• Google Books\n\n"

        "Available command:\n"
        "/search book name\n\n"

        "Example:\n"
        "/search Sherlock Holmes"
    )


# Search books
async def search(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    search_query = " ".join(context.args)

    if not search_query:

        await update.message.reply_text(
            "Please enter a book name.\n\n"
            "Example: /search Sherlock Holmes"
        )

        return

    await update.message.reply_text(
        "🔍 Searching all book sources..."
    )

    try:

        books = await asyncio.to_thread(
            search_all_sources,
            search_query
        )

        if not books:

            await update.message.reply_text(
                "No books found. Try another title."
            )

            return

        # Store search results for this user
        context.user_data["search_results"] = books[:15]

        keyboard = []

        for index, book in enumerate(books[:15]):

            title = book.get("title", "Unknown")
            source = book.get("source", "Unknown")

            keyboard.append([
                InlineKeyboardButton(
                    f"{title[:40]} [{source}]",
                    callback_data=f"detail:{index}"
                )
            ])

        await update.message.reply_text(
            f"📚 Found {len(books)} results.\n\n"
            "Select a book:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    except Exception:

        logger.exception("Book search failed")

        await update.message.reply_text(
            "Unable to search books. Please try again."
        )


# Handle book selection and downloads
async def button_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    try:

        action, index_text = query.data.split(":", 1)

        index = int(index_text)

        books = context.user_data.get(
            "search_results",
            []
        )

        if index < 0 or index >= len(books):

            await query.message.reply_text(
                "Search expired. Please search again."
            )

            return

        book = books[index]

        title = book.get("title", "Unknown")
        authors = ", ".join(
            book.get("authors", [])
        ) or "Unknown"

        source = book.get("source", "Unknown")

        formats = book.get("formats", {})

        book_url = book.get("url", "")

        # Book details
        if action == "detail":

            message = (
                f"📖 {title}\n\n"
                f"✍️ Author: {authors}\n"
                f"📅 Year: {book.get('year') or 'Unknown'}\n"
                f"🌐 Source: {source}\n"
            )

            keyboard = []

            if source == "Gutenberg":

                epub_url = find_format(
                    formats,
                    "application/epub+zip"
                )

                text_url = find_format(
                    formats,
                    "text/plain"
                )

                if epub_url:

                    keyboard.append([
                        InlineKeyboardButton(
                            "📥 Download EPUB",
                            callback_data=f"epub:{index}"
                        )
                    ])

                if text_url:

                    keyboard.append([
                        InlineKeyboardButton(
                            "📄 Download PDF",
                            callback_data=f"pdf:{index}"
                        )
                    ])

                if not keyboard:

                    message += (
                        "\nNo supported download formats available."
                    )

            else:

                message += (
                    "\n\nFull-book downloading may not be available."
                    "\nCheck the official preview or lending options."
                )

            if book_url:

                keyboard.append([
                    InlineKeyboardButton(
                        "🔗 Open Book Page",
                        url=book_url
                    )
                ])

            await query.message.reply_text(
                message,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        # Download EPUB
        elif action == "epub":

            if source != "Gutenberg":
                return

            epub_url = find_format(
                formats,
                "application/epub+zip"
            )

            if not epub_url:

                await query.message.reply_text(
                    "EPUB format is unavailable."
                )

                return

            await query.message.reply_text(
                "⏳ Downloading EPUB..."
            )

            data = await asyncio.to_thread(
                download_file,
                epub_url
            )

            file = BytesIO(data)

            file.name = safe_filename(title) + ".epub"

            await query.message.reply_document(
                document=file,
                caption=f"📚 {title}"
            )

        # Generate professional PDF
        elif action == "pdf":

            if source != "Gutenberg":
                return

            text_url = find_format(
                formats,
                "text/plain"
            )

            if not text_url:

                await query.message.reply_text(
                    "Text format is unavailable."
                )

                return

            await query.message.reply_text(
                "📄 Creating professional book PDF...\n"
                "Please wait."
            )

            # Download book text
            data = await asyncio.to_thread(
                download_file,
                text_url
            )

            text = data.decode(
                "utf-8",
                errors="replace"
            )

            # Generate PDF with title and author
            pdf = await asyncio.to_thread(
                create_pdf,
                text,
                title,
                authors
            )

            pdf.name = safe_filename(title) + ".pdf"

            await query.message.reply_document(
                document=pdf,
                caption=(
                    f"📖 {title}\n"
                    f"✍️ {authors}\n\n"
                    "Professional PDF edition"
                )
            )

    except Exception:

        logger.exception("Button operation failed")

        await query.message.reply_text(
            "Something went wrong. Please try again."
        )


# Main function
def main():

    if not TOKEN:

        raise ValueError(
            "BOT_TOKEN is missing. Check your .env file."
        )

    app = (
        Application.builder()
        .token(TOKEN)
        .build()
    )

    # Register commands
    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("search", search)
    )

    # Register button handler
    app.add_handler(
        CallbackQueryHandler(button_handler)
    )

    print("E-Book Downloader Bot is running!")

    # Start Telegram bot
    app.run_polling()


if __name__ == "__main__":

    main()
