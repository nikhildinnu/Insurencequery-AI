# graph/main_graph.py
import json
import re
from typing import TypedDict, Sequence, Annotated, Literal
import operator

from langchain_core.messages import BaseMessage, AIMessage, HumanMessage
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain.messages import SystemMessage

from agents.db_agent import create_db_agent
from agents.s3_agent import create_s3_agent


# ========== STATE DEFINITION ==========

class OrchestratorState(TypedDict):
    """Shared state across all agents and orchestrator."""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    user_query: str
    extracted_ids: dict       # {claim_number, policy_number, customer_id, needs_documents}
    db_results: str          # Results from DB agent
    s3_results: str          # Results from S3 agent
    final_response: str      # Final synthesized response


# ========== HELPER FUNCTIONS ==========

def extract_json_from_text(text: str) -> dict:
    """Extract JSON from LLM response text."""
    try:
        json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except Exception as e:
        print(f"JSON extraction error: {e}")
    return {}


# ========== ORCHESTRATOR NODES ==========

def node_parse_query(state: OrchestratorState) -> dict:
    """
    Parse user query to extract identifiers (claim_number, policy_number, etc).
    Returns extracted identifiers needed for DB and S3 lookups.
    """
    print("\n🔍 [ORCHESTRATOR] Parsing user query...")
    
    model = ChatOpenAI(model="gpt-4o")
    
    parse_prompt = f"""Analyze this user query and extract relevant identifiers.

User query: "{state['user_query']}"

Extract these fields (return null if not found):
- claim_number: A claim ID like "CLM-2024-00001"
- policy_number: A policy ID like "POL-AUTO-10001"  
- customer_id: A customer ID like "CUST-123"
- needs_documents: true/false - whether user asks for documents/scans

Return ONLY this JSON (no other text):
{{
    "claim_number": null or "value",
    "policy_number": null or "value",
    "customer_id": null or "value",
    "needs_documents": true or false
}}"""

    response = model.invoke([HumanMessage(content=parse_prompt)])
    
    extracted_ids = extract_json_from_text(response.content)
    if not extracted_ids:
        extracted_ids = {
            "claim_number": None,
            "policy_number": None,
            "customer_id": None,
            "needs_documents": False
        }
    
    print(f"✅ Extracted: {extracted_ids}")
    
    return {
        "messages": [AIMessage(content=f"Query parsed successfully")],
        "extracted_ids": extracted_ids
    }


def node_call_db_agent(state: OrchestratorState) -> dict:
    """
    Call database agent to fetch policy, claim, and customer information.
    """
    print("\n📊 [DB AGENT] Fetching database information...")
    
    extracted_ids = state.get("extracted_ids", {})
    
    # Build query list
    queries = []
    if extracted_ids.get("claim_number"):
        queries.append(f"Fetch claim: {extracted_ids['claim_number']}")
    if extracted_ids.get("policy_number"):
        queries.append(f"Fetch policy: {extracted_ids['policy_number']}")
    if extracted_ids.get("customer_id"):
        queries.append(f"Fetch customer: {extracted_ids['customer_id']}")
    
    if not queries:
        print("⏭️ No DB query needed")
        return {
            "messages": [AIMessage(content="No database information requested")],
            "db_results": ""
        }
    
    # Create and run DB agent
    db_agent = create_db_agent()
    db_query = ". ".join(queries)
    
    try:
        result = db_agent.invoke({"messages": [HumanMessage(content=db_query)]})
        db_response = result["messages"][-1].content if result["messages"] else ""
        
        print(f"✅ DB Agent response received ({len(db_response)} chars)")
        
        return {
            "messages": [AIMessage(content=f"Database lookup complete")],
            "db_results": db_response
        }
    except Exception as e:
        error_msg = f"Database error: {str(e)}"
        print(f"❌ {error_msg}")
        return {
            "messages": [AIMessage(content=error_msg)],
            "db_results": error_msg
        }


def node_call_s3_agent(state: OrchestratorState) -> dict:
    """
    Call S3 agent to fetch scanned documents if requested.
    """
    print("\n📄 [S3 AGENT] Fetching S3 documents...")
    
    extracted_ids = state.get("extracted_ids", {})
    
    # Check if documents are needed
    if not extracted_ids.get("needs_documents"):
        print("⏭️ Documents not requested")
        return {
            "messages": [AIMessage(content="No documents requested")],
            "s3_results": ""
        }
    
    # Build S3 query
    queries = []
    if extracted_ids.get("policy_number"):
        queries.append(f"List documents for policy: {extracted_ids['policy_number']}")
    if extracted_ids.get("claim_number"):
        queries.append(f"List documents for claim: {extracted_ids['claim_number']}")
    
    if not queries:
        print("⏭️ No identifiers for document lookup")
        return {
            "messages": [AIMessage(content="No policy/claim to lookup documents")],
            "s3_results": ""
        }
    
    # Create and run S3 agent
    s3_agent = create_s3_agent()
    s3_query = ". ".join(queries)
    
    try:
        result = s3_agent.invoke({"messages": [HumanMessage(content=s3_query)]})
        s3_response = result["messages"][-1].content if result["messages"] else ""
        
        print(f"✅ S3 Agent response received ({len(s3_response)} chars)")
        
        return {
            "messages": [AIMessage(content=f"S3 lookup complete")],
            "s3_results": s3_response
        }
    except Exception as e:
        error_msg = f"S3 error: {str(e)}"
        print(f"❌ {error_msg}")
        return {
            "messages": [AIMessage(content=error_msg)],
            "s3_results": error_msg
        }


def node_synthesize_response(state: OrchestratorState) -> dict:
    """
    Synthesize final response by combining DB and S3 results.
    Creates a coherent, user-friendly response.
    """
    print("\n🤖 [ORCHESTRATOR] Synthesizing final response...")
    
    model = ChatOpenAI(model="gpt-4o")
    
    db_results = state.get("db_results", "")
    s3_results = state.get("s3_results", "")
    user_query = state.get("user_query", "")
    
    synthesis_prompt = f"""You are an insurance assistant. Synthesize this data into a clear response.

User's original question: "{user_query}"

Database Information:
{db_results}

Scanned Documents Information:
{s3_results}

Create a professional response that:
1. Directly answers the user's question
2. Organizes information clearly (use bullet points/sections as needed)
3. Highlights key policy details, claim status, customer info as relevant
4. Lists any available documents with download links if provided
5. Provides next steps or recommendations if appropriate

Write the response directly without any headers or preambles:"""

    try:
        response = model.invoke([
            SystemMessage(content="You are a professional insurance policy assistant."),
            HumanMessage(content=synthesis_prompt)
        ])
        
        final_response = response.content
        print(f"✅ Final response generated ({len(final_response)} chars)")
        
        return {
            "messages": [AIMessage(content=final_response)],
            "final_response": final_response
        }
    except Exception as e:
        error_msg = f"Synthesis error: {str(e)}"
        print(f"❌ {error_msg}")
        return {
            "messages": [AIMessage(content=error_msg)],
            "final_response": error_msg
        }


# ========== ROUTING FUNCTIONS ==========

def route_after_parse(state: OrchestratorState) -> Literal["db_agent", "s3_agent", "synthesize"]:
    """
    Route after parsing: determine which agents to call.
    """
    extracted_ids = state.get("extracted_ids", {})
    
    has_db_identifiers = bool(
        extracted_ids.get("claim_number") or 
        extracted_ids.get("policy_number") or 
        extracted_ids.get("customer_id")
    )
    
    has_s3_request = extracted_ids.get("needs_documents", False)
    
    if has_db_identifiers:
        return "db_agent"
    elif has_s3_request:
        return "s3_agent"
    else:
        return "synthesize"


def route_after_db(state: OrchestratorState) -> Literal["s3_agent", "synthesize"]:
    """
    After DB agent runs, check if S3 agent is needed.
    """
    extracted_ids = state.get("extracted_ids", {})
    
    if extracted_ids.get("needs_documents"):
        return "s3_agent"
    else:
        return "synthesize"


# ========== BUILD GRAPH ==========

def create_orchestrator_graph():
    """
    Create the LangGraph orchestrator that coordinates DB and S3 agents.
    
    Flow:
    1. Parse query to extract identifiers
    2. Call DB agent if identifiers found
    3. Call S3 agent if documents requested
    4. Synthesize final response combining all data
    """
    
    builder = StateGraph(OrchestratorState)
    
    # Add nodes
    builder.add_node("parse_query", node_parse_query)
    builder.add_node("db_agent", node_call_db_agent)
    builder.add_node("s3_agent", node_call_s3_agent)
    builder.add_node("synthesize", node_synthesize_response)
    
    # Define edges
    builder.add_edge(START, "parse_query")
    
    # After parsing, route to appropriate agents
    builder.add_conditional_edges(
        "parse_query",
        route_after_parse,
        {
            "db_agent": "db_agent",
            "s3_agent": "s3_agent",
            "synthesize": "synthesize"
        }
    )
    
    # After DB agent, check if S3 is needed
    builder.add_conditional_edges(
        "db_agent",
        route_after_db,
        {
            "s3_agent": "s3_agent",
            "synthesize": "synthesize"
        }
    )
    
    # S3 agent always leads to synthesis
    builder.add_edge("s3_agent", "synthesize")
    
    # Synthesis is the end
    builder.add_edge("synthesize", END)
    
    return builder.compile()


# ========== PUBLIC API ==========

def run_orchestrator(user_query: str, verbose: bool = True) -> dict:
    """
    Run the orchestrator to answer a user query about insurance policies/claims.
    
    Coordinates three agents:
    1. DB Agent: Fetches policy, claim, and customer data
    2. S3 Agent: Fetches scanned documents from S3
    3. Orchestrator: Routes and synthesizes responses
    
    Args:
        user_query: User's question (e.g., "Get me claim CLM-2024-00001 details")
        verbose: Print execution details
    
    Returns:
        {
            "success": bool,
            "final_response": str (user-friendly answer),
            "extracted_ids": dict (parsed identifiers),
            "db_results": str (raw DB data),
            "s3_results": str (raw S3 data),
            "error": str (if failed)
        }
    """
    
    print("\n" + "="*80)
    print("🚀 INSURANCE POLICY ORCHESTRATOR STARTED")
    print("="*80)
    print(f"Query: {user_query}")
    print("="*80)
    
    try:
        # Create graph
        graph = create_orchestrator_graph()
        
        # Initialize state
        initial_state: OrchestratorState = {
            "messages": [HumanMessage(content=user_query)],
            "user_query": user_query,
            "extracted_ids": {},
            "db_results": "",
            "s3_results": "",
            "final_response": ""
        }
        
        # Run graph
        result = graph.invoke(initial_state)
        
        print("\n" + "="*80)
        print("✅ ORCHESTRATOR COMPLETE")
        print("="*80)
        print("\n📋 RESPONSE:")
        print("-"*80)
        print(result.get("final_response", "No response"))
        print("-"*80 + "\n")
        
        return {
            "success": True,
            "final_response": result.get("final_response", ""),
            "extracted_ids": result.get("extracted_ids", {}),
            "db_results": result.get("db_results", ""),
            "s3_results": result.get("s3_results", ""),
            "error": None
        }
    
    except Exception as e:
        error_msg = f"Orchestrator failed: {str(e)}"
        print(f"\n❌ {error_msg}")
        return {
            "success": False,
            "final_response": "",
            "extracted_ids": {},
            "db_results": "",
            "s3_results": "",
            "error": error_msg
        }


def get_graph():
    """Get the compiled orchestrator graph."""
    return create_orchestrator_graph()


def visualize_graph():
    """Visualize the graph structure (requires Jupyter + graphviz)."""
    try:
        from IPython.display import Image, display
        graph = create_orchestrator_graph()
        display(Image(graph.get_graph(xray=True).draw_mermaid_png()))
    except ImportError:
        print("Visualization requires: pip install jupyter pygraphviz")
    except Exception as e:
        print(f"Could not visualize: {e}")