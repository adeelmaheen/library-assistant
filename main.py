from pydantic import BaseModel
from agents import function_tool, RunContextWrapper
from agents import Agent, Runner, input_guardrail, GuardrailFunctionOutput, InputGuardrailTripwireTriggered
from agents import ModelSettings
from agents.run_context import RunContextWrapper
from agents.run import RunConfig
from agents import trace
from datetime import datetime
import streamlit as st
import json
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

# =====================================================================================================
# User Context (Pydantic BaseModel)
# This context is passed to every tool and guardrail function
class UserContext(BaseModel):
    name: str
    member_id: str | None = None

# =====================================================================================================
# Book Database (Python dict)
# # This database is used by all tools and guardrail functions
BOOK_DB = {
    "Pride and Prejudice": 3,
    "Moby Dick": 1,
    "Data Science 101": 2,
    "The Great Gatsby": 0,
    "To Kill a Mockingbird": 5,
    "1984": 2,
    "Harry Potter": 4
}

# JSON-Based Book DB for persistence
DB_PATH = "books.json"

def load_db():
    if not os.path.exists(DB_PATH):
        return {}
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

def save_db(data: dict):
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

# ======================================================================================================
# Function Tools
# Wrapped with @function_tool so Agent can use these as tools

@function_tool()
def search_book(ctx: RunContextWrapper[UserContext], title: str) -> str:
    """Search for a book in the library database"""
    # Case-insensitive search
    for book_title in BOOK_DB.keys():
        if title.lower() in book_title.lower() or book_title.lower() in title.lower():
            copies = BOOK_DB[book_title]
            status = "available" if copies > 0 else "not available"
            return f"Book found: '{book_title}' - {status} ({copies} copies)"
    
    return f"Book not found: '{title}'"

@function_tool()
def check_availability(ctx: RunContextWrapper[UserContext], title: str) -> str:
    """Check book availability - only for registered members"""
    # Access member_id through the context property
    member_id = getattr(ctx.context, 'member_id', None) if hasattr(ctx, 'context') else None
    if member_id is None or (isinstance(member_id, str) and member_id.strip() == ""):
        return "Sorry, availability check is only available for registered members. Please provide your member ID."
    
    # Case-insensitive search
    for book_title in BOOK_DB.keys():
        if title.lower() in book_title.lower() or book_title.lower() in title.lower():
            copies = BOOK_DB[book_title]
            if copies > 0:
                return f"'{book_title}' is available with {copies} copies in stock."
            else:
                return f"'{book_title}' is currently out of stock (0 copies available)."
    
    return f"Book '{title}' not found in our database."

@function_tool()
def get_library_timings(ctx: RunContextWrapper[UserContext]) -> str:
    """Get library opening hours and timings"""
    timings = """
Library Timings:
📅 Monday - Friday: 9:00 AM - 8:00 PM
📅 Saturday: 10:00 AM - 6:00 PM  
📅 Sunday: 12:00 PM - 5:00 PM
📅 Public Holidays: Closed

Special Services:
• Study rooms available 24/7 for members
• Computer lab: 10:00 AM - 7:00 PM (Mon-Sat)
• Children's section: 10:00 AM - 6:00 PM (Daily)
"""
    return timings

# =====================================================================================================
# Input Guardrail — Ignore Non-Library Queries
# Guardrail Agent checks if query is library-related
# If tripwire_triggered, main agent stops processing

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
    
    # Parse the result - it should be a dict with is_library_question
    try:
        if isinstance(result.final_output, dict):
            is_library = result.final_output.get("is_library_question", False)
        else:
            # Fallback: check if result contains library-related keywords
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
# Allows greeting by user name and customizing behavior
def dynamic_instructions(ctx: RunContextWrapper[UserContext], agent: Agent) -> str:
    # Safely access context attributes
    user_name = getattr(ctx.context, 'name', 'Guest') if hasattr(ctx, 'context') else 'Guest'
    member_id = getattr(ctx.context, 'member_id', None) if hasattr(ctx, 'context') else None
    member_status = f"registered member (ID: {member_id})" if member_id else "guest"
    
    return f"""
Hello {user_name}! You are the Library Assistant.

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
# check api key is present
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    st.error("OPENAI_API_KEY environment variable is not set. Please set it to your OpenAI API key.")

# Library Agent Setup
# Wire in tools, guardrail, and dynamic instructions
library_agent = Agent(
    name="Library Assistant",
    instructions=dynamic_instructions,
    tools=[search_book, check_availability, get_library_timings],
    input_guardrails=[library_guardrail],
    model="gpt-4o-mini",  # Using mini for efficiency
    model_settings=ModelSettings(temperature=0.1),  # Low temperature for consistent responses
)

# =====================================================================================================
# Runner with RunContext (metadata tracking)
# Logs metadata into trace dashboard
async def run_query(user: UserContext, query: str):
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
        with trace(workflow_name="LibraryQuery", metadata=metadata):
            run_cfg = RunConfig(trace_metadata=metadata)
            result = await Runner.run(
                library_agent, 
                input=query, 
                context=ctx_wrapper, 
                run_config=run_cfg
            )
            return result.final_output
    except InputGuardrailTripwireTriggered:
        return "Sorry, I only answer library-related questions. Please ask about books, library timings, or library services."
    except Exception as e:
        return f"I encountered an error processing your request. Please try again. Error: {str(e)}"

# Synchronous wrapper for Streamlit
def run_query_sync(user: UserContext, query: str):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(run_query(user, query))

# ====================================================================================================
# Streamlit App UI
st.set_page_config(page_title="Library Assistant", page_icon="📚")

st.title("📚 Library Assistant")
st.markdown("Welcome to the Digital Library Assistant! Ask me about books, availability, or library timings.")

# Load initial database
if os.path.exists(DB_PATH):
    saved_books = load_db()
    BOOK_DB.update(saved_books)

# Sidebar for user info
with st.sidebar:
    st.header("User Information")
    name = st.text_input("Your Name:", value="Guest")
    member_id = st.text_input("Member ID (optional):", help="Leave blank if you're not a registered member")
    
    st.header("Quick Help")
    st.markdown("""
    **What can I help with?**
    - 🔍 Search for books
    - 📋 Check availability (members only)
    - 🕒 Library timings
    - ℹ️ General library info
    
    **Example queries:**
    - "Do you have Pride and Prejudice?"
    - "What are your opening hours?"
    - "Is Moby Dick available?"
    """)

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask me about books, availability, or library timings..."):
    # Add user message to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # Display user message
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Create user context
    user = UserContext(name=name or "Guest", member_id=member_id if member_id.strip() else None)
    
    # Get response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                response = run_query_sync(user, prompt)
                st.markdown(response)
                
                # Add assistant response to chat history
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                error_msg = "I'm sorry, I encountered an error. Please try again."
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

# Database management
with st.expander("📊 Book Database Management"):
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("💾 Save Database"):
            save_db(BOOK_DB)
            st.success("Book database saved successfully!")
    
    with col2:
        if st.button("🔄 Reload Database"):
            BOOK_DB.clear()
            BOOK_DB.update({
                "Pride and Prejudice": 3,
                "Moby Dick": 1,
                "Data Science 101": 2,
                "The Great Gatsby": 0,
                "To Kill a Mockingbird": 5,
                "1984": 2,
                "Harry Potter": 4
            })
            saved_books = load_db()
            BOOK_DB.update(saved_books)
            st.success("Database reloaded!")
    
    st.subheader("Current Book Database:")
    st.json(BOOK_DB)

# Clear chat button
if st.button("🗑️ Clear Chat History"):
    st.session_state.messages = []
    st.rerun()