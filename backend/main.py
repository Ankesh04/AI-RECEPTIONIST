from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any
import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict, Annotated
import operator

load_dotenv()

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# State definition for LangGraph
class ConversationState(TypedDict):
    messages: Annotated[list, operator.add]
    patient_name: Optional[str]
    patient_age: Optional[int]
    patient_query: Optional[str]
    ward: Optional[str]
    current_question: Optional[str]
    data_complete: bool
    webhook_sent: bool

# Request/Response models
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    ward: Optional[str] = None

# Router function to classify intent
def classify_intent(message: str) -> str:
    """Classify user intent into ward categories"""
    message_lower = message.lower()
    
    # Emergency keywords
    emergency_keywords = [
        "emergency", "urgent", "accident", "injury", "bleeding", 
        "chest pain", "heart attack", "stroke", "unconscious", 
        "severe pain", "critical", "trauma", "ambulance"
    ]
    
    # Mental health keywords
    mental_health_keywords = [
        "mental", "depression", "anxiety", "stress", "therapy", 
        "psychiatrist", "psychologist", "counseling", "suicidal",
        "panic", "bipolar", "schizophrenia", "mental health"
    ]
    
    if any(keyword in message_lower for keyword in emergency_keywords):
        return "emergency_ward"
    elif any(keyword in message_lower for keyword in mental_health_keywords):
        return "mental_health_ward"
    else:
        return "general_ward"

# Start node - asks for name first
def start_node(state: ConversationState) -> ConversationState:
    """Start the conversation by asking for name"""
    if not state.get("patient_name") and not state.get("current_question"):
        state["current_question"] = "name"
        state["messages"].append("What is your name?")
    return state

# Collect name node
def collect_name_node(state: ConversationState) -> ConversationState:
    """Collect patient name"""
    last_message = state["messages"][-1] if state["messages"] else ""
    current_question = state.get("current_question")
    
    if current_question == "name":
        # User is responding with their name
        if last_message and last_message.strip():
            state["patient_name"] = last_message.strip()
            state["current_question"] = "age"
            state["messages"].append(f"Thank you, {state['patient_name']}. What is your age?")
    else:
        # Shouldn't reach here, but ask for name if missing
        if not state.get("patient_name"):
            state["current_question"] = "name"
            state["messages"].append("What is your name?")
    
    return state

# Collect age node
def collect_age_node(state: ConversationState) -> ConversationState:
    """Collect patient age"""
    last_message = state["messages"][-1] if state["messages"] else ""
    current_question = state.get("current_question")
    
    if current_question == "age":
        # User is responding with their age
        try:
            import re
            age_match = re.search(r'\b(\d{1,3})\b', last_message)
            if age_match:
                age = int(age_match.group(1))
                if 0 < age < 150:
                    state["patient_age"] = age
                    state["current_question"] = "query"
                    state["messages"].append("Thank you. What query do you have?")
                else:
                    state["messages"].append("Please provide a valid age between 1 and 150. What is your age?")
            else:
                state["messages"].append("I couldn't find a valid age in your message. Could you please provide your age as a number?")
        except Exception:
            state["messages"].append("Please provide your age as a number. What is your age?")
    else:
        # Shouldn't reach here, but ask for age if missing
        if not state.get("patient_age"):
            state["current_question"] = "age"
            state["messages"].append("What is your age?")
    
    return state

# Router node - classifies query and routes to ward
def router_node(state: ConversationState) -> ConversationState:
    """Classify intent and route to appropriate ward"""
    last_message = state["messages"][-1] if state["messages"] else ""
    
    # Store the query
    if not state.get("patient_query"):
        state["patient_query"] = last_message
    
    # Classify and route
    ward = classify_intent(last_message)
    state["ward"] = ward
    
    # Mark as complete and send confirmation
    state["data_complete"] = True
    ward_display = ward.replace('_ward', '').replace('_', ' ').title()
    completion_message = f"Thank you for providing all the information. Your request has been routed to the {ward_display} Ward. Your request has been processed.\n\nFor next query, enter 'new'."
    state["messages"].append(completion_message)
    
    return state

# Build LangGraph workflow
def create_workflow():
    workflow = StateGraph(ConversationState)
    
    # Add nodes
    workflow.add_node("start", start_node)
    workflow.add_node("collect_name", collect_name_node)
    workflow.add_node("collect_age", collect_age_node)
    workflow.add_node("router", router_node)
    
    # Set entry point
    workflow.set_entry_point("start")
    
    # Flow: start -> collect_name -> collect_age -> router -> END
    workflow.add_edge("start", "collect_name")
    workflow.add_edge("collect_name", "collect_age")
    workflow.add_edge("collect_age", "router")
    workflow.add_edge("router", END)
    
    return workflow.compile()

# Initialize workflow
workflow = create_workflow()

# Supabase client (simplified - you'll need to install supabase-py)
try:
    from supabase import create_client, Client
    supabase_url = os.getenv("SUPABASE_URL", "")
    supabase_key = os.getenv("SUPABASE_KEY", "")
    if supabase_url and supabase_key:
        supabase: Client = create_client(supabase_url, supabase_key)
    else:
        supabase = None
except ImportError:
    supabase = None
    print("Warning: supabase-py not installed. Database operations will be skipped.")

# Webhook function
async def send_webhook(data: Dict[str, Any]) -> bool:
    """Send data to webhook"""
    import httpx
    webhook_url = os.getenv("WEBHOOK_URL", "")
    
    if not webhook_url:
        print(f"Webhook URL not configured. Would send: {data}")
        return False
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(webhook_url, json=data, timeout=10.0)
            response.raise_for_status()
            return True
    except Exception as e:
        print(f"Webhook error: {e}")
        return False

# Store conversation state (in-memory for simplicity - use Redis in production)
conversation_states: Dict[str, ConversationState] = {}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Main chat endpoint"""
    # For simplicity, using a single session ID
    # In production, use proper session management
    session_id = "default"
    
    # Initialize or get existing state
    if session_id not in conversation_states:
        conversation_states[session_id] = {
            "messages": [],
            "patient_name": None,
            "patient_age": None,
            "patient_query": None,
            "ward": None,
            "current_question": None,
            "data_complete": False,
            "webhook_sent": False
        }
    
    state = conversation_states[session_id].copy()
    
    # Check if user wants to start a new query (only if previous query was completed)
    if request.message.strip().lower() == "new" and state.get("data_complete"):
        # Reset state for new user
        conversation_states[session_id] = {
            "messages": [],
            "patient_name": None,
            "patient_age": None,
            "patient_query": None,
            "ward": None,
            "current_question": None,
            "data_complete": False,
            "webhook_sent": False
        }
        state = conversation_states[session_id].copy()
        state["messages"].append("What is your name?")
        conversation_states[session_id] = state
        return ChatResponse(
            response="What is your name?",
            ward=None
        )
    
    # Add user message
    state["messages"] = state["messages"] + [request.message]
    
    # Handle the conversation flow based on current state
    if state.get("data_complete"):
        # Already completed - check if they want to start new
        if request.message.strip().lower() != "new":
            state["messages"].append("Your information has already been processed. To start a new query, please enter 'new'.")
    elif not state.get("patient_name"):
        # Collect name
        # If this is the first message (only user message in list), treat it as name response
        if len(state["messages"]) == 1:
            # First message - set current question and process as name
            state["current_question"] = "name"
            state = collect_name_node(state)
        elif state.get("current_question") == "name":
            # User is responding with name
            state = collect_name_node(state)
        else:
            # Should ask for name
            state = start_node(state)
    elif not state.get("patient_age"):
        # Collect age
        state = collect_age_node(state)
    elif not state.get("patient_query"):
        # Collect query and route
        state["patient_query"] = request.message
        state = router_node(state)
    else:
        # All collected, should be complete
        if not state.get("ward"):
            state = router_node(state)
    
    # Update stored state
    conversation_states[session_id] = state
    
    # Get last AI response
    # After processing, the last message in the list should be the AI's response
    response_text = "How can I help you today?"
    if len(state["messages"]) > 0:
        # The AI response is added after processing the user input
        # So it should be the last message (unless there was an error)
        last_msg = state["messages"][-1]
        # If the last message is the user's input, something went wrong
        # Otherwise, it should be the AI response
        if last_msg != request.message:
            response_text = last_msg
        elif len(state["messages"]) >= 2:
            # Fallback: get the second-to-last message
            response_text = state["messages"][-2]
    
    # If data is complete, save to Supabase and send webhook
    if state.get("data_complete") and not state.get("webhook_sent", False):
        # Save to Supabase
        if supabase:
            try:
                supabase.table("patients").insert({
                    "patient_name": state["patient_name"],
                    "patient_age": state["patient_age"],
                    "patient_query": state["patient_query"],
                    "ward": state["ward"]
                }).execute()
            except Exception as e:
                print(f"Supabase error: {e}")
        
        # Send webhook
        # Format ward: "general_ward" -> "general", "emergency_ward" -> "emergency", "mental_health_ward" -> "mental_health"
        ward_value = state["ward"]
        if ward_value == "general_ward":
            ward_value = "general"
        elif ward_value == "emergency_ward":
            ward_value = "emergency"
        elif ward_value == "mental_health_ward":
            ward_value = "mental_health"
        
        webhook_data = {
            "patient_name": state["patient_name"],
            "patient_age": state["patient_age"],
            "patient_query": state["patient_query"],
            "ward": ward_value
        }
        await send_webhook(webhook_data)
        state["webhook_sent"] = True
        conversation_states[session_id] = state
    
    return ChatResponse(
        response=response_text,
        ward=state.get("ward")
    )

@app.get("/")
async def root():
    return {"message": "Hospital Receptionist API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
