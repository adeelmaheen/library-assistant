from pydantic import BaseModel
from agents import function_tool, RunContextWrapper
from agents import Agent, Runner, input_guardrail, GuardrailFunctionOutput, InputGuardrailTripwireTriggered
from agents import ModelSettings
from agents.run_context import RunContextWrapper
from agents.run import RunConfig
from agents import trace
from datetime import datetime
import json
import os
import asyncio
import argparse
import sys
from typing import Optional
from dotenv import load_dotenv


load_dotenv()
# =====================================================================================================
# User Context (Pydantic BaseModel)
class UserContext(BaseModel):
    name: str
    member_id: str | None = None

# =====================================================================================================
# Book Database
BOOK_DB = {
    "Pride and Prejudice": 3,
    "Moby Dick": 1,
    "Data Science 101": 2,
    "The Great Gatsby": 0,
    "To Kill a Mockingbird": 5,
    "1984": 2,
    "Harry Potter": 4,
    "The Lord of the Rings": 3,
    "Python Programming": 6,
    "Machine Learning Basics": 2
}

# JSON-Based Book DB for persistence
DB_PATH = "books.json"

def load_db():
    """Load book database from JSON file"""
    if not os.path.exists(DB_PATH):
        return {}
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

def save_db(data: dict):
    """Save book database to JSON file"""
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

# ======================================================================================================
# Function Tools

@function_tool()
def search_book(ctx: RunContextWrapper[UserContext], title: str) -> str:
    """Search for a book in the library database"""
    # Case-insensitive search
    found_books = []
    for book_title in BOOK_DB.keys():
        if title.lower() in book_title.lower() or book_title.lower() in title.lower():
            copies = BOOK_DB[book_title]
            status = "available" if copies > 0 else "not available"
            found_books.append(f"'{book_title}' - {status} ({copies} copies)")
    
    if found_books:
        return "Found books:\n" + "\n".join([f"📚 {book}" for book in found_books])
    else:
        return f"❌ No books found matching: '{title}'"

@function_tool()
def check_availability(ctx: RunContextWrapper[UserContext], title: str) -> str:
    """Check book availability - only for registered members"""
    # Safely access member_id through context
    member_id = getattr(ctx.context, 'member_id', None) if hasattr(ctx, 'context') else None
    if member_id is None or (isinstance(member_id, str) and member_id.strip() == ""):
        return "🔒 Sorry, availability check is only available for registered members. Please provide your member ID when starting the CLI."
    
    # Case-insensitive search
    for book_title in BOOK_DB.keys():
        if title.lower() in book_title.lower() or book_title.lower() in title.lower():
            copies = BOOK_DB[book_title]
            if copies > 0:
                return f"✅ '{book_title}' is available with {copies} copies in stock."
            else:
                return f"❌ '{book_title}' is currently out of stock (0 copies available)."
    
    return f"❌ Book '{title}' not found in our database."

@function_tool()
def get_library_timings(ctx: RunContextWrapper[UserContext]) -> str:
    """Get library opening hours and timings"""
    return """
🕒 LIBRARY TIMINGS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📅 Monday - Friday: 9:00 AM - 8:00 PM
📅 Saturday: 10:00 AM - 6:00 PM  
📅 Sunday: 12:00 PM - 5:00 PM
📅 Public Holidays: Closed

🎯 SPECIAL SERVICES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Study rooms available 24/7 for members
• Computer lab: 10:00 AM - 7:00 PM (Mon-Sat)
• Children's section: 10:00 AM - 6:00 PM (Daily)
• Free WiFi available throughout
"""

# =====================================================================================================
# Input Guardrail

guardrail_agent = Agent(
    name="Library Guardrail",
    instructions="""
    You are a guardrail that determines if a user query is library-related.
    
    Library-related queries include:
    - Questions about books, authors, titles
    - Book searches and availability
    - Library timings, hours, schedule
    - Library services, facilities, policies
    - Reading recommendations
    - Book reservations or returns
    
    Non-library queries include:
    - Weather, sports, politics, cooking
    - Personal advice unrelated to books
    - Technical support for non-library systems
    - General conversation not about library services
    
    Return a JSON object with: {"is_library_question": true/false, "reason": "brief explanation"}
    """,
)

@input_guardrail
async def library_guardrail(ctx: RunContextWrapper[UserContext], agent: Agent, user_input: str):
    result = await Runner.run(guardrail_agent, user_input, context=ctx.context)
    
    # Parse the result
    try:
        if isinstance(result.final_output, dict):
            is_library = result.final_output.get("is_library_question", False)
        else:
            # Fallback: check for library-related keywords
            result_str = str(result.final_output).lower()
            library_keywords = ['book', 'library', 'timing', 'hours', 'availability', 'search', 'author', 'read']
            is_library = any(keyword in result_str for keyword in library_keywords)
    except:
        is_library = False
    
    return GuardrailFunctionOutput(
        output_info=result.final_output,
        tripwire_triggered=not is_library,
    )

# =====================================================================================================
# Dynamic Instructions

def dynamic_instructions(ctx: RunContextWrapper[UserContext], agent: Agent) -> str:
    # Safely access context attributes
    user_name = getattr(ctx.context, 'name', 'Guest') if hasattr(ctx, 'context') else 'Guest'
    member_id = getattr(ctx.context, 'member_id', None) if hasattr(ctx, 'context') else None
    member_status = f"registered member (ID: {member_id})" if member_id else "guest"
    
    return f"""
Hello {user_name}! You are the Library Assistant CLI.

Current user status: {member_status}

You can help with:
1. Searching for books in our collection
2. Checking book availability (for registered members only)  
3. Providing library timings and hours
4. General library information

Available tools:
- search_book: Find books in our database
- check_availability: Check if books are available (members only)
- get_library_timings: Show library hours and schedule

Important notes:
- Only registered members can check detailed availability
- Guests can search for books but need to register for availability checks
- Always be helpful and friendly
- If asked multiple questions, handle each one appropriately

Be concise but informative in your responses.
"""

# =====================================================================================================
# Library Agent Setup

library_agent = Agent(
    name="Library Assistant",
    instructions=dynamic_instructions,
    tools=[search_book, check_availability, get_library_timings],
    input_guardrails=[library_guardrail],
    model="gpt-4o-mini",
    model_settings=ModelSettings(temperature=0.1),
)

# =====================================================================================================
# Query Runner

async def run_query(user: UserContext, query: str):
    """Run a query through the library agent"""
    ctx_wrapper = RunContextWrapper(context=user)
    
    # Safely access user attributes for metadata
    user_name = getattr(user, 'name', 'Guest')
    member_id = getattr(user, 'member_id', None)
    
    metadata = {
        "member_id": member_id or "guest",
        "user_name": user_name,
        "timestamp": datetime.utcnow().isoformat(),
        "query": query
    }
    
    try:
        with trace(workflow_name="LibraryQueryCLI", metadata=metadata):
            run_cfg = RunConfig(trace_metadata=metadata)
            result = await Runner.run(
                library_agent, 
                input=query, 
                context=ctx_wrapper, 
                run_config=run_cfg
            )
            return result.final_output
    except InputGuardrailTripwireTriggered:
        return "🚫 Sorry, I only answer library-related questions. Please ask about books, library timings, or library services."
    except Exception as e:
        return f"❌ I encountered an error processing your request. Please try again.\nError: {str(e)}"

def run_query_sync(user: UserContext, query: str):
    """Synchronous wrapper for async query runner"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(run_query(user, query))

# =====================================================================================================
# CLI Interface

class LibraryCLI:
    def __init__(self):
        self.user: Optional[UserContext] = None
        self.load_database()
    
    def load_database(self):
        """Load saved database if it exists"""
        if os.path.exists(DB_PATH):
            saved_books = load_db()
            BOOK_DB.update(saved_books)
    
    def save_database(self):
        """Save current database to file"""
        save_db(BOOK_DB)
        print("💾 Database saved successfully!")
    
    def print_banner(self):
        """Print welcome banner"""
        print("\n" + "="*60)
        print("📚 WELCOME TO LIBRARY ASSISTANT CLI")
        print("="*60)
        print("Your digital library companion!")
        print("Type 'help' for commands, 'quit' to exit")
        print("="*60 + "\n")
    
    def print_help(self):
        """Print help information"""
        print("""
🆘 HELP - Available Commands:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• search <book_title>     - Search for books
• available <book_title>  - Check availability (members only)
• timings                 - Show library hours
• database               - View current book database
• save                   - Save database to file
• user                   - Show current user info
• help                   - Show this help message
• quit / exit            - Exit the application

📖 Example queries:
• "Do you have Pride and Prejudice?"
• "What are your opening hours?"
• "Is Python Programming available?"
• "Show me books about data science"
""")
    
    def show_database(self):
        """Display current book database"""
        print("\n📚 CURRENT BOOK DATABASE:")
        print("━" * 40)
        if not BOOK_DB:
            print("No books in database.")
        else:
            for title, copies in BOOK_DB.items():
                status = "✅ Available" if copies > 0 else "❌ Out of Stock"
                print(f"• {title}: {copies} copies - {status}")
        print()
    
    def show_user_info(self):
        """Display current user information"""
        if self.user:
            member_status = f"Member ID: {self.user.member_id}" if self.user.member_id else "Guest (no member ID)"
            print(f"\n👤 Current User: {self.user.name}")
            print(f"🆔 Status: {member_status}\n")
        else:
            print("\n❌ No user logged in.\n")
    
    def setup_user(self, name: str = None, member_id: str = None):
        """Setup user context"""
        if not name:
            name = input("Enter your name: ").strip() or "Guest"
        
        if not member_id:
            member_id = input("Enter member ID (or press Enter to skip): ").strip()
            member_id = member_id if member_id else None
        
        self.user = UserContext(name=name, member_id=member_id)
        
        status = f"member (ID: {member_id})" if member_id else "guest"
        print(f"\n✅ Welcome {name}! You're logged in as a {status}.\n")
    
    def handle_command(self, user_input: str) -> bool:
        """Handle special CLI commands. Returns True if command was handled."""
        command = user_input.lower().strip()
        
        if command in ['quit', 'exit', 'q']:
            print("👋 Thank you for using Library Assistant CLI. Goodbye!")
            return False
        
        elif command == 'help':
            self.print_help()
            return True
        
        elif command == 'database':
            self.show_database()
            return True
        
        elif command == 'save':
            self.save_database()
            return True
        
        elif command == 'user':
            self.show_user_info()
            return True
        
        elif command == 'timings':
            response = run_query_sync(self.user, "What are the library timings?")
            print(f"\n{response}\n")
            return True
        
        elif command.startswith('search '):
            book_title = command[7:].strip()
            if book_title:
                response = run_query_sync(self.user, f"Search for {book_title}")
                print(f"\n{response}\n")
            else:
                print("❌ Please provide a book title to search for.")
            return True
        
        elif command.startswith('available '):
            book_title = command[10:].strip()
            if book_title:
                response = run_query_sync(self.user, f"Is {book_title} available?")
                print(f"\n{response}\n")
            else:
                print("❌ Please provide a book title to check availability.")
            return True
        
        return False
    
    def run_interactive(self):
        """Run interactive CLI mode"""
        self.print_banner()
        
        # Setup user
        self.setup_user()
        
        print("💬 You can now ask questions or use commands. Type 'help' for assistance.\n")
        
        try:
            while True:
                user_input = input(f"[{self.user.name}] 📚 > ").strip()
                
                if not user_input:
                    continue
                
                # Handle special commands
                if self.handle_command(user_input):
                    continue
                
                # Check if we need to exit
                if user_input.lower() in ['quit', 'exit', 'q']:
                    break
                
                # Process as natural language query
                print("\n🤔 Processing your request...")
                response = run_query_sync(self.user, user_input)
                print(f"\n🤖 {response}\n")
        
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye! Thanks for using Library Assistant CLI.")
        except EOFError:
            print("\n👋 Goodbye!")

def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(description="Library Assistant CLI")
    parser.add_argument("--name", help="Your name")
    parser.add_argument("--member-id", help="Your member ID")
    parser.add_argument("--query", help="Single query mode")
    parser.add_argument("--show-db", action="store_true", help="Show database and exit")
    
    args = parser.parse_args()
    
    cli = LibraryCLI()
    
    # Show database and exit
    if args.show_db:
        cli.show_database()
        return
    
    # Single query mode
    if args.query:
        name = args.name or "Guest"
        member_id = args.member_id
        user = UserContext(name=name, member_id=member_id)
        
        print(f"🤖 Processing query for {name}...")
        response = run_query_sync(user, args.query)
        print(f"\n{response}")
        return
    
    # Interactive mode
    cli.run_interactive()

if __name__ == "__main__":
    main()