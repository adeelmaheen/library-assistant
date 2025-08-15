# 📚 Library Assistant

A modern, AI-powered library assistant that helps users search for books, check availability, and get library information through both web and command-line interfaces.

## 🌟 Features

- **AI-Powered Search**: Natural language queries for book searches
- **Real-time Availability**: Check book availability with live inventory updates
- **Multi-Interface Support**: Web UI (Streamlit) and CLI interfaces
- **Member Management**: Support for both guests and registered members
- **Persistent Storage**: JSON-based book database with save/load functionality
- **Smart Filtering**: Input guardrails to ensure library-related queries only
- **Comprehensive Book Database**: Pre-loaded with popular titles and customizable inventory

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- OpenAI API key (for AI functionality)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/library-assistant.git
   cd library-assistant
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
   
   Or using uv:
   ```bash
   uv pip install -r requirements.txt
   ```

3. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your OpenAI API key
   OPENAI_API_KEY=your_api_key_here
   ```

### Running the Application

#### Web Interface (Streamlit)
```bash
streamlit run main.py
```
Access at: http://localhost:8501

#### Command Line Interface
```bash
python cli.py
```

#### Single Query Mode
```bash
# Run a single query
python cli.py --query "Do you have Pride and Prejudice?"

# With custom user info
python cli.py --name "Alice" --member-id "LIB001" --query "Check availability of Python Programming"
```

## 📖 Usage Examples

### Web Interface
1. Open your browser to `http://localhost:8501`
2. Enter your name and optional member ID
3. Ask questions like:
   - "Do you have Harry Potter books?"
   - "What are your opening hours?"
   - "Is Machine Learning Basics available?"

### CLI Interface
```bash
$ python cli.py
📚 WELCOME TO LIBRARY ASSISTANT CLI
============================================
Your digital library companion!

[Guest] 📚 > search pride and prejudice
📚 Found books:
📚 'Pride and Prejudice' - available (3 copies)

[Guest] 📚 > timings
🕒 LIBRARY TIMINGS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📅 Monday - Friday: 9:00 AM - 8:00 PM
...
```

## 🛠️ Architecture

### Core Components

- **UserContext**: Pydantic model for user information (name, member_id)
- **Book Database**: In-memory dictionary with JSON persistence
- **Function Tools**: Three main tools for library operations
- **Input Guardrail**: Ensures only library-related queries are processed
- **Dynamic Instructions**: Personalized responses based on user context

### File Structure

```
library-assistant/
├── main.py              # Streamlit web application
├── cli.py               # Command-line interface
├── books.json          # Persistent book database
├── requirements.txt    # Python dependencies
├── .env               # Environment variables
├── pyproject.toml     # Project configuration
└── README.md          # This file
```

## 🔧 Configuration

### Environment Variables
Create a `.env` file with:
```bash
OPENAI_API_KEY=your_openai_api_key
```

### Book Database
The book database is stored in `books.json` and can be modified:
```json
{
  "Book Title": 5,
  "Another Book": 3
}
```

## 🧪 Development

### Adding New Books
Edit the `BOOK_DB` dictionary in either `main.py` or `cli.py`:
```python
BOOK_DB["New Book Title"] = 10  # 10 copies available
```

### Adding New Features
1. Create new function tools with `@function_tool()` decorator
2. Add tools to the agent's `tools` list
3. Update dynamic instructions if needed

### Testing
```bash
# Test CLI
python cli.py --query "test query"

# Test web interface
streamlit run main.py --server.headless true
```

## 📊 Book Inventory

The system comes pre-loaded with these popular titles:

| Book Title | Copies Available |
|------------|------------------|
| Pride and Prejudice | 3 |
| Moby Dick | 1 |
| Data Science 101 | 2 |
| The Great Gatsby | 0 |
| To Kill a Mockingbird | 5 |
| 1984 | 2 |
| Harry Potter | 4 |
| Python Programming | 6 |
| Machine Learning Basics | 2 |

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙋‍♂️ Support

For support, please open an issue on GitHub or contact the development team.

---

**Built with ❤️ using OpenAI Agents SDK, Streamlit, and Python**
