# agents/orchestrator_agent.py
import json
from typing import TypedDict, Sequence, Annotated
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain.messages import SystemMessage

from agents.db_agent import create_db_agent
from agents.s3_agent import create_s3_agent


class OrchestratorState(TypedDict):
    """Shared state across all agents."""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    user_query: str
    query_type: str  # 'policy', 'claim', 'customer', 'documents'
    extracted_ids: dict  # claim_number, policy_number, customer_id
    db_results: dict
    s3_results: dict
    final_response: str


class OrchestratorAgent:
    """
    Main orchestrator agent that coordinates DB and S3 agents.
    Decides which agents to call and synthesizes responses.
    """
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o")
        self.db_agent = create_db_agent()
        self.s3_agent = create_s3_agent()
    
    def parse_query(self, user_query: str) -> dict:
        """
        Parse user query to extract identifiers and determine what's needed.
        
        Returns:
            {
                "claim_number": str or None,
                "policy_number": str or None,
                "customer_id": str or None,
                "needs_documents": bool,
                "query_type": str  # 'policy', 'claim', 'customer', 'documents'
            }
        """
        print("🔍 Parsing user query...")
        
        parse_prompt = f"""Analyze this insurance query and extract key information.

User query: "{user_query}"

Extract:
1. claim_number (format: CLM-YYYY-XXXXX) - null if not present
2. policy_number (format: POL-TYPE-XXXXX) - null if not present
3. customer_id (format: CUST-XXXXX) - null if not present
4. needs_documents (true if asking for scans/PDFs/documents) - default false
5. query_type: One of: 'policy', 'claim', 'customer', 'documents', 'unknown'

Return ONLY valid JSON (no markdown, no extra text):
{{
    "claim_number": null,
    "policy_number": null,
    "customer_id": null,
    "needs_documents": false,
    "query_type": "policy"
}}"""
        
        response = self.llm.invoke([HumanMessage(content=parse_prompt)])
        
        try:
            # Extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                extracted = json.loads(json_match.group())
            else:
                extracted = self._default_extraction()
        except json.JSONDecodeError:
            extracted = self._default_extraction()
        
        print(f"✅ Parsed: {extracted}")
        return extracted
    
    def _default_extraction(self) -> dict:
        """Return default extraction structure."""
        return {
            "claim_number": None,
            "policy_number": None,
            "customer_id": None,
            "needs_documents": False,
            "query_type": "unknown"
        }
    
    def fetch_db_data(self, extracted_ids: dict) -> dict:
        """
        Call DB agent to fetch policy/claim/customer information.
        
        Args:
            extracted_ids: Dictionary with claim_number, policy_number, customer_id
        
        Returns:
            {
                "status": "success" or "error",
                "data": dict or str,
                "message": str
            }
        """
        print("\n📊 Fetching database information...")
        
        # Build queries
        queries = []
        
        if extracted_ids.get("claim_number"):
            queries.append(f"Get details for claim {extracted_ids['claim_number']}")
        
        if extracted_ids.get("policy_number"):
            queries.append(f"Get details for policy {extracted_ids['policy_number']}")
        
        if extracted_ids.get("customer_id"):
            queries.append(f"Get details for customer {extracted_ids['customer_id']}")
        
        if not queries:
            print("⏭️ No database queries needed")
            return {
                "status": "skipped",
                "data": {},
                "message": "No identifiers provided"
            }
        
        # Call DB agent
        try:
            db_query = ". ".join(queries)
            result = self.db_agent.invoke({
                "messages": [HumanMessage(content=db_query)]
            })
            
            # Extract response
            db_response = result["messages"][-1].content if result["messages"] else ""
            
            # Try to parse as JSON
            try:
                import re
                json_match = re.search(r'\{.*\}', db_response, re.DOTALL)
                if json_match:
                    db_data = json.loads(json_match.group())
                else:
                    db_data = {"raw_response": db_response}
            except:
                db_data = {"raw_response": db_response}
            
            print(f"✅ DB data retrieved: {len(str(db_data))} chars")
            return {
                "status": "success",
                "data": db_data,
                "message": "Database fetch successful"
            }
        
        except Exception as e:
            error_msg = f"Database fetch failed: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "status": "error",
                "data": {},
                "message": error_msg
            }
    
    def fetch_s3_documents(self, extracted_ids: dict) -> dict:
        """
        Call S3 agent to fetch scanned documents.
        
        Args:
            extracted_ids: Dictionary with claim_number, policy_number, customer_id
        
        Returns:
            {
                "status": "success" or "error" or "skipped",
                "data": dict,
                "message": str
            }
        """
        print("\n📄 Fetching S3 documents...")
        
        # Check if documents are requested
        if not extracted_ids.get("needs_documents"):
            print("⏭️ Documents not requested")
            return {
                "status": "skipped",
                "data": {},
                "message": "Documents not requested"
            }
        
        # Build S3 queries
        queries = []
        
        if extracted_ids.get("policy_number"):
            queries.append(
                f"List all scanned documents for policy {extracted_ids['policy_number']}"
            )
        
        if extracted_ids.get("claim_number"):
            queries.append(
                f"List all scanned documents for claim {extracted_ids['claim_number']}"
            )
        
        if not queries:
            print("⏭️ No identifiers for document lookup")
            return {
                "status": "skipped",
                "data": {},
                "message": "No policy or claim number provided"
            }
        
        # Call S3 agent
        try:
            s3_query = ". ".join(queries)
            result = self.s3_agent.invoke({
                "messages": [HumanMessage(content=s3_query)]
            })
            
            # Extract response
            s3_response = result["messages"][-1].content if result["messages"] else ""
            
            # Try to parse as JSON
            try:
                import re
                json_match = re.search(r'\{.*\}', s3_response, re.DOTALL)
                if json_match:
                    s3_data = json.loads(json_match.group())
                else:
                    s3_data = {"raw_response": s3_response}
            except:
                s3_data = {"raw_response": s3_response}
            
            print(f"✅ S3 documents retrieved: {len(str(s3_data))} chars")
            return {
                "status": "success",
                "data": s3_data,
                "message": "Document fetch successful"
            }
        
        except Exception as e:
            error_msg = f"Document fetch failed: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "status": "error",
                "data": {},
                "message": error_msg
            }
    
    def synthesize_response(
        self,
        user_query: str,
        db_results: dict,
        s3_results: dict
    ) -> str:
        """
        Synthesize final response by combining DB and S3 results.
        
        Args:
            user_query: Original user query
            db_results: Results from DB agent
            s3_results: Results from S3 agent
        
        Returns:
            str: User-friendly synthesized response
        """
        print("\n🤖 Synthesizing final response...")
        
        synthesis_prompt = f"""You are a professional insurance policy assistant.

User's question: "{user_query}"

Available database information:
{json.dumps(db_results, indent=2)}

Available scanned documents:
{json.dumps(s3_results, indent=2)}

Create a comprehensive, professional response that:
1. Directly answers the user's question
2. Presents information in an organized, easy-to-read format
3. Uses bullet points for lists
4. Highlights important policy details (coverage, deductible, status)
5. Includes document file names and download links if available
6. Provides clear next steps if applicable
7. Uses professional but friendly tone

Start your response directly without any headers or introductions:"""
        
        try:
            response = self.llm.invoke([
                SystemMessage(content="You are a helpful insurance assistant providing accurate policy information."),
                HumanMessage(content=synthesis_prompt)
            ])
            
            final_response = response.content
            print(f"✅ Response synthesized: {len(final_response)} chars")
            return final_response
        
        except Exception as e:
            error_msg = f"Synthesis error: {str(e)}"
            print(f"❌ {error_msg}")
            return error_msg
    
    def process_query(self, user_query: str) -> dict:
        """
        Main method: Process a user query end-to-end.
        
        Workflow:
        1. Parse query to extract identifiers
        2. Fetch DB data if identifiers exist
        3. Fetch S3 documents if requested
        4. Synthesize final response
        
        Args:
            user_query: User's question about policies/claims
        
        Returns:
            {
                "success": bool,
                "user_query": str,
                "extracted_ids": dict,
                "db_results": dict,
                "s3_results": dict,
                "final_response": str,
                "error": str or None
            }
        """
        print("\n" + "="*80)
        print("🚀 ORCHESTRATOR AGENT STARTED")
        print("="*80)
        print(f"Query: {user_query}")
        print("="*80)
        
        try:
            # Step 1: Parse query
            extracted_ids = self.parse_query(user_query)
            
            # Step 2: Fetch database data
            db_result = self.fetch_db_data(extracted_ids)
            db_data = db_result.get("data", {})
            
            # Step 3: Fetch S3 documents
            s3_result = self.fetch_s3_documents(extracted_ids)
            s3_data = s3_result.get("data", {})
            
            # Step 4: Synthesize response
            final_response = self.synthesize_response(user_query, db_data, s3_data)
            
            print("\n" + "="*80)
            print("✅ ORCHESTRATOR AGENT COMPLETE")
            print("="*80)
            print("\n📋 FINAL RESPONSE:")
            print("-"*80)
            print(final_response)
            print("-"*80 + "\n")
            
            return {
                "success": True,
                "user_query": user_query,
                "extracted_ids": extracted_ids,
                "db_results": db_data,
                "s3_results": s3_data,
                "final_response": final_response,
                "error": None
            }
        
        except Exception as e:
            error_msg = f"Orchestrator error: {str(e)}"
            print(f"\n❌ {error_msg}")
            import traceback
            traceback.print_exc()
            
            return {
                "success": False,
                "user_query": user_query,
                "extracted_ids": {},
                "db_results": {},
                "s3_results": {},
                "final_response": "",
                "error": error_msg
            }


def create_orchestrator_agent() -> OrchestratorAgent:
    """Factory function to create an orchestrator agent."""
    return OrchestratorAgent()